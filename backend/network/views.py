from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Company, RelationshipEdge, Sector
from .serializers import (
    CompanyDetailSerializer,
    CompanyNodeSerializer,
    RelationshipEdgeSerializer,
    SectorSerializer,
)


def graph_page(request, company_id=None):
    """Renders the single-page graph view. Defaults to the focus company."""
    if company_id is not None:
        company = get_object_or_404(Company, pk=company_id)
    else:
        company = Company.objects.filter(is_focus_company=True).first() or Company.objects.first()
    return render(request, "network/graph.html", {"company": company})


def sector_page(request, sector_id=None):
    """Renders the sector browse page: top-level sectors with no id, a
    sector's children if it has any (Metals -> Copper/Iron & Steel/
    Aluminium), or a sector's companies if it's a leaf - so browsing by
    sector always ends at a company list, never a second graph type, and
    every company there links into its own existing network page.
    """
    sector = get_object_or_404(Sector, pk=sector_id) if sector_id is not None else None
    return render(request, "network/sectors.html", {"sector": sector})


class SectorViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Sector.objects.all()
    serializer_class = SectorSerializer


class CompanyViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Company.objects.prefetch_related("sectors").all()
    serializer_class = CompanyNodeSerializer

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CompanyDetailSerializer
        return CompanyNodeSerializer

    # A hard ceiling on how many companies one network view ever renders,
    # independent of how many hops were requested or how large the
    # database grows. A few highly-connected "hub" nodes (a shared
    # supplier, a shared port) are enough for even 2 hops to sweep in a
    # large fraction of a big database - this is the one safeguard that
    # keeps that bounded no matter how much data gets added later, rather
    # than relying on the hop count alone to keep views small.
    MAX_NETWORK_NODES = 50

    @action(detail=True, methods=["get"])
    def network(self, request, pk=None):
        """BFS outward from this company up to `hops` edges (default 2),
        following edges in either direction. Returns every node and edge
        touched, so e.g. Gladstone Port -> Dhamra Port -> Tata Steel shows
        up as a 2-hop foreign logistics chain even though Gladstone Port
        never touches Tata Steel directly.
        """
        focus = get_object_or_404(Company, pk=pk)
        try:
            hops = max(1, min(int(request.query_params.get("hops", 2)), 5))
        except ValueError:
            hops = 2

        visited_company_ids = {focus.id}
        visited_edge_ids = set()
        frontier = {focus.id}

        for _ in range(hops):
            if not frontier:
                break
            edges = RelationshipEdge.objects.filter(
                Q(from_company_id__in=frontier) | Q(to_company_id__in=frontier)
            )
            new_frontier = set()
            for edge in edges:
                visited_edge_ids.add(edge.id)
                for cid in (edge.from_company_id, edge.to_company_id):
                    if cid not in visited_company_ids:
                        new_frontier.add(cid)
            visited_company_ids |= new_frontier
            frontier = new_frontier

        total_available = len(visited_company_ids)
        truncated = False
        if total_available > self.MAX_NETWORK_NODES:
            truncated = True
            # Keep the best-evidenced edges first (verified/corroborated,
            # higher confidence, larger disclosed stake/quantity), so a
            # truncated view drops the speculative long tail rather than
            # an arbitrary slice of it.
            ranked_edges = sorted(
                RelationshipEdge.objects.filter(id__in=visited_edge_ids),
                key=lambda e: (
                    e.verification_status not in ("verified", "corroborated"),
                    -(e.confidence_score or 0),
                ),
            )
            keep_ids = {focus.id}
            for edge in ranked_edges:
                if len(keep_ids) >= self.MAX_NETWORK_NODES:
                    break
                keep_ids.add(edge.from_company_id)
                keep_ids.add(edge.to_company_id)
            visited_company_ids = keep_ids
            visited_edge_ids = {
                e.id for e in ranked_edges
                if e.from_company_id in keep_ids and e.to_company_id in keep_ids
            }

        nodes = Company.objects.prefetch_related("sectors").filter(id__in=visited_company_ids)
        edges = (
            RelationshipEdge.objects.select_related("from_company", "to_company")
            .prefetch_related("evidence_items")
            .filter(id__in=visited_edge_ids)
        )

        return Response(
            {
                "focus_company_id": focus.id,
                "hops": hops,
                "truncated": truncated,
                "total_available": total_available,
                "nodes": CompanyNodeSerializer(nodes, many=True).data,
                "edges": RelationshipEdgeSerializer(edges, many=True).data,
            }
        )

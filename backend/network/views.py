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


class SectorViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Sector.objects.all()
    serializer_class = SectorSerializer


class CompanyViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Company.objects.select_related("sector").all()
    serializer_class = CompanyNodeSerializer

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CompanyDetailSerializer
        return CompanyNodeSerializer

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

        nodes = Company.objects.select_related("sector").filter(id__in=visited_company_ids)
        edges = (
            RelationshipEdge.objects.select_related("from_company", "to_company")
            .prefetch_related("evidence_items")
            .filter(id__in=visited_edge_ids)
        )

        return Response(
            {
                "focus_company_id": focus.id,
                "hops": hops,
                "nodes": CompanyNodeSerializer(nodes, many=True).data,
                "edges": RelationshipEdgeSerializer(edges, many=True).data,
            }
        )

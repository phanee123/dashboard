from django.db.models import Q
from rest_framework import serializers

from .models import (
    BoardRole,
    Company,
    CreditRating,
    Evidence,
    MarketCapCategory,
    MetricObservation,
    RelationshipEdge,
    Sector,
)


class SectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sector
        fields = ["id", "name", "parent", "classification_system", "code", "description"]


class MetricObservationSerializer(serializers.ModelSerializer):
    metric_type_display = serializers.CharField(source="get_metric_type_display", read_only=True)

    class Meta:
        model = MetricObservation
        fields = [
            "id",
            "metric_type",
            "metric_type_display",
            "segment",
            "value",
            "unit",
            "period_label",
            "observed_date",
            "source_name",
            "source_url",
            "notes",
        ]


class CompanyNodeSerializer(serializers.ModelSerializer):
    """Lightweight representation used inside the network graph payload."""

    sectors = serializers.SerializerMethodField()
    sector_ids = serializers.SerializerMethodField()
    company_type_display = serializers.CharField(source="get_company_type_display", read_only=True)
    is_listed = serializers.ReadOnlyField()  # a plain Company.is_listed @property, not a model field
    has_market_cap_category = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = [
            "id",
            "name",
            "short_name",
            "company_type",
            "company_type_display",
            "country",
            "headquarters",
            "sectors",
            "sector_ids",
            "ticker_nse",
            "ticker_bse",
            "is_listed",
            "has_market_cap_category",
            "website",
            "is_focus_company",
        ]

    def get_sectors(self, obj):
        # A company can genuinely sit in more than one sector (Hindalco is
        # a major producer in both Copper and Aluminium), so this is always
        # a list, even when it only has one.
        return [s.name for s in obj.sectors.all()]

    def get_sector_ids(self, obj):
        return [s.id for s in obj.sectors.all()]

    def get_has_market_cap_category(self, obj):
        # Cheap enough to check in a list view without an N+1 per-company
        # detail fetch - lets the sector-browse page tell apart "listed but
        # not yet researched" from "actually classified", once any
        # MarketCapCategory rows exist (none do yet).
        return obj.market_cap_categories.exists()


class BoardRoleSerializer(serializers.ModelSerializer):
    """A person's role at this company, plus - the actual point of modelling
    people separately from companies - where else that same person
    currently holds a role in this network. Two companies sharing a current
    director is a real governance link even with zero RelationshipEdge
    between them.
    """

    person_name = serializers.CharField(source="person.name", read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    also_serves_at = serializers.SerializerMethodField()

    class Meta:
        model = BoardRole
        fields = [
            "id",
            "person_name",
            "role",
            "role_display",
            "title_text",
            "is_current",
            "appointed_date",
            "ceased_date",
            "notes",
            "source_name",
            "source_url",
            "also_serves_at",
        ]

    def get_also_serves_at(self, obj):
        others = (
            BoardRole.objects.filter(person=obj.person, is_current=True)
            .exclude(company_id=obj.company_id)
            .select_related("company")
        )
        return [
            {"company_id": r.company_id, "company_name": r.company.name, "role": r.get_role_display()}
            for r in others
        ]


class CreditRatingSerializer(serializers.ModelSerializer):
    agency_display = serializers.CharField(source="get_agency_display", read_only=True)
    outlook_display = serializers.CharField(source="get_outlook_display", read_only=True)

    class Meta:
        model = CreditRating
        fields = [
            "id",
            "agency",
            "agency_display",
            "rating_type",
            "grade",
            "outlook",
            "outlook_display",
            "rating_date",
            "previous_grade",
            "previous_outlook",
            "rationale_excerpt",
            "source_name",
            "source_url",
            "notes",
        ]


class MarketCapCategorySerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = MarketCapCategory
        fields = [
            "id",
            "category",
            "category_display",
            "rank",
            "effective_date",
            "source_name",
            "source_url",
            "notes",
        ]


class PeerSummarySerializer(serializers.ModelSerializer):
    """Lightweight comparison row for 'other companies in this sector' - not
    the full detail payload, just enough to put side by side. This is what
    makes `Sector` a comparison instead of a label: before this, two
    companies sharing a sector had no way to be seen together.
    """

    company_type_display = serializers.CharField(source="get_company_type_display", read_only=True)
    headline_metrics = serializers.SerializerMethodField()
    headline_rating = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = ["id", "name", "short_name", "country", "company_type", "company_type_display",
                  "headline_metrics", "headline_rating"]

    # Group-level (not geographic-segment) figures only, same logic as the header strip.
    HEADLINE_METRIC_TYPES = ["revenue", "market_cap", "employees", "production_capacity"]
    HEADLINE_SEGMENTS = ["", "Consolidated", "Standalone"]

    def get_headline_metrics(self, obj):
        out = {}
        for mt in self.HEADLINE_METRIC_TYPES:
            obs = (
                obj.metrics.filter(metric_type=mt, segment__in=self.HEADLINE_SEGMENTS)
                .order_by("-observed_date")
                .first()
            )
            if obs:
                out[mt] = {"value": obs.value, "unit": obs.unit, "period_label": obs.period_label}
        return out

    def get_headline_rating(self, obj):
        r = obj.credit_ratings.order_by("-rating_date").first()
        if not r:
            return None
        return {"agency": r.get_agency_display(), "grade": r.grade, "outlook": r.get_outlook_display()}


class CompanyDetailSerializer(CompanyNodeSerializer):
    metrics = MetricObservationSerializer(many=True, read_only=True)
    board_roles = serializers.SerializerMethodField()
    credit_ratings = serializers.SerializerMethodField()
    market_cap_categories = serializers.SerializerMethodField()
    peers = serializers.SerializerMethodField()

    class Meta(CompanyNodeSerializer.Meta):
        fields = CompanyNodeSerializer.Meta.fields + [
            "isin", "cin", "lei", "description", "metrics", "board_roles",
            "credit_ratings", "market_cap_categories", "peers",
        ]

    def get_board_roles(self, obj):
        roles = obj.board_roles.select_related("person").order_by("-is_current", "role")
        return BoardRoleSerializer(roles, many=True).data

    def get_credit_ratings(self, obj):
        ratings = obj.credit_ratings.order_by("agency", "-rating_date")
        return CreditRatingSerializer(ratings, many=True).data

    def get_market_cap_categories(self, obj):
        categories = obj.market_cap_categories.order_by("-effective_date")
        return MarketCapCategorySerializer(categories, many=True).data

    def get_peers(self, obj):
        sector_ids = list(obj.sectors.values_list("id", flat=True))
        if not sector_ids:
            return []
        # A subsidiary/parent isn't a competitor to benchmark against, even if it shares a
        # sector - exclude anything directly linked to THIS company by an ownership edge
        # (e.g. Tata Steel's own UK/Netherlands/Thailand/NINL units shouldn't appear as Tata
        # Steel's own "peers").
        ownership_edges = RelationshipEdge.objects.filter(
            Q(from_company=obj) | Q(to_company=obj), direction="ownership"
        )
        linked_ids = set()
        for edge in ownership_edges:
            linked_ids.add(edge.from_company_id)
            linked_ids.add(edge.to_company_id)
        linked_ids.discard(obj.id)
        # That check alone isn't enough once more than one company shares a sector: Tata
        # Steel's own captive units (company_type='subsidiary') carry the Iron & Steel
        # Manufacturing sector tag too, and the ownership-link check above only excludes
        # them when viewing TATA STEEL itself - viewed from JSW Steel, nothing links JSW
        # Steel to "Tata Steel Thailand" directly, so it passed straight through and showed
        # up as one of JSW Steel's "peers". A captive subsidiary has no independent
        # competing identity regardless of whose subsidiary it is, so exclude the
        # company_type outright rather than only its link to the one company being viewed.
        peers = (
            Company.objects.filter(sectors__id__in=sector_ids)
            .exclude(id=obj.id)
            .exclude(id__in=linked_ids)
            .exclude(company_type="subsidiary")
            .distinct()
        )
        return PeerSummarySerializer(peers, many=True).data


class EvidenceSerializer(serializers.ModelSerializer):
    source_type_display = serializers.CharField(source="get_source_type_display", read_only=True)

    class Meta:
        model = Evidence
        fields = [
            "id",
            "source_type",
            "source_type_display",
            "title",
            "publisher",
            "url",
            "published_date",
            "excerpt",
        ]


class RelationshipEdgeSerializer(serializers.ModelSerializer):
    direction_display = serializers.CharField(source="get_direction_display", read_only=True)
    verification_status_display = serializers.CharField(source="get_verification_status_display", read_only=True)
    evidence_items = EvidenceSerializer(many=True, read_only=True)

    class Meta:
        model = RelationshipEdge
        fields = [
            "id",
            "from_company",
            "to_company",
            "direction",
            "direction_display",
            "relationship_type",
            "product_or_material",
            "geography",
            "verification_status",
            "verification_status_display",
            "confidence_score",
            "is_foreign",
            "stake_percent",
            "quantity_value",
            "quantity_unit",
            "quantity_period",
            "valid_from",
            "valid_to",
            "notes",
            "evidence_items",
        ]

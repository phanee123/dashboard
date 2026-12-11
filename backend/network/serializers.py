from rest_framework import serializers

from .models import BoardRole, Company, CreditRating, Evidence, MetricObservation, RelationshipEdge, Sector


class SectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sector
        fields = ["id", "name", "classification_system", "code", "description"]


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

    sector = serializers.CharField(source="sector.name", default=None, read_only=True)
    company_type_display = serializers.CharField(source="get_company_type_display", read_only=True)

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
            "sector",
            "website",
            "is_focus_company",
        ]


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


class CompanyDetailSerializer(CompanyNodeSerializer):
    metrics = MetricObservationSerializer(many=True, read_only=True)
    board_roles = serializers.SerializerMethodField()
    credit_ratings = serializers.SerializerMethodField()

    class Meta(CompanyNodeSerializer.Meta):
        fields = CompanyNodeSerializer.Meta.fields + [
            "ticker_bse", "ticker_nse", "isin", "cin", "lei", "description", "metrics", "board_roles",
            "credit_ratings",
        ]

    def get_board_roles(self, obj):
        roles = obj.board_roles.select_related("person").order_by("-is_current", "role")
        return BoardRoleSerializer(roles, many=True).data

    def get_credit_ratings(self, obj):
        ratings = obj.credit_ratings.order_by("agency", "-rating_date")
        return CreditRatingSerializer(ratings, many=True).data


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

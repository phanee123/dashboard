from rest_framework import serializers

from .models import Company, Evidence, MetricObservation, RelationshipEdge, Sector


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


class CompanyDetailSerializer(CompanyNodeSerializer):
    metrics = MetricObservationSerializer(many=True, read_only=True)

    class Meta(CompanyNodeSerializer.Meta):
        fields = CompanyNodeSerializer.Meta.fields + ["ticker_bse", "ticker_nse", "isin", "description", "metrics"]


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
            "valid_from",
            "valid_to",
            "notes",
            "evidence_items",
        ]

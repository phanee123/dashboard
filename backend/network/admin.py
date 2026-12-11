from django.contrib import admin

from .models import Company, Evidence, MetricObservation, RelationshipEdge, Sector


class EvidenceInline(admin.TabularInline):
    model = Evidence
    extra = 1
    fields = ("source_type", "title", "publisher", "url", "published_date")


class MetricObservationInline(admin.TabularInline):
    model = MetricObservation
    extra = 0
    fields = ("metric_type", "value", "unit", "period_label", "observed_date", "source_name", "source_url")


@admin.register(Sector)
class SectorAdmin(admin.ModelAdmin):
    list_display = ("name", "classification_system", "code")
    search_fields = ("name", "code")


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "company_type", "country", "sector", "is_focus_company")
    list_filter = ("company_type", "country", "sector", "is_focus_company")
    search_fields = ("name", "short_name", "ticker_bse", "ticker_nse", "isin")
    inlines = [MetricObservationInline]


@admin.register(RelationshipEdge)
class RelationshipEdgeAdmin(admin.ModelAdmin):
    list_display = (
        "from_company",
        "to_company",
        "direction",
        "relationship_type",
        "verification_status",
        "confidence_score",
        "is_foreign",
    )
    list_filter = ("direction", "verification_status", "is_foreign", "relationship_type")
    search_fields = ("from_company__name", "to_company__name", "product_or_material", "relationship_type")
    autocomplete_fields = ("from_company", "to_company")
    inlines = [EvidenceInline]


@admin.register(Evidence)
class EvidenceAdmin(admin.ModelAdmin):
    list_display = ("title", "edge", "source_type", "publisher", "published_date")
    list_filter = ("source_type",)
    search_fields = ("title", "publisher", "url")

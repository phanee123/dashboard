from django.contrib import admin

from .models import BoardRole, Company, CreditRating, Evidence, MetricObservation, Person, RelationshipEdge, Sector


class EvidenceInline(admin.TabularInline):
    model = Evidence
    extra = 1
    fields = ("source_type", "title", "publisher", "url", "published_date")


class MetricObservationInline(admin.TabularInline):
    model = MetricObservation
    extra = 0
    fields = ("metric_type", "segment", "value", "unit", "period_label", "observed_date", "source_name", "source_url")


class BoardRoleInline(admin.TabularInline):
    model = BoardRole
    extra = 0
    fields = ("person", "role", "title_text", "is_current", "appointed_date", "ceased_date", "source_url")
    autocomplete_fields = ("person",)


class CreditRatingInline(admin.TabularInline):
    model = CreditRating
    extra = 0
    fields = ("agency", "rating_type", "grade", "outlook", "rating_date", "previous_grade", "source_url")


@admin.register(Sector)
class SectorAdmin(admin.ModelAdmin):
    list_display = ("name", "classification_system", "code")
    search_fields = ("name", "code")


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "company_type", "country", "sector", "cin", "is_focus_company")
    list_filter = ("company_type", "country", "sector", "is_focus_company")
    search_fields = ("name", "short_name", "ticker_bse", "ticker_nse", "isin", "cin", "lei")
    inlines = [MetricObservationInline, BoardRoleInline, CreditRatingInline]


@admin.register(RelationshipEdge)
class RelationshipEdgeAdmin(admin.ModelAdmin):
    list_display = (
        "from_company",
        "to_company",
        "direction",
        "relationship_type",
        "stake_percent",
        "quantity_value",
        "quantity_unit",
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


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("name", "din")
    search_fields = ("name", "din")


@admin.register(BoardRole)
class BoardRoleAdmin(admin.ModelAdmin):
    list_display = ("person", "company", "role", "title_text", "is_current", "appointed_date", "ceased_date")
    list_filter = ("role", "is_current")
    search_fields = ("person__name", "company__name", "title_text")
    autocomplete_fields = ("person", "company")


@admin.register(CreditRating)
class CreditRatingAdmin(admin.ModelAdmin):
    list_display = ("company", "agency", "rating_type", "grade", "outlook", "rating_date")
    list_filter = ("agency", "outlook")
    search_fields = ("company__name", "grade", "rating_type")
    autocomplete_fields = ("company",)

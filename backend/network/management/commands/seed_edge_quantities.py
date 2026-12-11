"""
Layer 6: edge quantification - "who" becomes "how much".

Several edges seeded earlier already carried a quantity as prose inside
`notes` (NMDC's "~0.8 million tonnes", West Bokaro's "~21% of coal
requirement") without it being queryable or comparable. This layer:
  1. extracts those into the structured quantity_value/quantity_unit/
     quantity_period fields added to RelationshipEdge, and
  2. adds a couple of genuinely new, more precise figures found while doing
     that (Noamundi's exact 9.5 MTPA actual output against its 19 MTPA
     installed capacity), plus two company-level MetricObservations needed
     to give the mining edges honest context without overstating them.

Deliberately NOT quantified here, and left that way on purpose: the
named-auto-OEM-customer edges (Tata Motors, Mahindra, Ashok Leyland,
Hyundai) and the five end-market-segment edges. Public disclosure doesn't
give a customer-level or segment-level sales-mix breakdown for Tata Steel,
and this project isn't going to invent one. That gap is itself a finding
about how far public data can take this kind of profile.

Depends on seed_tata_steel (and, for the TMILL/TIS edges, on
seed_ownership_structure and seed_related_party_transactions). Re-running
is safe: edges are matched by (from, to, relationship_type), which already
exist; this command only updates fields and appends evidence, never creates
new edges.

Run with:  python manage.py seed_edge_quantities
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import Company, Evidence, MetricObservation, RelationshipEdge

# (from_name, to_name, relationship_type, quantity_value, quantity_unit, quantity_period)
EDGE_QUANTITIES = [
    ("Noamundi Iron Mine", "Tata Steel Limited", "raw_material_supplier",
     "9.5", "million tonnes/year actual iron-ore output (19 MTPA installed capacity)", "FY2024-25"),
    ("West Bokaro & Jharia Collieries", "Tata Steel Limited", "raw_material_supplier",
     "21", "% of India-operations coal requirement", "FY2021-22"),
    ("NMDC Limited", "Tata Steel Limited", "raw_material_supplier",
     "0.8", "million tonnes (one-off purchase)", "2014"),
    ("Australian Coking Coal Suppliers (Queensland, via Gladstone Port)", "Tata Steel Limited",
     "raw_material_supplier", "1", "million tonnes/year (planned imports via LNG-powered vessels)",
     "FY2024 plan"),
    ("Gladstone Port, Queensland", "Dhamra Port Company Limited", "raw_material_shipping_route",
     "165700", "metric tons (single voyage, MV Ubuntu Unity)", "24 Jul 2023"),
    ("Gladstone Port, Queensland", "Kalinga International Coal Terminal Paradip Private Limited",
     "raw_material_shipping_route", "148500",
     "metric tons (single voyage, MV Cape XL; departed Gladstone 17 Apr 2024)", "8 May 2024"),
    ("Tata Steel Limited", "Tata International Singapore Pte. Ltd.", "related_party_sale_of_goods",
     "0.14", "% of turnover (per RPT materiality disclosure; standalone vs consolidated basis not "
     "independently confirmed)", "FY2025-26 disclosure"),
    ("Tata Steel Limited", "Tata Sons Private Limited", "brand_royalty_payment",
     "200", "INR crore (group-wide royalty-fee CAP under the TBEBP scheme - not Tata Steel's own "
     "specific disbursed amount, which was not found)", "FY2025 onward"),
]

# New evidence for the Noamundi quantity above (the original seed_tata_steel evidence didn't cite
# the specific 9.5/19 MTPA figures).
NOAMUNDI_NEW_EVIDENCE = (
    "Noamundi Iron Mine", "Tata Steel Limited", "raw_material_supplier",
    "company_filing", "Integrated Report and Annual Accounts 2024-25 - Noamundi at 100",
    "Tata Steel", "https://www.tatasteel.com/investors/integrated-report-2024-25/noamundi-at-100.html",
    None,
    "Today, it stands tall with an installed capacity of 19 MTPA and an annual output of 9.5 MTPA "
    "of rich iron ore (~63% iron content).",
)

# Company-level context the mining edges shouldn't be forced to carry themselves, because the
# source figures cover ALL captive mines combined (Noamundi + Joda + Katamati + Khondbond), not
# one mine or one aggregate node in isolation - attributing a combined total to a single edge
# would misrepresent it.
METRICS = [
    # (metric_type, segment, value, unit, period_label, observed_date, source_name, source_url, notes)
    ("production_capacity", "Consolidated: Captive Iron Ore Mines", "30", "million tonnes/year", "~2021",
     "2021-11-27", "Moneycontrol",
     "https://www.moneycontrol.com/news/business/tata-steel-focuses-on-increasing-iron-ore-production-to-45-mtpa-in-5-years-7769011.html",
     "Combined captive output across Noamundi (Jharkhand) and the Katamati/Joda/Khondbond blocks "
     "(Odisha) together - not attributable to any single mine node in this database. Company "
     "targeted 45 MTPA within five years of this report."),
    ("production_capacity", "Consolidated: Captive Iron Ore Mines", "40", "million tonnes/year", "~2026",
     "2026-05-04", "GMK Center (steel-industry news aggregator)",
     "https://gmk.center/en/news/tata-steel-to-spend-1-18-billion-to-increase-iron-ore-production/",
     "Same combined scope as the 2021 figure above (Noamundi + Joda + Katamati mines); company "
     "announced a $1.18bn plan to raise this to 55 million tonnes."),
    ("production_volume", "Consolidated: India", "23.4", "million tonnes/year crude steel", "FY2025-26",
     "2026-03-31", "Tata Steel Integrated Report 2025-26 - Management Speak",
     "https://www.tatasteel.com/investors/integrated-report-2025-26/management-speak.html",
     "Described as a 'record production'; full-year figure, not a single quarter."),
    ("production_volume", "Consolidated: India", "22.5", "million tonnes/year deliveries (sales volume)",
     "FY2025-26", "2026-03-31", "Tata Steel Integrated Report 2025-26 - Management Speak",
     "https://www.tatasteel.com/investors/integrated-report-2025-26/management-speak.html",
     "'Best-ever' deliveries, up 8% YoY. Deliveries (sales volume) is a distinct figure from "
     "production volume above - the gap between them is inventory movement, not a data error."),
]


class Command(BaseCommand):
    help = "Quantify existing edges ('how much', not just 'who') and backfill mining-scale context."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            tata_steel = Company.objects.get(name="Tata Steel Limited")
        except Company.DoesNotExist as exc:
            raise CommandError("Tata Steel Limited not found. Run seed_tata_steel first.") from exc

        updated = 0
        missing = []
        for from_name, to_name, rel_type, value, unit, period in EDGE_QUANTITIES:
            try:
                edge = RelationshipEdge.objects.get(
                    from_company__name=from_name, to_company__name=to_name, relationship_type=rel_type,
                )
            except RelationshipEdge.DoesNotExist:
                missing.append(f"{from_name} -> {to_name} ({rel_type})")
                continue
            edge.quantity_value = value
            edge.quantity_unit = unit
            edge.quantity_period = period
            edge.save(update_fields=["quantity_value", "quantity_unit", "quantity_period"])
            updated += 1

        if missing:
            raise CommandError(
                "Could not find edge(s), run earlier seed layers first: " + "; ".join(missing)
            )
        self.stdout.write(self.style.SUCCESS(f"Edges quantified: {updated}"))

        from_name, to_name, rel_type, source_type, title, publisher, url, published_date, excerpt = (
            NOAMUNDI_NEW_EVIDENCE
        )
        edge = RelationshipEdge.objects.get(
            from_company__name=from_name, to_company__name=to_name, relationship_type=rel_type,
        )
        Evidence.objects.update_or_create(
            edge=edge, url=url,
            defaults=dict(source_type=source_type, title=title, publisher=publisher,
                          published_date=published_date, excerpt=excerpt),
        )
        self.stdout.write(self.style.SUCCESS("Noamundi quantity evidence added"))

        metric_count = 0
        for metric_type, segment, value, unit, period_label, observed_date, source_name, source_url, notes in METRICS:
            MetricObservation.objects.update_or_create(
                company=tata_steel, metric_type=metric_type, segment=segment, period_label=period_label,
                defaults=dict(value=value, unit=unit, observed_date=observed_date,
                              source_name=source_name, source_url=source_url, notes=notes),
            )
            metric_count += 1
        self.stdout.write(self.style.SUCCESS(f"Context metric observations ready: {metric_count}"))
        self.stdout.write(self.style.SUCCESS("Done."))

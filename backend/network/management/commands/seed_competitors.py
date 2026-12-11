"""
Layer 8: the competitor/peer set - makes `Sector` mean "compare against",
not just a label. Before this layer, Tata Steel was the only company
assigned to the "Iron & Steel Manufacturing" sector, so there was nothing
to compare it to.

Adds India's other three major integrated steel producers (JSW Steel, SAIL,
Jindal Steel & Power) plus ArcelorMittal Nippon Steel India (AM/NS India) -
the fourth major domestic producer, and a genuine structural surprise: its
40% owner is Nippon Steel Corporation, already a node in this database as
Tata Steel's 2002 technology partner. That ownership edge is what actually
connects AM/NS India into the main graph (via Nippon Steel); the other
three competitors are deliberately NOT linked to Tata Steel by any
RelationshipEdge, because a competitor is not a counterparty in a material/
ownership flow - the comparison lives in the new `peers` API field (and its
"Peers in this sector" table in the UI), keyed by shared Sector, not by an
invented "competitor_of" edge type.

Depends on seed_tata_steel (for the Sector and Nippon Steel rows). Safe to
re-run: upserted by name.

Run with:  python manage.py seed_competitors
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import Company, Evidence, MetricObservation, RelationshipEdge, Sector

NEW_COMPANIES = {
    "jsw_steel": dict(
        name="JSW Steel Limited", short_name="JSW Steel", country="India",
        headquarters="Mumbai, Maharashtra", company_type="public_listed",
        ticker_bse="500228", ticker_nse="JSWSTEEL", website="https://www.jswsteel.in",
        description="Part of the JSW Group (Sajjan Jindal); India's largest steel producer by "
                     "market capitalisation.",
    ),
    "sail": dict(
        name="Steel Authority of India Limited", short_name="SAIL", country="India",
        headquarters="New Delhi", company_type="state_owned",
        ticker_bse="500113", ticker_nse="SAIL", website="https://www.sail.co.in",
        description="Majority Government of India-owned integrated steel producer.",
    ),
    "amns_india": dict(
        name="ArcelorMittal Nippon Steel India Limited", short_name="AM/NS India", country="India",
        headquarters="Mumbai, Maharashtra", company_type="joint_venture",
        description="Formed from the 2019 acquisition of Essar Steel; owned via AMNS Luxembourg "
                     "Holding SA (60% ArcelorMittal, 40% Nippon Steel). Long-term plan to reach 40 "
                     "million tonnes annual capacity via its Hazira (Gujarat) expansion, plus a "
                     "greenfield project under way in Andhra Pradesh.",
    ),
    "jspl": dict(
        name="Jindal Steel & Power Limited", short_name="Jindal Steel & Power", country="India",
        headquarters="O. P. Jindal Marg, Hisar, Haryana 125005", company_type="public_listed",
        cin="L27105HR1979PLC009913", ticker_bse="532286", ticker_nse="JINDALSTEL",
        website="https://www.jindalsteelpower.com",
        description="Flagship company of the O. P. Jindal Group, founded 1979; built India's first "
                     "coal-gasification-based DRI plant (Angul, Odisha) to cut coking-coal import "
                     "dependence - the same import dependence Tata Steel's Gladstone-to-Dhamra "
                     "shipping route (seeded earlier) is an example of.",
    ),
    "arcelormittal": dict(
        name="ArcelorMittal S.A.", short_name="ArcelorMittal", country="Luxembourg",
        company_type="public_listed", website="https://corporate.arcelormittal.com",
        description="One of the world's largest steelmakers; 60% owner of AM/NS India.",
    ),
}

# (company_key, metric_type, segment, value, unit, period_label, observed_date, source_name, source_url, notes)
METRICS = [
    ("jsw_steel", "revenue", "Consolidated", "168824", "INR crore", "FY2024-25", "2025-03-31",
     "JSW Steel Q4 FY2025 press release",
     "https://www.jswsteel.in/wp-content/uploads/2025/11/JSW-Steel_Press-Release-Q4FY25.pdf", ""),
    ("jsw_steel", "market_cap", "Consolidated", "319670", "INR crore", "Market cap (screener.in, live)",
     None, "screener.in", "https://www.screener.in/company/JSWSTEEL/",
     "Larger than Tata Steel's ~₹2,02,108cr market cap despite broadly comparable scale by revenue - "
     "a real valuation gap, not a data inconsistency."),
    ("jsw_steel", "production_volume", "Consolidated", "7.63", "million tonnes crude steel / quarter",
     "Q4 FY2024-25", "2025-03-31", "JSW Steel Q4 FY2025 press release",
     "https://www.jswsteel.in/wp-content/uploads/2025/11/JSW-Steel_Press-Release-Q4FY25.pdf",
     "Described as JSW's highest-ever quarterly crude steel production."),
    ("sail", "market_cap", "Consolidated", "65964", "INR crore", "Market cap (screener.in, live)", None,
     "screener.in", "https://www.screener.in/company/SAIL/consolidated/", ""),
    ("sail", "revenue", "Consolidated", "31998", "INR crore", "Quarter ended Sep 2026", "2026-09-30",
     "stockanalysis.com", "https://stockanalysis.com/quote/nse/SAIL/revenue/",
     "Quarterly, not annualised; up 19.8% YoY."),
    ("jspl", "revenue", "Consolidated", "61405", "INR crore", "FY2024-25", "2025-03-31",
     "screener.in", "https://www.screener.in/company/JINDALSTEL/consolidated/", ""),
    ("jspl", "market_cap", "Consolidated", "114484", "INR crore", "Market cap (screener.in, live)", None,
     "screener.in", "https://www.screener.in/company/JINDALSTEL/consolidated/", ""),
    ("jspl", "production_capacity", "Consolidated", "9.6", "million tonnes/year liquid steel", "current",
     None, "HDFC Securities research note (25 Jun 2025)",
     "https://static.hdfcsec.com/research/reports/0197a537f2647bac944830997e192f99.pdf",
     "Finished-steel capacity is lower, at 7.25 MTPA, across integrated plants in Raigarh "
     "(Chhattisgarh), Angul (Odisha) and Patratu (Jharkhand); JSPL also runs a 2 MTPA facility in "
     "Oman (Jindal Shadeed) - a foreign capacity footprint, same as Tata Steel's UK/Netherlands/"
     "Thailand operations."),
    ("amns_india", "production_capacity", "Consolidated", "40", "million tonnes/year (long-term target)",
     "long-term plan, Hazira expansion", None,
     "ArcelorMittal corporate site - AM/NS India investor day",
     "https://corporate.arcelormittal.com/media/news/regulatory-news/arcelormittal-holds-investor-day-in-india",
     "This is a stated long-term target, not AM/NS India's current actual capacity, which this "
     "project did not find a reliably dated figure for - left out rather than estimated."),
]

# (from_key, to_key, stake_percent, notes, evidence)
OWNERSHIP_EDGES = [
    dict(
        from_key="arcelormittal", to_key="amns_india", stake_percent="60.00",
        notes="AM/NS India is owned via AMNS Luxembourg Holding SA.",
        evidence=[
            ("other", "ArcelorMittal holds investor day in India", "ArcelorMittal",
             "https://corporate.arcelormittal.com/media/news/regulatory-news/arcelormittal-holds-investor-day-in-india",
             "2024-09-25", "AM/NS India - a 60/40 joint venture between ArcelorMittal and Nippon Steel."),
        ],
    ),
    dict(
        from_key="nippon_steel_existing", to_key="amns_india", stake_percent="40.00",
        notes="The same Nippon Steel Corporation already in this database as Tata Steel's 2002 "
              "technology partner. Nippon Steel is thus simultaneously a Tata Steel partner and a "
              "part-owner of a Tata Steel competitor - a real structural fact, not a contradiction "
              "this project is papering over.",
        evidence=[
            ("other", "AM/NS India acquires land for a construction site... in Andhra Pradesh",
             "Nippon Steel Corporation",
             "https://www.nipponsteel.com/en/newsroom/news/2025/20250328_100.html", "2025-03-28",
             "Nippon Steel 40.0%, ArcelorMittal 60.0% (consolidated as equity-method affiliate by "
             "both Nippon Steel and AM)."),
        ],
    ),
]


class Command(BaseCommand):
    help = "Seed the competitor/peer set for Tata Steel's sector (run after seed_tata_steel)."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            iron_steel_sector = Sector.objects.get(name="Iron & Steel Manufacturing")
            nippon_steel = Company.objects.get(name="Nippon Steel Corporation")
        except (Sector.DoesNotExist, Company.DoesNotExist) as exc:
            raise CommandError(
                "Required sector/company not found. Run seed_tata_steel first."
            ) from exc

        company_objs = {"nippon_steel_existing": nippon_steel}
        for key, fields in NEW_COMPANIES.items():
            fields = dict(fields)
            fields["sector"] = iron_steel_sector
            obj, _ = Company.objects.update_or_create(name=fields["name"], defaults=fields)
            company_objs[key] = obj
        self.stdout.write(self.style.SUCCESS(f"Competitor companies ready: {len(NEW_COMPANIES)}"))

        metric_count = 0
        for (company_key, metric_type, segment, value, unit, period_label, observed_date,
             source_name, source_url, notes) in METRICS:
            MetricObservation.objects.update_or_create(
                company=company_objs[company_key], metric_type=metric_type, segment=segment,
                period_label=period_label,
                defaults=dict(value=value, unit=unit, observed_date=observed_date,
                              source_name=source_name, source_url=source_url, notes=notes),
            )
            metric_count += 1
        self.stdout.write(self.style.SUCCESS(f"Metric observations ready: {metric_count}"))

        edge_count = 0
        evidence_count = 0
        for oe in OWNERSHIP_EDGES:
            edge, _ = RelationshipEdge.objects.update_or_create(
                from_company=company_objs[oe["from_key"]], to_company=company_objs[oe["to_key"]],
                relationship_type="parent_of",
                defaults=dict(
                    direction="ownership", stake_percent=oe["stake_percent"],
                    verification_status="verified", confidence_score=90, is_foreign=True,
                    notes=oe["notes"],
                ),
            )
            edge.evidence_items.all().delete()
            for source_type, title, publisher, url, published_date, excerpt in oe["evidence"]:
                Evidence.objects.create(
                    edge=edge, source_type=source_type, title=title, publisher=publisher, url=url,
                    published_date=published_date, excerpt=excerpt,
                )
                evidence_count += 1
            edge_count += 1
        self.stdout.write(self.style.SUCCESS(f"Ownership edges ready: {edge_count}; evidence ready: {evidence_count}"))
        self.stdout.write(self.style.SUCCESS("Done."))

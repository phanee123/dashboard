"""
Layer 5: multi-period, segment-level financials.

A single revenue number for a single year is a trivia fact, not a
financial profile. This layer adds a multi-year standalone-vs-consolidated
series (from Tata Steel's own "Financial Highlights" annexures, which are
internally consistent across report vintages - verified by the FY2024-25
figures matching exactly between the 2024-25 and 2025-26 annexures), plus
geographic/business-segment revenue and EBITDA.

It deliberately keeps one uncomfortable real fact rather than smoothing it
away: in H1 FY2025-26, Tata Steel's UK operations ran an EBITDA *loss*
(-£107 million) while the Netherlands and India segments were profitable.
A single blended "EBITDA" figure would have hidden that.

Depends on seed_tata_steel having created the Tata Steel company row and
its one pre-existing (legacy, pre-`segment`-field) revenue/production/
employees/market-cap observations - those are backfilled with a segment
value here rather than duplicated. Re-running this command is safe:
everything is upserted by (company, metric_type, segment, period_label).

Run with:  python manage.py seed_financial_history
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import Company, MetricObservation

# (metric_type, segment, value, unit, period_label, observed_date, source_name, source_url, notes)
METRICS = [
    # --- Standalone vs consolidated revenue, 3-year series ---
    # (FY2024-25 consolidated revenue already exists as a legacy row, backfilled above - not repeated here.)
    ("revenue", "Standalone", "140932.65", "INR crore", "FY2023-24", "2024-03-31",
     "Tata Steel Financial Highlights (Integrated Report 2024-25)",
     "https://www.tatasteel.com/investors/integrated-report-2024-25/pdf/Tata-Steel-IR-2024-25-financial-highlights.pdf",
     ""),
    ("revenue", "Standalone", "132516.66", "INR crore", "FY2024-25", "2025-03-31",
     "Tata Steel Financial Highlights (Integrated Report 2024-25, confirmed again in 2025-26 edition)",
     "https://www.tatasteel.com/investors/integrated-report-2024-25/pdf/Tata-Steel-IR-2024-25-financial-highlights.pdf",
     ""),
    ("revenue", "Standalone", "139720.22", "INR crore", "FY2025-26", "2026-03-31",
     "Tata Steel Financial Highlights (Integrated Report 2025-26)",
     "https://www.tatasteel.com/investors/integrated-report-2025-26/pdf/Financial%20Highlights.pdf", ""),
    ("revenue", "Consolidated", "229170.78", "INR crore", "FY2023-24", "2024-03-31",
     "Tata Steel Financial Highlights (Integrated Report 2024-25)",
     "https://www.tatasteel.com/investors/integrated-report-2024-25/pdf/Tata-Steel-IR-2024-25-financial-highlights.pdf",
     ""),
    ("revenue", "Consolidated", "232139.94", "INR crore", "FY2025-26", "2026-03-31",
     "Tata Steel Financial Highlights (Integrated Report 2025-26)",
     "https://www.tatasteel.com/investors/integrated-report-2025-26/pdf/Financial%20Highlights.pdf",
     "Up 6.22% YoY per stockanalysis.com's revenue history, consistent with the FY2024-25 base figure."),

    # --- Consolidated EBITDA, 4-year series ---
    ("ebitda", "Consolidated", "32698", "INR crore", "FY2022-23", "2023-03-31",
     "Tata Steel Integrated Report 2023-24 - Financial Capital page",
     "https://www.tatasteel.com/investors/integrated-report-2023-24/financial-capital.html",
     "Given as the prior-year (PY) comparative in the FY2023-24 commentary."),
    ("ebitda", "Consolidated", "23402", "INR crore", "FY2023-24", "2024-03-31",
     "Tata Steel Integrated Report 2023-24 - Financial Capital page",
     "https://www.tatasteel.com/investors/integrated-report-2023-24/financial-capital.html", ""),
    ("ebitda", "Consolidated", "25802", "INR crore", "FY2024-25", "2025-03-31",
     "Tata Steel Q4 FY2025 results press release",
     "https://www.tatasteel.com/media/23827/4qfy2025-press-release.pdf", ""),
    ("ebitda", "Consolidated", "34848", "INR crore", "FY2025-26", "2026-03-31",
     "Tata Steel FY2026 (twelve months ended 31 March 2026) results press release",
     "https://www.tatasteel.com/newsroom/press-releases/india/2026/tata-steel-reports-consolidated-ebitda-of-rs-34-848-crores-and-profit-after-tax-of-rs-10-886-crores-for-the-twelve-months-ended-march-31-2026/",
     "Up 35% YoY; consolidated EBITDA margin 15%, a 320-bps improvement YoY."),

    # --- Net profit (PAT), net worth, net debt, capacity ---
    ("net_profit", "Consolidated", "10886", "INR crore", "FY2025-26", "2026-03-31",
     "Tata Steel FY2026 results press release",
     "https://www.tatasteel.com/newsroom/press-releases/india/2026/tata-steel-reports-consolidated-ebitda-of-rs-34-848-crores-and-profit-after-tax-of-rs-10-886-crores-for-the-twelve-months-ended-march-31-2026/",
     ""),
    ("net_profit", "Consolidated", "3174", "INR crore", "FY2024-25", "2025-03-31",
     "Tata Steel Tax Transparency Report 2025",
     "https://www.tatasteel.com/media/24289/tata-steel-tax-transparency-report-2025.pdf",
     "'While the consolidated revenues declined 5% due to lower prices, the EBITDA rose 10% "
     "year-on-year... and the Profit after Tax stood at ₹3,174 crore versus a loss in FY2024.' "
     "Note the much lower PAT than the FY2024-25 standalone PBT of ₹18,718.84 crore implies - "
     "consistent with loss-making European operations dragging down the consolidated figure; "
     "this project did not independently verify which exact consolidation scope the ₹3,174 crore "
     "figure covers beyond what the report itself states."),
    ("net_worth", "Consolidated", "135222", "INR crore", "FY2023-24", "2024-03-31",
     "Tata Steel Integrated Report 2023-24 - Business Model page",
     "https://www.tatasteel.com/investors/integrated-report-2023-24/business-model.html", ""),
    ("net_debt", "Consolidated", "38024", "INR crore", "FY2023-24", "2024-03-31",
     "Tata Steel Integrated Report 2023-24 - Business Model page",
     "https://www.tatasteel.com/investors/integrated-report-2023-24/business-model.html", ""),
    ("production_capacity", "Consolidated", "20.6", "million tonnes per annum", "FY2023-24", "2024-03-31",
     "Tata Steel Integrated Report 2023-24 - Business Model page",
     "https://www.tatasteel.com/investors/integrated-report-2023-24/business-model.html",
     "Installed crude steel capacity; a separately-found 2023/24-era source gave 21.6 MTPA for "
     "'Jamshedpur, Kalinganagar, Meramandali and Gamharia' combined capacity - kept as a second, "
     "undated figure in the FY2023-24 revenue edge notes rather than reconciled, since this project "
     "could not confirm whether the two figures use the same scope and measurement date."),

    # --- India segment, full year FY2025-26 ---
    ("revenue", "Consolidated: India", "140302", "INR crore", "FY2025-26", "2026-03-31",
     "Tata Steel FY2026 results press release",
     "https://www.tatasteel.com/media/25700/4qfy2026-press-release.pdf", ""),
    ("ebitda", "Consolidated: India", "34272", "INR crore", "FY2025-26", "2026-03-31",
     "Tata Steel FY2026 results press release",
     "https://www.tatasteel.com/media/25700/4qfy2026-press-release.pdf", "24% EBITDA margin."),

    # --- Netherlands & UK, half-year FY2025-26 (native currency; shows the UK loss) ---
    ("revenue", "Consolidated: Netherlands", "3070", "EUR million", "H1 FY2025-26", "2025-09-30",
     "Tata Steel half-year FY2025-26 results press release",
     "https://www.tatasteel.com/newsroom/press-releases/india/2025/tata-steel-reports-consolidated-ebitda-of-rs-9-106-crores-for-the-quarter-and-rs-16-585-crores-for-the-half-year-ended-september-30-2025/",
     ""),
    ("ebitda", "Consolidated: Netherlands", "155", "EUR million", "H1 FY2025-26", "2025-09-30",
     "Tata Steel half-year FY2025-26 results press release",
     "https://www.tatasteel.com/newsroom/press-releases/india/2025/tata-steel-reports-consolidated-ebitda-of-rs-9-106-crores-for-the-quarter-and-rs-16-585-crores-for-the-half-year-ended-september-30-2025/",
     "EBITDA doubled YoY - profitable, unlike the UK segment the same half-year."),
    ("revenue", "Consolidated: UK", "1041", "GBP million", "H1 FY2025-26", "2025-09-30",
     "Tata Steel half-year FY2025-26 results press release",
     "https://www.tatasteel.com/newsroom/press-releases/india/2025/tata-steel-reports-consolidated-ebitda-of-rs-9-106-crores-for-the-quarter-and-rs-16-585-crores-for-the-half-year-ended-september-30-2025/",
     ""),
    ("ebitda", "Consolidated: UK", "-107", "GBP million", "H1 FY2025-26", "2025-09-30",
     "Tata Steel half-year FY2025-26 results press release",
     "https://www.tatasteel.com/newsroom/press-releases/india/2025/tata-steel-reports-consolidated-ebitda-of-rs-9-106-crores-for-the-quarter-and-rs-16-585-crores-for-the-half-year-ended-september-30-2025/",
     "An EBITDA *loss* - kept as a negative figure rather than omitted, because a blended group "
     "EBITDA figure would hide that the UK segment was loss-making this half-year while India and "
     "the Netherlands were not. Loss halved YoY."),

    # --- Remaining geographic/business segments, full year FY2025-26 (INR, third-party aggregator) ---
    ("revenue", "Consolidated: Netherlands", "61355", "INR crore", "FY2025-26", "2026-03-31",
     "stockanalysis.com (third-party aggregator of Tata Steel's own segment disclosure)",
     "https://stockanalysis.com/quote/nse/TATASTEEL/revenue/", "21.0% of consolidated revenue."),
    ("revenue", "Consolidated: Other Trade Related Operations", "39562", "INR crore", "FY2025-26",
     "2026-03-31", "stockanalysis.com (third-party aggregator of Tata Steel's own segment disclosure)",
     "https://stockanalysis.com/quote/nse/TATASTEEL/revenue/", "13.5% of consolidated revenue."),
    ("revenue", "Consolidated: UK", "23333", "INR crore", "FY2025-26", "2026-03-31",
     "stockanalysis.com (third-party aggregator of Tata Steel's own segment disclosure)",
     "https://stockanalysis.com/quote/nse/TATASTEEL/revenue/", "8.0% of consolidated revenue."),
    ("revenue", "Consolidated: South-East Asia", "8605", "INR crore", "FY2025-26", "2026-03-31",
     "stockanalysis.com (third-party aggregator of Tata Steel's own segment disclosure)",
     "https://stockanalysis.com/quote/nse/TATASTEEL/revenue/", "2.9% of consolidated revenue."),
    ("revenue", "Consolidated: NINL", "5282", "INR crore", "FY2025-26", "2026-03-31",
     "stockanalysis.com (third-party aggregator of Tata Steel's own segment disclosure)",
     "https://stockanalysis.com/quote/nse/TATASTEEL/revenue/",
     "1.8% of consolidated revenue; NINL also appears separately in the ownership layer as a "
     "100%-owned subsidiary pending amalgamation into Tata Steel itself."),
    ("revenue", "Consolidated: Rest of World", "1795", "INR crore", "FY2025-26", "2026-03-31",
     "stockanalysis.com (third-party aggregator of Tata Steel's own segment disclosure)",
     "https://stockanalysis.com/quote/nse/TATASTEEL/revenue/", "0.6% of consolidated revenue."),
]


class Command(BaseCommand):
    help = "Seed multi-year, segment-level financials for Tata Steel (run after seed_tata_steel)."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            tata_steel = Company.objects.get(name="Tata Steel Limited")
        except Company.DoesNotExist as exc:
            raise CommandError("Tata Steel Limited not found. Run seed_tata_steel first.") from exc

        backfilled = MetricObservation.objects.filter(
            company=tata_steel, metric_type__in=["revenue", "production_volume", "market_cap", "employees"],
        ).update(segment="Consolidated")
        self.stdout.write(self.style.SUCCESS(f"Backfilled segment='Consolidated' on {backfilled} legacy row(s)"))

        count = 0
        for (metric_type, segment, value, unit, period_label, observed_date, source_name, source_url,
             notes) in METRICS:
            MetricObservation.objects.update_or_create(
                company=tata_steel, metric_type=metric_type, segment=segment, period_label=period_label,
                defaults=dict(value=value, unit=unit, observed_date=observed_date,
                              source_name=source_name, source_url=source_url, notes=notes),
            )
            count += 1

        self.stdout.write(self.style.SUCCESS(f"Metric observations ready: {count}"))
        self.stdout.write(self.style.SUCCESS("Done."))

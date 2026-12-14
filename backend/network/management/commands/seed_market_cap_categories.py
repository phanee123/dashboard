"""
Seeds real, AMFI-derived market-cap tier classifications (Large/Mid/Small
Cap) for the listed Iron & Steel, Copper and Aluminium companies seeded so
far. Deliberately scoped to this pass's companies - Tata Steel's
downstream customers (Tata Motors, Mahindra, etc.) aren't classified yet,
not because they lack a tier, but because that wasn't part of this
research pass.

Methodology, stated plainly because most of this is a derivation, not a
verbatim copy of a published per-company rank: SEBI's large/mid/small-cap
rule is a RANK among every listed company (top 100 / 101st-250th /
251st+), re-published by AMFI roughly every six months - this project
doesn't have (and can't efficiently get) the full ~2,000-company ranked
list to look up an exact rank for each company here. What IS available
and cited is AMFI's most recent (July 2026) large-cap and mid-cap cutoff
*market-cap values* (~INR 1,06,300 crore and ~INR 33,500 crore
respectively, per Mata Securities' published analysis of that list) -
each company's own already-cited market cap is compared against those
cutoffs. That is an honest approximation, not a verified line-item
lookup, and every record says so; where a company sits close to a cutoff
(Hindustan Copper, ~INR 4,900 crore above the mid-cap floor), that is
flagged too. One company - Jindal Steel & Power - has a DIRECT, better-
than-derived citation: a named source reporting AMFI's own July 2026
reshuffle explicitly moved it from Mid Cap to Large Cap, which also
happens to agree with the cutoff-based derivation for every other entry.

Run with:  python manage.py seed_market_cap_categories (after seed_metals_subsectors)
"""

from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import Company, MarketCapCategory, MetricObservation

CUTOFF_NOTE = (
    "Derived by comparing this company's own cited market cap against AMFI's July 2026 Large-Cap "
    "(~INR 1,06,300 crore) / Mid-Cap (~INR 33,500 crore) cutoff values (Mata Securities' published "
    "analysis of that list) - not a verified line-item from the official per-company rank list, "
    "which this project doesn't have efficient access to."
)

# (company_name, category, rank, effective_date, source_name, source_url, notes)
CATEGORIES = [
    ("Tata Steel Limited", "large_cap", None, date(2026, 7, 1),
     "Derived from market cap vs. AMFI cutoffs; also directly described as large-cap by IncredMoney",
     "https://www.incredmoney.com/stocks/tata-steel-ltd-peer-comparison",
     f"Market cap ~INR 2,02,108 crore, well above the large-cap cutoff. {CUTOFF_NOTE}"),
    ("JSW Steel Limited", "large_cap", None, date(2026, 7, 1),
     "Derived from market cap (Screener.in) vs. AMFI cutoffs",
     "https://www.screener.in/company/JSWSTEEL/consolidated/",
     f"Market cap ~INR 3,22,042 crore, well above the large-cap cutoff. {CUTOFF_NOTE}"),
    ("Steel Authority of India Limited", "mid_cap", None, date(2026, 7, 1),
     "Derived from market cap (Screener.in) vs. AMFI cutoffs",
     "https://www.screener.in/company/SAIL/consolidated/",
     f"Market cap ~INR 65,964 crore - comfortably inside the mid-cap band. {CUTOFF_NOTE}"),
    ("Jindal Steel & Power Limited", "large_cap", None, date(2026, 7, 1),
     "Mata Securities, via matasec.substack.com - \"AMFI's Latest: 9 Stocks Enter the Large Cap Basket\"",
     "https://matasec.substack.com/p/amfis-stock-categorization-update-8fc",
     "Directly named in AMFI's July 2026 reshuffle as upgraded from Mid Cap to Large Cap (one of "
     "eight such upgrades) - a direct citation, not a derivation, and it agrees with comparing its "
     "~INR 1,13,128 crore market cap (Screener.in) against the cutoffs above."),
    ("Hindustan Copper Limited", "mid_cap", None, date(2026, 7, 1),
     "Derived from market cap (dhan.co) vs. AMFI cutoffs",
     "https://dhan.co/stocks/hindustan-copper-ltd-historical-market-cap/",
     f"Market cap ~INR 38,444 crore - only ~INR 4,900 crore above the mid-cap floor, so this one "
     f"sits closer to the Small Cap boundary than most entries here. {CUTOFF_NOTE}"),
    ("Hindalco Industries Limited", "large_cap", None, date(2026, 7, 1),
     "Derived from market cap (Screener.in) vs. AMFI cutoffs",
     "https://www.screener.in/company/HINDALCO/",
     f"Market cap ~INR 2,07,801 crore, well above the large-cap cutoff. {CUTOFF_NOTE}"),
    ("Vedanta Limited", "mid_cap", None, date(2026, 7, 1),
     "Derived from market cap (Screener.in, consolidated) vs. AMFI cutoffs",
     "https://www.screener.in/company/VEDL/consolidated/",
     f"Market cap ~INR 91,933 crore post-demerger - inside the mid-cap band, below the large-cap "
     f"cutoff. {CUTOFF_NOTE}"),
    ("National Aluminium Company Limited", "mid_cap", None, date(2026, 7, 1),
     "Derived from market cap (Screener.in) vs. AMFI cutoffs",
     "https://www.screener.in/company/NATIONALUM/consolidated/",
     f"Market cap ~INR 54,419 crore - comfortably inside the mid-cap band. {CUTOFF_NOTE}"),
    ("Vedanta Aluminium Metal Limited", "large_cap", None, date(2026, 7, 1),
     "Derived from market cap (univest.in) vs. AMFI cutoffs",
     "https://univest.in/blogs/why-vedanta-aluminium-metal-ltd-share-price-rise-today-2026",
     f"Market cap ~INR 1,45,466 crore, above the large-cap cutoff despite only having listed in "
     f"June 2026. {CUTOFF_NOTE}"),
    ("Adani Enterprises Limited", "large_cap", None, date(2026, 7, 1),
     "Derived from market cap (Screener.in) vs. AMFI cutoffs",
     "https://www.screener.in/company/ADANIENT/consolidated/",
     f"Market cap ~INR 3,33,796 crore, well above the large-cap cutoff. {CUTOFF_NOTE}"),
]

# Fills the one market-cap gap left over from the metals sub-sector pass
# (company_name, metric_type, segment, value, unit, period_label, observed_date, source_name, source_url, notes)
METRICS = [
    ("Vedanta Aluminium Metal Limited", "market_cap", "", "145466", "INR crore", "snapshot", None,
     "univest.in", "https://univest.in/blogs/why-vedanta-aluminium-metal-ltd-share-price-rise-today-2026",
     "Point-in-time market cap."),
    ("Adani Enterprises Limited", "market_cap", "", "333796", "INR crore", "snapshot", None,
     "Screener.in (consolidated)", "https://www.screener.in/company/ADANIENT/consolidated/",
     "Point-in-time market cap."),
]


class Command(BaseCommand):
    help = "Seed AMFI-derived market-cap tier classifications (run after seed_metals_subsectors)."

    @transaction.atomic
    def handle(self, *args, **options):
        count = 0
        for name, category, rank, effective_date, source_name, source_url, notes in CATEGORIES:
            try:
                company = Company.objects.get(name=name)
            except Company.DoesNotExist as exc:
                raise CommandError(f"Company '{name}' not found - run earlier seed commands first.") from exc
            if not company.is_listed:
                raise CommandError(
                    f"'{name}' has no NSE/BSE ticker (Company.is_listed is False) - a market-cap "
                    "category would be meaningless for it. Check the company record before adding one."
                )
            MarketCapCategory.objects.update_or_create(
                company=company, effective_date=effective_date,
                defaults=dict(category=category, rank=rank, source_name=source_name,
                              source_url=source_url, notes=notes),
            )
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Market cap categories ready: {count}"))

        metric_count = 0
        for (name, metric_type, segment, value, unit, period_label, observed_date,
             source_name, source_url, notes) in METRICS:
            company = Company.objects.get(name=name)
            MetricObservation.objects.update_or_create(
                company=company, metric_type=metric_type, segment=segment, period_label=period_label,
                defaults=dict(value=value, unit=unit, observed_date=observed_date,
                              source_name=source_name, source_url=source_url, notes=notes),
            )
            metric_count += 1
        self.stdout.write(self.style.SUCCESS(f"Metric observations ready: {metric_count}"))
        self.stdout.write(self.style.SUCCESS("Done."))

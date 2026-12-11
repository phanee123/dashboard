"""
Layer 4: credit rating actions from five agencies.

Rating-agency rationale reports are free, dated, and - the actual reason
this layer earns its place - they explicitly discuss the things this
project cares about: parent/group support, leverage, and (for ICRA on
Tata Sons) the whole promoter chain. They also show something a single
"credit rating" field never would: agencies disagree. Tata Steel carries a
top-tier AAA/A1+ domestic rating alongside a much lower BBB/Baa2
international-scale rating from the same underlying credit quality, which
is a real and informative fact, not a data error.

Depends on seed_tata_steel having created the Tata Steel company row.
Re-running this command is safe: ratings are upserted by (company, agency,
rating_type).

Run with:  python manage.py seed_credit_ratings
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import Company, CreditRating

# (agency, rating_type, grade, outlook, rating_date, previous_grade, previous_outlook,
#  rationale_excerpt, source_name, source_url, notes)
RATINGS = [
    ("care", "Long-term bank facilities and instruments", "AA+", "stable", "2026-07-12", "AA", "negative",
     "The rating reaffirmation for Tata Steel Limited's (TSL's) long-term bank facilities and "
     "instruments, continues to reflect the company's prominent reputation as a legacy steel "
     "producer in India, with significant international presence through its operations in the "
     "UK, the Netherlands, and Thailand.",
     "CARE Ratings", "https://www.careratings.com/upload/CompanyFiles/PR/202607120713_Tata_Steel_Limited.pdf",
     "Upgraded from 'AA' (Negative) to 'AA+' (Stable) on 8 July 2021; reaffirmed at AA+/Stable "
     "repeatedly since (at least July 2023, October 2024, September 2025 and July 2026)."),
    ("icra", "Short-term (commercial paper / bank lines)", "A1+", "", "2026-07-01", "", "",
     "The rating reaffirmation also reflects TSL's status as a strategically important entity of "
     "the Tata Group, and the demonstrated support from the promoter, Tata Sons Private Limited "
     "(Tata Sons, rated [ICRA]AAA (Stable)/[ICRA]A1+), strengthening its credit profile.",
     "ICRA", "https://www.icra.in/Rating/GetRationalReportFilePdf?id=136106",
     "A1+ is ICRA's top short-term grade; confirmed unchanged across multiple rationale reports "
     "(including February 2022 and this 2026 reaffirmation). ICRA's long-term letter grade for "
     "Tata Steel itself was not confirmed in the sources checked here, so is left blank rather "
     "than guessed - unlike the other four agencies in this layer."),
    ("moodys", "Issuer rating (international scale)", "Baa2", "stable", "2026-05-29", "Baa3", "stable",
     "", "Moody's Ratings (via Tata Steel BSE/NSE filing)",
     "https://nse-bse-announcements.s3.ap-south-1.amazonaws.com/tatasteel/NIDHIFADNAVIS_29052026184713_BSENSE_Combined.pdf",
     "Upgraded from 'Baa3 (Stable)' to 'Baa2 (Stable)' on 29 May 2026."),
    ("india_ratings", "Debt instrument rating (domestic scale)", "AAA", "stable", "2025-02-11", "AA+", "positive",
     "", "India Ratings (a Fitch Group company), via Tata Steel BSE/NSE filing",
     "https://www.tatasteel.com/media/23406/tata-steel-credit-rating-2-25.pdf",
     "Upgraded from 'AA+' (Positive) to 'AAA' (Stable) on 11 February 2025 - India Ratings' top "
     "grade, and the highest domestic-scale rating among the five agencies tracked here."),
    ("sp_global", "Issuer credit rating (international scale)", "BBB", "stable", "2025-12-24", "BBB-", "",
     "S&P's view that higher volumes and cost-reduction initiatives can balance the effects of "
     "recently announced growth projects on Tata Steel's leverage metrics.",
     "S&P Global Ratings, via Tata Steel BSE/NSE filing",
     "https://www.tatasteel.com/media/25235/tata-steel-limited-announcement-update-credit-rating.pdf",
     "Affirmed at 'BBB' (Stable) on 24 December 2025, re-affirmed again around December 2026 per "
     "a third-party rating-news aggregator (cbonds.com). In October 2021, S&P had raised Tata "
     "Steel two notches to 'BBB-' from 'BB', returning it to investment grade after 14 years, "
     "citing the likelihood that Tata Sons would provide extraordinary financial support if "
     "needed - the same group-support logic ICRA cites above."),
]


class Command(BaseCommand):
    help = "Seed credit-rating-agency actions for Tata Steel (run after seed_tata_steel)."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            tata_steel = Company.objects.get(name="Tata Steel Limited")
        except Company.DoesNotExist as exc:
            raise CommandError("Tata Steel Limited not found. Run seed_tata_steel first.") from exc

        count = 0
        for (agency, rating_type, grade, outlook, rating_date, previous_grade, previous_outlook,
             rationale_excerpt, source_name, source_url, notes) in RATINGS:
            CreditRating.objects.update_or_create(
                company=tata_steel, agency=agency, rating_type=rating_type,
                defaults=dict(
                    grade=grade, outlook=outlook, rating_date=rating_date,
                    previous_grade=previous_grade, previous_outlook=previous_outlook,
                    rationale_excerpt=rationale_excerpt, source_name=source_name,
                    source_url=source_url, notes=notes,
                ),
            )
            count += 1

        self.stdout.write(self.style.SUCCESS(f"Credit ratings ready: {count}"))
        self.stdout.write(self.style.SUCCESS("Done."))

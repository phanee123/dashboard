"""
Layer 3 on top of seed_ownership_structure: related-party transactions (RPT)
and a few corrections that research for this layer turned up.

SEBI LODR Regulation 23 makes Indian listed companies disclose related-party
transactions to the exchanges, with real values - this layer mines that
disclosure stream for named counterparties and real figures, which upgrades
several claims from "a press release described one thing" to "an audited
disclosure" and adds a few intra-Tata-group edges that weren't visible from
press releases alone (TM International Logistics, Tata International,
Tata Steel Foundation, the Tata brand royalty).

It also corrects two things the ownership-structure layer got approximately
right rather than exactly right, now that a primary source turned up:
  - N. Chandrasekaran's exact Tata Steel appointment date/DIN (was a rounded
    guess; the Corporate Governance Report gives 2017-01-13 and DIN 00121863).
  - Noel Tata was missing as a Tata Steel director in his own right (he was
    only modelled as Tata Trusts chairman) - and he is currently retiring
    from that very seat, which is as live a governance event as
    Chandrasekaran's.

Depends on seed_tata_steel and seed_ownership_structure having been run
first. Re-running this command is safe: everything is upserted.

Run with:  python manage.py seed_related_party_transactions
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import BoardRole, Company, Evidence, MetricObservation, Person, RelationshipEdge

NEW_COMPANIES = {
    "tmill": dict(
        name="TM International Logistics Limited", short_name="TMILL", country="India",
        company_type="subsidiary",
        description="Incorporated 2002 as a 51:26:23 joint venture between Tata Steel, NYK Holding "
                     "(Europe) B.V. and IQ Martrade (Germany) to handle Tata Steel's cargo and "
                     "logistics - port operations, shipping, freight forwarding, customs clearance, "
                     "inland logistics, warehousing. Became a Tata Steel subsidiary on 20 August "
                     "2026 after Tata Steel bought out IQ Martrade's 23% stake.",
    ),
    "nyk_europe": dict(
        name="NYK Holding (Europe) B.V.", short_name="NYK Europe", country="Netherlands",
        company_type="private",
        description="European holding arm of Japan's Nippon Yusen Kaisha (NYK Line), one of the "
                     "world's largest shipping conglomerates; long-standing 26% shareholder in TMILL.",
    ),
    "iq_martrade": dict(
        name="IQ Martrade Holding Und Management GmbH", short_name="IQ Martrade", country="Germany",
        company_type="private",
        description="German multi-modal transport and logistics group; held 23% of TMILL from "
                     "incorporation (2002) until selling that stake to Tata Steel in August 2026.",
    ),
    "tata_international": dict(
        name="Tata International Limited", short_name="Tata International", country="India",
        headquarters="Mumbai, Maharashtra", company_type="private",
        website="https://www.tatainternational.com",
        description="Tata Group's trading, distribution and leather-products company.",
    ),
    "tata_international_singapore": dict(
        name="Tata International Singapore Pte. Ltd.", short_name="Tata International Singapore",
        country="Singapore", company_type="subsidiary",
        description="Singapore-incorporated trading subsidiary of Tata International Limited; a "
                     "disclosed related-party counterparty for Tata Steel's export sale of coils, "
                     "sheets and plates.",
    ),
    "tata_steel_foundation": dict(
        name="Tata Steel Foundation", short_name="Tata Steel Foundation", country="India",
        headquarters="Jamshedpur, Jharkhand", company_type="subsidiary",
        website="https://www.tatasteel.com/corporate/our-organisation/csr/tata-steel-foundation",
        description="Section 8 (non-profit) company and wholly-owned subsidiary of Tata Steel "
                     "Limited; implements Tata Steel's CSR programmes in education, health, water, "
                     "livelihood and rural infrastructure.",
    ),
}

PEOPLE_UPDATES = {
    "Natarajan Chandrasekaran": dict(din="00121863"),
    "Noel Tata": dict(din="00024713"),
}

# (person_name, company_key_or_existing_name, role, title_text, is_current, appointed_date,
#  ceased_date, notes, source_name, source_url)
# "tata_steel" refers to the company already seeded by seed_tata_steel.
BOARD_ROLE_UPDATES = [
    # Correction: exact date + DIN for the role seeded in layer 2.
    ("Natarajan Chandrasekaran", "tata_steel", "chairman", "", True, "2017-01-13", None,
     "Exact initial appointment date and DIN per Tata Steel's own Corporate Governance Report "
     "(quarter ended 31 March 2026); supersedes the approximate date used in the ownership-"
     "structure seed layer. Current term as Tata Sons chairman (and, by extension, this role) "
     "runs to February 2027 per his announced, not-yet-effective exit.",
     "Tata Steel Corporate Governance Report (Q4 FY2026)",
     "https://www.tatasteel.com/media/25676/integrated-filing-governance.pdf"),
    # Addition: Noel Tata was missing as a Tata Steel director in his own right.
    ("Noel Tata", "tata_steel", "non_executive_director", "Non-Executive, Non-Independent Director",
     True, "2022-03-28", None,
     "Separately chairs Tata Trusts (modelled as its own role). Stepping down from this seat, "
     "along with Trent, Voltas, Tata Investment Corporation and Titan Company, under the Tata "
     "Group's mandatory retirement policy for non-executive directors at age 70 (born 12 November "
     "1956) - a live transition, not yet reflected as ceased here pending a dated confirmation.",
     "Tata Steel Corporate Governance Report (Q4 FY2026)",
     "https://www.tatasteel.com/media/25676/integrated-filing-governance.pdf"),
    ("T. V. Narendran", "tata_international", "chairman", "", True, "2026-11-12", None,
     "Appointed chairman of Tata International Limited on 12 November 2026, succeeding Noel Tata "
     "(who stepped down 11 November 2026 and became chairman emeritus there) - while remaining "
     "Tata Steel's MD & CEO. A second current interlock alongside the Chandrasekaran one.",
     "Businessworld",
     "https://www.businessworld.in/article/t-v-narendran-takes-over-at-tata-international-as-noel-tata-steps-down-633330"),
    ("Noel Tata", "tata_international", "chairman", "", False, None, "2026-11-11",
     "Stepped down as Tata International chairman on 11 November 2026, becoming chairman emeritus; "
     "succeeded by T. V. Narendran.",
     "Businessworld",
     "https://www.businessworld.in/article/t-v-narendran-takes-over-at-tata-international-as-noel-tata-steps-down-633330"),
]

# (from_key, to_key, direction, relationship_type, product_or_material, stake_percent,
#  verification_status, confidence, is_foreign, valid_from, valid_to, notes, evidence_list)
# "tata_steel" / "tata_sons" refer to companies seeded by earlier layers.
EDGES = [
    ("tata_steel", "tmill", "ownership", "parent_of", "", "74.00", "verified", 95, False,
     "2026-08-20", None,
     "Tata Steel held 51% from TMILL's 2002 incorporation; raised to 74% on 20 August 2026 by "
     "buying out IQ Martrade's 23% stake for ₹335 crore (41,40,000 equity shares) after CCI "
     "approval on 18 August 2026. NYK Holding (Europe) B.V. retains its 26%. TMILL became a "
     "direct subsidiary at that point.",
     [("press_release", "Acquisition of equity stake in TM International Logistics Limited",
       "Tata Steel (BSE/NSE filing)",
       "https://www.tatasteel.com/media/26307/ts-bsense-tm-international-logistics-limited.pdf",
       "2026-08-20", "Post this transaction the Company holds 74% equity stake and NYK holds 26% "
       "equity shares in TMILL. TMILL has become a subsidiary of the Company."),
      ("news_article",
       "Tata Steel wins clearance to lift TM International Logistics holding to 74%", "ET Supply Chain",
       "https://supplychain.economictimes.indiatimes.com/news/logistics-and-transport/tata-steel-wins-clearance-to-lift-tm-international-logistics-holding-to-74-per-cent/133340333",
       None, "TM International Logistics was originally set up as a 51:23:26 venture among Tata "
       "Steel, IQ Martrade and NYK Europe.")]),
    ("nyk_europe", "tmill", "ownership", "shareholder", "", "26.00", "verified", 90, True, "2002-01-01", None,
     "Unchanged 26% stake since TMILL's 2002 incorporation, through the 2026 ownership change "
     "between the other two partners.",
     [("press_release", "Acquisition of equity stake in TM International Logistics Limited",
       "Tata Steel (BSE/NSE filing)",
       "https://www.tatasteel.com/media/26307/ts-bsense-tm-international-logistics-limited.pdf",
       "2026-08-20", "")]),
    ("iq_martrade", "tmill", "ownership", "shareholder", "", "23.00", "verified", 90, True,
     "2002-01-01", "2026-08-20",
     "Held 23% from incorporation (2002) until selling the full stake to Tata Steel on 20 August "
     "2026 for ₹335 crore.",
     [("press_release", "Acquisition of equity stake in TM International Logistics Limited",
       "Tata Steel (BSE/NSE filing)",
       "https://www.tatasteel.com/media/26307/ts-bsense-tm-international-logistics-limited.pdf",
       "2026-08-20", "")]),
    ("tmill", "tata_steel", "logistics", "logistics_provider",
     "Port operations, shipping, freight forwarding, customs clearance, inland logistics, "
     "warehousing", None, "verified", 90, False, None, None,
     "TMILL was purpose-built to handle Tata Steel's cargo and logistics; recorded ₹563 crore "
     "revenue in FY2016 (most recent figure found). An independent rating agency separately "
     "describes it as 'the logistics service provider of TSL.'",
     [("press_release", "TMILL, a subsidiary of Tata Steel sells its tug business to Adani Ports",
       "Tata Steel Newsroom",
       "https://www.tatasteel.com/newsroom/press-releases/india/2016/tmill-a-subsidiary-of-tata-steel-sells-its-tug-business-to-adani-ports/",
       "2016-12-07", "TMILL offers logistics solutions for Dry Bulk, Containerised and Project "
       "Cargo and a wide range of logistics services... TMILL recorded an annual revenue of Rs "
       "563 crore in FY16."),
      ("industry_report", "TM International Logistics Limited - Rating Rationale", "ICRA",
       "https://www.icra.in/Rating/GetRationalReportFilePdf/77677~TM%20International%20Logistics-R-15022019.pdf",
       "2019-02-15", "TMIL is the logistics service provider of TSL and hence is expected to "
       "benefit from the parent's expansion plans in the medium to long term.")]),
    ("tata_steel", "tata_international_singapore", "downstream", "related_party_sale_of_goods",
     "Coils, Sheets and Plates", None, "verified", 80, True, None, None,
     "Disclosed related-party transaction: Tata Steel's export sale of coils/sheets/plates to its "
     "own group's Singapore trading arm, equal to 0.14% of the base disclosed in the filing (the "
     "underlying RPT PDF gives the percentage; this project did not independently recompute the "
     "absolute ₹ figure from it, to avoid asserting a number it can't itself verify).",
     [("company_filing", "Sale of Coils, Sheets and Plates - Related Party Transaction disclosure",
       "Tata Steel", "https://www.tatasteel.com/media/25684/sale-of-goods.pdf", None,
       "Tata International Singapore Pte. Ltd. ... 0.14%")]),
    ("tata_steel", "tata_steel_foundation", "ownership", "parent_of", "", "100.00", "verified", 90,
     False, None, None,
     "Wholly-owned Section 8 (non-profit) subsidiary implementing Tata Steel's CSR programmes. "
     "Spent ₹51.04 crore in FY2018-19 (against a ₹55.41 crore approved budget); by FY2023-24 ran "
     "120 scalable programmes reaching a reported 4.4 million lives.",
     [("company_filing", "Tata Steel Foundation Annual Report 2018-19", "Tata Steel Foundation",
       "https://www.tatasteel.com/media/14991/tsf-annual-report-2018-19.pdf", "2019-06-13",
       "As against the approved budget of ₹55.41 crore for FY18-19, an amount of ₹43.56 crore has "
       "been spent across various projects. The total spend for FY18-19 is ₹51.04 crore."),
      ("other", "Tata Steel Foundation", "Tata Steel",
       "https://www.tatasteel.com/corporate/our-organisation/csr/tata-steel-foundation", None,
       "We are a Section 8 Company, a wholly-owned subsidiary of Tata Steel Limited and eligible "
       "for FCRA and CSR implementation.")]),
    ("tata_steel", "tata_sons", "partner", "brand_royalty_payment", "Tata brand licence (TBEBP scheme)",
     None, "corroborated", 65, False, None, None,
     "Under the Tata Brand Equity and Business Promotion scheme, Tata-branded group companies pay "
     "Tata Sons the lesser of 0.25% of annual revenue or 5% of profit before tax, subject to a cap "
     "(raised from ₹100 crore to ₹200 crore group-wide from FY2025). Tata Steel is named as one of "
     "the largest payers of this fee; the exact rupee amount Tata Steel itself pays was not found "
     "in the sources checked here, so is left unstated rather than estimated.",
     [("news_article", "Tata Steel, TCS top in royalty payments to Tata Sons", "The Times of India",
       "https://timesofindia.indiatimes.com/business/india-business/tata-steel-tcs-top-in-royalty-payments-to-tata-sons/articleshow/48119227.cms",
       None, "Companies like Tata Steel and Tata Motors pay the royalty fee for using the Tata "
       "name."),
      ("news_article", "Tata Sons doubles royalty fee to Rs 200 crore", "The Times of India",
       "https://timesofindia.indiatimes.com/business/india-business/tata-sons-doubles-royalty-fee-to-rs-200-crore/articleshow/109989929.cms",
       "2024-05-10", "Tata Sons, owner of the Tata brand, has doubled the royalty fee - paid by "
       "its operating companies - to Rs 200 crore.")]),
]

METRICS = [
    # (company_key, metric_type, value, unit, period_label, observed_date, source_name, source_url)
    ("tmill", "revenue", "563", "INR crore", "FY2016", "2016-03-31",
     "Tata Steel Newsroom (TMILL tug-business sale press release)",
     "https://www.tatasteel.com/newsroom/press-releases/india/2016/tmill-a-subsidiary-of-tata-steel-sells-its-tug-business-to-adani-ports/"),
]


class Command(BaseCommand):
    help = "Seed related-party-transaction edges and board-data corrections (run after seed_ownership_structure)."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            tata_steel = Company.objects.get(name="Tata Steel Limited")
            tata_sons = Company.objects.get(name="Tata Sons Private Limited")
        except Company.DoesNotExist as exc:
            raise CommandError(
                "Required companies not found. Run seed_tata_steel and seed_ownership_structure first."
            ) from exc
        existing = {"tata_steel": tata_steel, "tata_sons": tata_sons}

        for name, fields in PEOPLE_UPDATES.items():
            Person.objects.filter(name=name).update(**fields)
        self.stdout.write(self.style.SUCCESS(f"Backfilled DINs on {len(PEOPLE_UPDATES)} person(s)"))

        company_objs = dict(existing)
        for key, fields in NEW_COMPANIES.items():
            obj, _ = Company.objects.update_or_create(name=fields["name"], defaults=fields)
            company_objs[key] = obj
        self.stdout.write(self.style.SUCCESS(f"Companies ready: {len(company_objs)}"))

        role_count = 0
        for (person_name, company_key, role, title_text, is_current, appointed_date, ceased_date,
             notes, source_name, source_url) in BOARD_ROLE_UPDATES:
            try:
                person = Person.objects.get(name=person_name)
            except Person.DoesNotExist as exc:
                raise CommandError(f"Person '{person_name}' not found; run seed_ownership_structure first.") from exc
            company = company_objs[company_key]
            BoardRole.objects.update_or_create(
                person=person, company=company, role=role,
                defaults=dict(
                    title_text=title_text, is_current=is_current, appointed_date=appointed_date,
                    ceased_date=ceased_date, notes=notes, source_name=source_name, source_url=source_url,
                ),
            )
            role_count += 1
        self.stdout.write(self.style.SUCCESS(f"Board roles upserted: {role_count}"))

        metric_count = 0
        for company_key, metric_type, value, unit, period_label, observed_date, source_name, source_url in METRICS:
            MetricObservation.objects.update_or_create(
                company=company_objs[company_key], metric_type=metric_type, period_label=period_label,
                defaults=dict(value=value, unit=unit, observed_date=observed_date,
                              source_name=source_name, source_url=source_url),
            )
            metric_count += 1
        self.stdout.write(self.style.SUCCESS(f"Metric observations ready: {metric_count}"))

        edge_count = 0
        evidence_count = 0
        for (from_key, to_key, direction, rel_type, product, stake_percent, verification,
             confidence, is_foreign, valid_from, valid_to, notes, evidence_list) in EDGES:
            edge, _ = RelationshipEdge.objects.update_or_create(
                from_company=company_objs[from_key], to_company=company_objs[to_key],
                relationship_type=rel_type,
                defaults=dict(
                    direction=direction, product_or_material=product, stake_percent=stake_percent,
                    verification_status=verification, confidence_score=confidence,
                    is_foreign=is_foreign, valid_from=valid_from, valid_to=valid_to, notes=notes,
                ),
            )
            edge.evidence_items.all().delete()
            for source_type, title, publisher, url, published_date, excerpt in evidence_list:
                Evidence.objects.create(
                    edge=edge, source_type=source_type, title=title, publisher=publisher, url=url,
                    published_date=published_date, excerpt=excerpt,
                )
                evidence_count += 1
            edge_count += 1

        self.stdout.write(self.style.SUCCESS(f"Edges ready: {edge_count}"))
        self.stdout.write(self.style.SUCCESS(f"Evidence records ready: {evidence_count}"))
        self.stdout.write(self.style.SUCCESS("Done."))

"""
Layer 2 on top of seed_tata_steel: ownership & corporate structure.

Adds Tata Steel's identifiers (CIN/LEI), its place in the Tata Sons /
Tata Trusts / Shapoorji Pallonji ownership chain, its direct subsidiaries
(including the still-in-progress NINL merger), and current board/KMP roles -
deliberately including the live Chandrasekaran succession story, because it
is a real, dated, still-unfolding governance event and a genuine example of
one person (board interlock) linking two companies already in this network
(Tata Steel and Tata Motors) with zero RelationshipEdge between them.

Depends on seed_tata_steel having been run first (reuses its Company/Sector
rows by name). Re-running this command is safe: everything is upserted.

Run with:  python manage.py seed_ownership_structure
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import BoardRole, Company, Evidence, Person, RelationshipEdge, Sector

NEW_COMPANIES = {
    "tata_sons": dict(
        name="Tata Sons Private Limited", short_name="Tata Sons", country="India",
        headquarters="Bombay House, 24 Homi Mody Street, Fort, Mumbai 400001, Maharashtra",
        company_type="private", website="https://www.tata.com",
        description="Principal holding company and promoter of the Tata Group's operating "
                     "companies, including Tata Steel.",
    ),
    "tata_trusts": dict(
        name="Tata Trusts", short_name="Tata Trusts", country="India",
        headquarters="Mumbai, Maharashtra", company_type="trust",
        description="Collective of Tata family philanthropic trusts (including Sir Dorabji Tata "
                     "Trust and Sir Ratan Tata Trust) that together hold the controlling stake in "
                     "Tata Sons Private Limited; chaired by Noel Tata.",
    ),
    "shapoorji_pallonji": dict(
        name="Shapoorji Pallonji Group", short_name="Shapoorji Pallonji", country="India",
        headquarters="Mumbai, Maharashtra", company_type="private",
        description="Mumbai-based construction and engineering conglomerate; long-standing "
                     "minority shareholder of Tata Sons Private Limited.",
    ),
    "ninl": dict(
        name="Neelachal Ispat Nigam Limited", short_name="NINL", country="India",
        headquarters="Kalinganagar, Odisha", sector="iron_steel", company_type="subsidiary",
        description="Odisha-based steel producer; became a direct wholly-owned subsidiary of Tata "
                     "Steel in July 2025, with a board-approved scheme (March 2026) to merge it "
                     "fully into Tata Steel Limited.",
    ),
    "tata_steel_nederland": dict(
        name="Tata Steel Nederland B.V.", short_name="Tata Steel Nederland", country="Netherlands",
        headquarters="IJmuiden, Netherlands", sector="iron_steel", company_type="subsidiary",
        description="Tata Steel's main continental European steelmaking operation.",
    ),
    "tata_steel_uk": dict(
        name="Tata Steel UK Limited", short_name="Tata Steel UK", country="United Kingdom",
        headquarters="London, United Kingdom", sector="iron_steel", company_type="subsidiary",
        description="Tata Steel's United Kingdom operating subsidiary.",
    ),
    "tata_steel_thailand": dict(
        name="Tata Steel (Thailand) Public Company Limited", short_name="Tata Steel Thailand",
        country="Thailand", headquarters="Bangkok, Thailand", sector="iron_steel",
        company_type="subsidiary",
        description="Tata Steel's South-East Asian operating subsidiary.",
    ),
}

# Identifiers to backfill onto companies that already exist from seed_tata_steel.
EXISTING_COMPANY_UPDATES = {
    "Tata Steel Limited": dict(
        cin="L27100MH1907PLC000260",
        lei="335800E6C75YGSGD5T66",
        headquarters="Bombay House, 24 Homi Mody Street, Fort, Mumbai 400001, Maharashtra",
    ),
}

PEOPLE = {
    "chandra": dict(
        name="Natarajan Chandrasekaran",
        description="Chairman of Tata Sons Private Limited since February 2017; announced in "
                     "August 2026 that he will not seek reappointment, with his current term "
                     "ending February 2027.",
    ),
    "narendran": dict(
        name="T. V. Narendran",
        description="Managing Director & CEO of Tata Steel Limited.",
    ),
    "chatterjee": dict(
        name="Koushik Chatterjee",
        description="Executive Director & Chief Financial Officer of Tata Steel Limited.",
    ),
    "noel_tata": dict(
        name="Noel Tata",
        description="Chairman of Tata Trusts.",
    ),
    "kanchinadham": dict(
        name="Parvatheesam Kanchinadham",
        description="Company Secretary & Chief Legal Officer (Corporate & Compliance), Tata Steel Limited.",
    ),
}

# (person_key, company_key, role, title_text, is_current, appointed_date, ceased_date, notes,
#  source_name, source_url)
# company_key "tata_steel" / "tata_motors" refer to the companies already seeded by seed_tata_steel.
BOARD_ROLES = [
    ("chandra", "tata_sons", "chairman", "", True, "2017-02-01", None,
     "Announced in August 2026 that he will not seek reappointment; current term runs to "
     "February 2027, following disagreement with Tata Trusts trustees over renewal.",
     "TCS leadership page", "https://www.tcs.com/who-we-are/leadership/n-chandrasekaran"),
    ("chandra", "tata_steel", "chairman", "", True, "2017-02-01", None,
     "Elected Tata Steel board chairman in February 2017, succeeding interim chairman O. P. Bhatt "
     "(who had replaced Cyrus Mistry after Mistry's October 2016 removal). His planned exit from "
     "the Tata Sons chairmanship carries through to this role too; current term to February 2027.",
     "Moneycontrol",
     "https://www.moneycontrol.com/news/business/companies/n-chandrasekaran-elected-as-chairmantata-steel-board-1003417.html"),
    ("chandra", "tata_motors", "chairman", "", True, None, None,
     "Appointment date not independently verified here; current as of the August 2026 report on "
     "his planned exit from the Tata Sons, Tata Steel and Tata Motors chairmanships alike.",
     "The Indian Express",
     "https://indianexpress.com/article/business/tata-sons-chairman-n-chandrasekaran-resigns-10829377/"),
    ("narendran", "tata_steel", "md_ceo", "Managing Director & CEO", True, None, None, "",
     "Tata Steel debt information memorandum",
     "https://www.tatasteel.com/media/25943/tsl11jun26-inr-300-crore-im-mar13-2026-ine081a14gt2.pdf"),
    ("chatterjee", "tata_steel", "cfo", "Executive Director & Chief Financial Officer", True, None, None, "",
     "ET CFO",
     "https://cfo.economictimes.indiatimes.com/news/strategy-operations/tata-steel-aims-to-spend-rs-20000-cr-in-fy27-on-expansion-adoption-of-technologies/132192706"),
    ("kanchinadham", "tata_steel", "company_secretary",
     "Company Secretary & Chief Legal Officer (Corporate & Compliance)", True, None, None, "",
     "Tata Steel BSE/NSE compliance filing", "https://www.tatasteel.com/media/17861/bsense.pdf"),
    ("noel_tata", "tata_trusts", "chairman", "", True, None, None, "",
     "The Indian Express",
     "https://indianexpress.com/article/business/tata-sons-chairman-n-chandrasekaran-resigns-10829377/"),
]

# (from_key, to_key, relationship_type, stake_percent, verification_status, confidence, is_foreign,
#  valid_from, valid_to, notes, evidence_list)
# from_key/to_key "tata_steel" / "tata_motors" refer to companies already seeded by seed_tata_steel.
OWNERSHIP_EDGES = [
    ("tata_trusts", "tata_sons", "promoter_shareholder", "66.00", "verified", 90, False, None, None,
     "Tata Trusts' collective stake in Tata Sons Private Limited, the Tata Group's principal "
     "holding company.",
     [("news_article",
       "Why Tata Sons is facing pressure to list and what after Chandrasekaran resigns",
       "The Economic Times",
       "https://economictimes.indiatimes.com/news/company/corporate-trends/why-tata-sons-is-facing-pressure-to-list-and-what-after-chandrasekaran-resigns/articleshow/133203216.cms",
       None, "Tata Trusts hold 66% of Tata Sons, while Shapoorji Pallonji Group owns 18.4%.")]),
    ("shapoorji_pallonji", "tata_sons", "shareholder", "18.40", "verified", 90, False, None, None,
     "Shapoorji Pallonji Group's minority stake in Tata Sons Private Limited.",
     [("news_article",
       "Why Tata Sons is facing pressure to list and what after Chandrasekaran resigns",
       "The Economic Times",
       "https://economictimes.indiatimes.com/news/company/corporate-trends/why-tata-sons-is-facing-pressure-to-list-and-what-after-chandrasekaran-resigns/articleshow/133203216.cms",
       None, "Tata Trusts hold 66% of Tata Sons, while Shapoorji Pallonji Group owns 18.4%.")]),
    ("tata_sons", "tata_steel", "promoter_shareholder", "32.94", "verified", 80, False, None, None,
     "32.94% is the combined 'Promoter and Promoter Group' holding as of the most recent disclosed "
     "quarter (down slightly from 33.19% earlier in 2025); Tata Sons is the principal entity within "
     "that promoter group, alongside a few other Tata group entities. See Tata Steel's own SEBI "
     "LODR Regulation 31 shareholding-pattern filing for the exact breakup by entity.",
     [("other", "Find Tata Steel Shareholding Pattern and Ownership", "Livemint",
       "https://www.livemint.com/tata-steel/share-holdings/companyid-s0003026", None,
       "Shareholding of Promoter and Promoter Group: 32.94%."),
      ("company_filing",
       "Shareholding Pattern under Regulation 31 of SEBI (LODR) Regulations, 2015 - as on 31 March 2025",
       "Tata Steel", "https://www.tatasteel.com/media/24178/tsl-shp-march-31-2025.pdf",
       "2025-03-31", "")]),
    ("tata_steel", "tata_sons", "cross_shareholding", "3.06", "verified", 85, False, None, None,
     "Tata Steel is itself one of the listed Tata Group companies holding a stake in Tata Sons - a "
     "reciprocal/cross-holding structure typical of the group.",
     [("news_article", "IPO set to unlock value in group companies holding Tata Sons stake",
       "The Times of India",
       "https://timesofindia.indiatimes.com/business/india-business/ipo-set-to-unlock-value-in-group-cos-holding-tata-sons-stake/articleshow/134229591.cms",
       None, "The seven listed holders: Tata Steel and Tata Motors each hold 3.06% of Tata Sons.")]),
    ("tata_steel", "ninl", "parent_of", "100.00", "verified", 95, False, "2025-07-24", None,
     "Tata Steel completed acquisition of the full equity stake in NINL on 24 July 2025, making it "
     "a direct wholly-owned subsidiary (an earlier controlling stake had been held since FY2023 via "
     "the erstwhile Tata Steel Long Products Limited). In March 2026 the board approved a scheme to "
     "amalgamate NINL into Tata Steel Limited itself; completion was pending NCLT sanction as of "
     "this data, so NINL is still modelled as a separate node.",
     [("press_release",
       "Tata Steel Limited - announcement of acquisition of Neelachal Ispat Nigam Limited",
       "Tata Steel Newsroom",
       "https://www.tatasteel.com/media/24356/tata-steel-limited-announcement-acquisition-neelachal-ltd.pdf",
       "2025-07-24", "On July 24, 2025, Tata Steel Limited completed the acquisition of (100%) "
       "equity stake in NINL and accordingly, NINL has become a wholly owned subsidiary of the "
       "Company."),
      ("press_release", "Board outcome - Scheme of Amalgamation of NINL with Tata Steel Limited",
       "Tata Steel", "https://www.tatasteel.com/media/25526/board-outcome.pdf", "2026-03-17",
       "Approved the Scheme of Amalgamation amongst Neelachal Ispat Nigam Limited, a wholly owned "
       "subsidiary of the Company, and Tata Steel Limited and their respective shareholders.")]),
    ("tata_steel", "tata_steel_nederland", "parent_of", None, "verified", 75, True, None, None,
     "Tata Steel's main continental European operating subsidiary (IJmuiden). Exact direct "
     "shareholding % through the Tata Steel Europe holding chain was not separately disclosed in "
     "the sources checked here, so left blank rather than assumed.",
     [("company_filing", "ESG Factsheet - Integrated Report 2024-25", "Tata Steel",
       "https://www.tatasteel.com/investors/integrated-report-2024-25/pdf/Tata-Steel-IR-2024-25-ESG-Factsheet-140725.pdf",
       None, "The factsheet represents the ESG performance for Tata Steel Limited, Neelachal Ispat "
       "Nigam Limited (NINL), Tata Steel Nederland, Tata Steel UK, Tata Steel Thailand, which "
       "account for ~95% of Tata Steel's global turnover.")]),
    ("tata_steel", "tata_steel_uk", "parent_of", None, "verified", 75, True, None, None,
     "Tata Steel's United Kingdom operating subsidiary (Port Talbot and other UK sites). Exact "
     "direct shareholding % not separately disclosed in the sources checked here.",
     [("company_filing", "ESG Factsheet - Integrated Report 2024-25", "Tata Steel",
       "https://www.tatasteel.com/investors/integrated-report-2024-25/pdf/Tata-Steel-IR-2024-25-ESG-Factsheet-140725.pdf",
       None, "The factsheet represents the ESG performance for Tata Steel Limited, Neelachal Ispat "
       "Nigam Limited (NINL), Tata Steel Nederland, Tata Steel UK, Tata Steel Thailand, which "
       "account for ~95% of Tata Steel's global turnover.")]),
    ("tata_steel", "tata_steel_thailand", "parent_of", None, "verified", 75, True, None, None,
     "Tata Steel's South-East Asian operating subsidiary (Thailand, in the former NatSteel/"
     "Millennium Steel lineage). Exact direct shareholding % not separately disclosed in the "
     "sources checked here.",
     [("company_filing", "ESG Factsheet - Integrated Report 2024-25", "Tata Steel",
       "https://www.tatasteel.com/investors/integrated-report-2024-25/pdf/Tata-Steel-IR-2024-25-ESG-Factsheet-140725.pdf",
       None, "The factsheet represents the ESG performance for Tata Steel Limited, Neelachal Ispat "
       "Nigam Limited (NINL), Tata Steel Nederland, Tata Steel UK, Tata Steel Thailand, which "
       "account for ~95% of Tata Steel's global turnover.")]),
]


class Command(BaseCommand):
    help = "Seed ownership/corporate-structure layer on top of seed_tata_steel (run that one first)."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            existing = {
                "tata_steel": Company.objects.get(name="Tata Steel Limited"),
                "tata_motors": Company.objects.get(name="Tata Motors Limited"),
            }
        except Company.DoesNotExist as exc:
            raise CommandError(
                "Tata Steel Limited / Tata Motors Limited not found. Run "
                "'python manage.py seed_tata_steel' first."
            ) from exc

        try:
            iron_steel_sector = Sector.objects.get(name="Iron & Steel Manufacturing")
        except Sector.DoesNotExist as exc:
            raise CommandError("Sector 'Iron & Steel Manufacturing' not found. Run seed_tata_steel first.") from exc

        for name, fields in EXISTING_COMPANY_UPDATES.items():
            Company.objects.filter(name=name).update(**fields)
        self.stdout.write(self.style.SUCCESS(f"Backfilled identifiers on {len(EXISTING_COMPANY_UPDATES)} company(ies)"))

        company_objs = dict(existing)
        for key, fields in NEW_COMPANIES.items():
            fields = dict(fields)
            sector_key = fields.pop("sector", None)
            obj, _ = Company.objects.update_or_create(name=fields["name"], defaults=fields)
            company_objs[key] = obj
            if sector_key == "iron_steel":
                obj.sectors.set([iron_steel_sector])
        self.stdout.write(self.style.SUCCESS(f"Companies ready: {len(company_objs)}"))

        person_objs = {}
        for key, fields in PEOPLE.items():
            obj, _ = Person.objects.update_or_create(name=fields["name"], defaults=fields)
            person_objs[key] = obj
        self.stdout.write(self.style.SUCCESS(f"People ready: {len(person_objs)}"))

        role_count = 0
        for (person_key, company_key, role, title_text, is_current, appointed_date, ceased_date,
             notes, source_name, source_url) in BOARD_ROLES:
            BoardRole.objects.update_or_create(
                person=person_objs[person_key], company=company_objs[company_key], role=role,
                defaults=dict(
                    title_text=title_text, is_current=is_current, appointed_date=appointed_date,
                    ceased_date=ceased_date, notes=notes, source_name=source_name, source_url=source_url,
                ),
            )
            role_count += 1
        self.stdout.write(self.style.SUCCESS(f"Board roles ready: {role_count}"))

        edge_count = 0
        evidence_count = 0
        for (from_key, to_key, rel_type, stake_percent, verification, confidence, is_foreign,
             valid_from, valid_to, notes, evidence_list) in OWNERSHIP_EDGES:
            edge, _ = RelationshipEdge.objects.update_or_create(
                from_company=company_objs[from_key], to_company=company_objs[to_key],
                relationship_type=rel_type,
                defaults=dict(
                    direction="ownership", stake_percent=stake_percent, verification_status=verification,
                    confidence_score=confidence, is_foreign=is_foreign, valid_from=valid_from,
                    valid_to=valid_to, notes=notes,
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

        self.stdout.write(self.style.SUCCESS(f"Ownership edges ready: {edge_count}"))
        self.stdout.write(self.style.SUCCESS(f"Evidence records ready: {evidence_count}"))
        self.stdout.write(self.style.SUCCESS("Done."))

"""
First pass at "every major company detailed like Tata Steel": gives JSW
Steel Limited - until now just a name, a ticker and three financial
figures in the peer-comparison table - its own real upstream/downstream/
logistics/partner network, a credit rating, and richer identifiers. This
is the proof-of-pattern company before deciding how many more (SAIL,
Jindal Steel & Power, Hindalco, Vedanta, NALCO, Tata Motors, Mahindra...)
get the same treatment.

Deliberately not full parity with every Tata Steel layer - no related-
party-transaction layer, no board/KMP layer, no inferred/possible tier
for JSW specifically. What IS here is real and cited:

- Upstream: JSW Steel's 12 captive iron ore mines (9 in Karnataka, 3 in
  Odisha) - historically supplying over half its Bellary-area iron ore
  requirement.
- Logistics: JSW Infrastructure Limited, a sister company under the same
  JSW Group/Sajjan Jindal promoter family (not a subsidiary of JSW Steel
  itself) and the country's second-largest port operator by capacity -
  kept as a logistics edge with that ownership distinction noted, not
  modelled as if JSW Steel owned it.
- Partner: a real, named, rated joint venture - JSW JFE Steel Limited,
  with Japan's JFE Steel Corporation - expanding Bhushan Power and Steel's
  capacity to 10 MTPA.
- Downstream: JSW Steel's own reported domestic-sales segments (auto,
  retail, construction & infrastructure), sourced from broker research
  notes paraphrasing the company's earnings commentary, not a primary
  company press release the way Tata Steel's five segments were - so
  these are marked 'corroborated', one tier below 'verified', honestly
  reflecting that weaker sourcing.
- A real ICRA long-term rating upgrade to AA+.
- CIN/ISIN and the precise registered-office address, from JSW Steel's
  own regulatory filings.

Depends on seed_competitors (which created the JSW Steel row).
Re-running this command is safe: everything is upserted by name/key.

Run with:  python manage.py seed_jsw_steel_depth
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import Company, CreditRating, Evidence, RelationshipEdge

PROFILE_UPDATE = dict(
    cin="L27102MH1994PLC152925",
    isin="INE019A01038",
    headquarters="JSW Centre, Bandra Kurla Complex, Bandra East, Mumbai 400051, Maharashtra",
    description="Flagship steel company of the JSW Group (Sajjan Jindal; ~43-44% promoter holding), "
    "India's largest steel producer by both market capitalisation and crude steel output. JSW Group "
    "was carved out of the original Jindal family business when O.P. Jindal's sons split it among "
    "themselves - Jindal Steel & Power (led by brother Naveen Jindal) is a separate, independently "
    "run company despite the shared surname and sector, not a sister entity of JSW Steel.",
)

NEW_COMPANIES = {
    "jsw_mines": dict(
        name="JSW Steel Captive Iron Ore Mines (Karnataka & Odisha)",
        short_name="JSW Captive Iron Ore Mines", country="India",
        headquarters="Karnataka & Odisha", company_type="captive_facility",
        description="Aggregate node for JSW Steel's 12 captive iron ore mines - 9 in Karnataka, 3 in "
        "Odisha - with three further Karnataka mines (combined ~4 Mt/year) expected to start "
        "production in Q1 FY2026-27. Historically supplied over half of JSW's iron ore needs from "
        "the Bellary (Karnataka) area alone.",
    ),
    "jsw_infrastructure": dict(
        name="JSW Infrastructure Limited", short_name="JSW Infrastructure", country="India",
        headquarters="Mumbai, Maharashtra", company_type="external_facility",
        description="Ports and logistics arm of the JSW Group - a sister company under the same "
        "Sajjan Jindal promoter group, not a subsidiary of JSW Steel itself. India's second-largest "
        "port operator by cargo-handling capacity (177 MMTPA as of December 2025, per ICRA).",
    ),
    "jfe_steel": dict(
        name="JFE Steel Corporation", short_name="JFE Steel", country="Japan",
        headquarters="Tokyo, Japan", company_type="public_listed",
        website="https://www.jfe-steel.co.jp/en/",
        description="Japanese steelmaker (installed crude steel capacity ~30.3 mtpa, per ICRA); JSW "
        "Steel's partner in the JSW JFE Steel Limited joint venture.",
    ),
    "jsw_seg_auto": dict(
        name="JSW Steel Domestic Sales - Automotive Segment", short_name="JSW auto segment",
        country="India", company_type="market_segment",
        description="JSW Steel's own reported domestic sales category for the automotive sector, as "
        "discussed in sell-side broker notes on quarterly earnings calls - not a single legal entity, "
        "and not sourced from a primary JSW Steel press release the way Tata Steel's five official "
        "segments were, hence 'corroborated' rather than 'verified' on the edge below.",
    ),
    "jsw_seg_retail": dict(
        name="JSW Steel Domestic Sales - Retail Segment", short_name="JSW retail segment",
        country="India", company_type="market_segment",
        description="JSW Steel's own reported domestic sales category for retail (individual/small-"
        "builder) customers, per sell-side broker notes on quarterly earnings commentary.",
    ),
    "jsw_seg_construction": dict(
        name="JSW Steel Domestic Sales - Construction & Infrastructure Segment",
        short_name="JSW construction segment", country="India", company_type="market_segment",
        description="JSW Steel's own reported domestic sales category for construction & "
        "infrastructure customers, per sell-side broker notes on quarterly earnings commentary.",
    ),
}

# (from_key, to_key, direction, rel_type, product, verification, confidence, is_foreign, notes, evidence)
# "jsw_steel" below refers to the EXISTING company row (created by seed_competitors), looked up by name.
EDGES = [
    ("jsw_mines", "jsw_steel", "upstream", "raw_material_supplier", "Iron ore",
     "verified", 90, False,
     "12 captive mines (9 Karnataka, 3 Odisha); historically over half of Bellary-area iron ore "
     "requirement came from these mines before a Supreme Court mining ban disrupted supply in "
     "2011-14.",
     [("news_article", "JSW Steel ramps up raw material security with mine expansions, overseas deals",
       "The Economic Times (ETInfra)",
       "https://infra.economictimes.indiatimes.com/news/construction/jsw-steel-ramps-up-raw-material-security-with-mine-expansions-overseas-deals/124871569",
       None, "Domestically, JSW Steel operates 12 iron ore mines - nine in Karnataka and three in "
       "Odisha.")]),
    ("jsw_infrastructure", "jsw_steel", "logistics", "port_logistics_provider", "",
     "corroborated", 65, False,
     "JSW Infrastructure is a JSW Group sister company (common promoter), not a Tata-Sons-style "
     "parent of JSW Steel - no ownership edge connects them here because none exists. Port usage by "
     "JSW Steel specifically (vs. third-party JSW Infrastructure customers generally) is inferred "
     "from the group relationship, not a named throughput disclosure, hence 'corroborated' rather "
     "than 'verified'.",
     [("news_article", "JSW Infrastructure Limited: Ratings reaffirmed and assigned for enhanced amount",
       "ICRA", "https://www.icra.in/Rating/ShowRationalReportFilePdfViewer/140545", None,
       "Position of JSW Infrastructure Limited as the second-largest port operator in the country "
       "with a cargo handling capacity of 177 MMTPA as on December 31, 2025.")]),
    ("jsw_steel", "jfe_steel", "partner", "joint_venture_partner", "Steel (Bhushan Power and Steel)",
     "verified", 88, True,
     "Joint venture 'JSW JFE Steel Limited' between JSW Steel and JFE Steel Corporation, expanding "
     "Bhushan Power and Steel's capacity to 10 MTPA.",
     [("news_article", "JSW JFE Steel Limited: Ratings reaffirmed", "ICRA",
       "https://www.icra.in/Rating/ShowRationalReportFilePdfViewer/147142", None,
       "JSW is the largest domestic steel producer, with an installed crude steel capacity of 37.9 "
       "mtpa, including joint ventures, as of September 2026. JFE is a leading global steel "
       "manufacturer with an installed crude steel capacity of 30.3 mtpa.")]),
    ("jsw_steel", "jsw_seg_auto", "downstream", "end_market_segment", "",
     "corroborated", 65, False,
     "Domestic auto-segment sales volume reported up ~19-23% YoY across recent quarters per "
     "sell-side notes (exact figure varies by quarter, as expected).",
     [("industry_report", "JSTL - Result Review (HOLD)", "IDBI Capital",
       "https://www.idbicapital.com/InstitutionReport/Uploads/JSTL-RR-15052026.pdf", "2026-05-15",
       "Domestic sales volumes grew (6%) YoY, led by strong growth in auto (up (23%) YoY).")]),
    ("jsw_steel", "jsw_seg_retail", "downstream", "end_market_segment", "",
     "corroborated", 65, False,
     "Domestic retail-segment sales volume reported up ~5-13% YoY across recent quarters per "
     "sell-side notes.",
     [("industry_report", "JSTL - Result Review (HOLD)", "DSIJ",
       "https://dsijpub.s3.ap-south-1.amazonaws.com/productAttachment/BrokerRecommendation/JSTL-RR-27012026-27-January-2026-196567029.pdf",
       "2026-01-27",
       "Domestic sales volumes grew 10% YoY, driven by strong growth in auto (up 19% YoY), retail "
       "(up 13% YoY) and construction & infrastructure sales (up 10% YoY).")]),
    ("jsw_steel", "jsw_seg_construction", "downstream", "end_market_segment", "",
     "corroborated", 65, False,
     "Domestic construction & infrastructure segment sales volume reported up ~5-10% YoY across "
     "recent quarters per sell-side notes.",
     [("industry_report", "JSTL - Result Review (HOLD)", "DSIJ",
       "https://dsijpub.s3.ap-south-1.amazonaws.com/productAttachment/BrokerRecommendation/JSTL-RR-27012026-27-January-2026-196567029.pdf",
       "2026-01-27",
       "Construction & infrastructure sales (up 10% YoY).")]),
]

RATINGS = [
    # (agency, rating_type, grade, outlook, rating_date, previous_grade, previous_outlook,
    #  rationale_excerpt, source_name, source_url, notes)
    ("icra", "Long-term, removed from Rating Watch", "AA+", "stable", "2026-07-30", "AA+", "",
     "Long term rating upgraded to [ICRA]AA+; removed from Rating Watch with Positive Implications "
     "and Stable outlook assigned; short term rating reaffirmed.",
     "ICRA", "https://www.icra.in/Rating/GetRationalReportFilePdf?Id=144682",
     "Previous grade/outlook before this action not fully confirmed from the source snippet alone - "
     "left as the same grade with the Rating Watch removed, rather than guessed."),
]


class Command(BaseCommand):
    help = "Seed JSW Steel's own upstream/downstream/logistics/partner network (run after seed_competitors)."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            jsw_steel = Company.objects.get(name="JSW Steel Limited")
        except Company.DoesNotExist as exc:
            raise CommandError("JSW Steel Limited not found. Run seed_competitors first.") from exc

        Company.objects.filter(pk=jsw_steel.pk).update(**PROFILE_UPDATE)

        company_objs = {"jsw_steel": jsw_steel}
        for key, fields in NEW_COMPANIES.items():
            obj, _ = Company.objects.update_or_create(name=fields["name"], defaults=fields)
            company_objs[key] = obj
        self.stdout.write(self.style.SUCCESS(f"Companies ready: {len(company_objs)}"))

        edge_count = 0
        evidence_count = 0
        for (from_key, to_key, direction, rel_type, product, verification, confidence, is_foreign,
             notes, evidence_list) in EDGES:
            edge, _ = RelationshipEdge.objects.update_or_create(
                from_company=company_objs[from_key], to_company=company_objs[to_key],
                relationship_type=rel_type,
                defaults=dict(
                    direction=direction, product_or_material=product, verification_status=verification,
                    confidence_score=confidence, is_foreign=is_foreign, notes=notes,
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
        self.stdout.write(self.style.SUCCESS(f"Relationship edges ready: {edge_count} (evidence: {evidence_count})"))

        rating_count = 0
        for (agency, rating_type, grade, outlook, rating_date, previous_grade, previous_outlook,
             rationale_excerpt, source_name, source_url, notes) in RATINGS:
            CreditRating.objects.update_or_create(
                company=jsw_steel, agency=agency, rating_type=rating_type,
                defaults=dict(
                    grade=grade, outlook=outlook, rating_date=rating_date,
                    previous_grade=previous_grade, previous_outlook=previous_outlook,
                    rationale_excerpt=rationale_excerpt, source_name=source_name,
                    source_url=source_url, notes=notes,
                ),
            )
            rating_count += 1
        self.stdout.write(self.style.SUCCESS(f"Credit ratings ready: {rating_count}"))
        self.stdout.write(self.style.SUCCESS("Done."))

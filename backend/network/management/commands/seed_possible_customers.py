"""
Layer 7: the inferred/possible tier - "potential and possible unrevealed
suppliers [or customers]" from the original brief. Every edge before this
layer was `verified`. This is the one that needed a methodology, not just
more public filings.

METHOD (rule-based, not ML - auditable by reading this file):
  A candidate customer is proposed when ALL of these hold:
    1. It is a real, named, large, publicly-identifiable company.
    2. It operates in a product category Tata Steel's own "Key Market
       Segments" page (already cited elsewhere in this project) names as a
       served segment (e.g. 'Automotive', 'General Engineering', 'Industrial
       - LPG', 'Agriculture').
    3. No direct source found in this project's research names Tata Steel
       as its supplier - if one had, it would already be `verified`
       elsewhere, not here.
  `verification_status` is then set by signal strength, not by how
  interesting the candidate is:
    - `inferred`: the sector fit is reinforced by a second, independent
      signal (here: Tata Group common ownership with Voltas, the same kind
      of affiliation already verified elsewhere in this project via RPTs
      and board interlocks).
    - `possible`: sector fit only, no second signal - or a second signal
      that actually *cuts against* the claim. Maruti Suzuki is `possible`
      specifically because research for this layer surfaced a real
      counter-signal (premium automotive steel for Indian OEMs is reported
      to often be imported from Japan/Korea rather than sourced
      domestically) - that is kept in the notes rather than dropped, because
      hiding it would make the claim look stronger than it is.

  Confidence scores here are deliberately low (18-35) - nowhere near the
  70-100 range used for verified/corroborated edges elsewhere - because
  "fits the sector" is a much weaker claim than "a primary source names
  this counterparty".

  Evidence attached to these edges supports the SIGNALS (candidate's scale/
  affiliation; Tata Steel's own segment disclosure), not the relationship
  itself - there is no such evidence, which is the entire point.

NOT done here, on purpose: quantifying these edges. A plausibility
hypothesis doesn't get a quantity_value; that would misrepresent how much
is actually known.

Depends on seed_tata_steel (for the end-market-segment nodes' sector logic)
and on the "Automobile Manufacturing" sector already created by
seed_ownership_structure. Re-running is safe: upserted by name/edge key.

Run with:  python manage.py seed_possible_customers
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import Company, Evidence, RelationshipEdge, Sector

NEW_SECTORS = {
    "appliances": dict(name="Manufacture of Domestic Appliances", classification_system="ISIC Rev.4",
                       code="2750"),
    "metal_containers": dict(name="Manufacture of Tanks, Reservoirs & Metal Containers",
                              classification_system="ISIC Rev.4", code="2520"),
    "agri_machinery": dict(name="Manufacture of Agricultural & Forestry Machinery",
                            classification_system="ISIC Rev.4", code="2821"),
}

NEW_COMPANIES = {
    "voltas": dict(
        name="Voltas Limited", short_name="Voltas", country="India",
        headquarters="Voltas House 'A', Dr. Babasaheb Ambedkar Road, Chinchpokli, Mumbai 400033, "
                      "Maharashtra", sector="appliances", company_type="public_listed",
        ticker_bse="500575", ticker_nse="VOLTAS", website="https://www.voltas.in",
        description="India's No. 1 room air-conditioner brand by the company's own account (crossed "
                     "1 million AC sales in FY2026-27); part of the Tata Group since 1954.",
    ),
    "confidence_petroleum": dict(
        name="Confidence Petroleum India Limited", short_name="Confidence Petroleum", country="India",
        headquarters="Confidence Tower, 34A Central Bazar Road, Ramdaspeth, Nagpur 440010, Maharashtra",
        sector="metal_containers", company_type="public_listed", cin="L40200MH1994PLC079766",
        website="https://www.confidencegroup.co",
        description="Describes itself as one of India's largest private-sector LPG cylinder "
                     "manufacturers, with plants across several states.",
    ),
    "escorts_kubota": dict(
        name="Escorts Kubota Limited", short_name="Escorts Kubota", country="India",
        headquarters="Faridabad, Haryana", sector="agri_machinery", company_type="public_listed",
        website="https://www.escortskubota.com",
        description="Formerly Escorts Limited; major Indian tractor, construction-equipment and "
                     "railway-equipment maker, Kubota-controlled subsidiary since 2022.",
    ),
    "maruti_suzuki": dict(
        name="Maruti Suzuki India Limited", short_name="Maruti Suzuki", country="India",
        headquarters="New Delhi", sector="auto_mfg", company_type="public_listed",
        ticker_bse="532500", ticker_nse="MARUTI", website="https://www.marutisuzuki.com",
        description="India's largest passenger-car maker (~42% market share as of Sept 2022); "
                     "majority owned by Suzuki Motor Corporation, Japan.",
    ),
    "suzuki_motor_corp": dict(
        name="Suzuki Motor Corporation", short_name="Suzuki Motor Corp", country="Japan",
        company_type="public_listed", website="https://www.globalsuzuki.com",
        description="Japanese automaker; majority parent of Maruti Suzuki India.",
    ),
}

# A real, verified fact added alongside the speculative ones below, to show the two are not the
# same kind of claim even though they're seeded in the same pass.
SUZUKI_MARUTI_OWNERSHIP = dict(
    from_key="suzuki_motor_corp", to_key="maruti_suzuki", relationship_type="promoter_shareholder",
    stake_percent="56.28", verification_status="verified", confidence_score=90, is_foreign=True,
    notes="Suzuki Motor Corporation's equity stake in Maruti Suzuki India, trending upward from "
          "~56.2% to a planned ~58.28% via the 2023 Suzuki Motor Gujarat buy-in.",
    evidence=[
        ("other", "Maruti Suzuki India Ltd share price - shareholding", "screener.in",
         "https://www.screener.in/company/MARUTI/", None, "SMC currently holds 56.28% of its equity stake."),
    ],
)

# The actual inferred/possible tier. (from_key, to_key, confidence, verification_status, notes, evidence)
CANDIDATES = [
    dict(
        from_key="tata_steel", to_key="voltas", confidence=35, verification_status="inferred",
        notes="Voltas is part of the Tata Group (joint venture of Volkart Brothers and Tata Sons "
              "since 1954) and is India's leading room-AC brand - a direct fit with Tata Steel's "
              "own 'General Engineering - Panel & appliances' segment. The Tata Group affiliation "
              "is a real second signal beyond sector fit alone (the same kind of affiliation this "
              "project has verified elsewhere via RPTs and board interlocks), which is why this is "
              "'inferred' rather than 'possible'. Against that: Voltas was NOT found among Tata "
              "Steel's disclosed related-party-transaction counterparties in this project's "
              "research (Tata International Singapore was; Voltas was not) - which, if anything, "
              "argues against a *material* relationship, though it would not rule out an immaterial "
              "one below RPT disclosure thresholds. No direct source names Tata Steel as a Voltas "
              "steel supplier.",
        evidence=[
            ("other", "ABOUT VOLTAS", "Voltas Limited",
             "https://www.voltas.in/file-uploads/investor-toolkit/ABOUT_VOLTAS-23-05-2022.pdf", None,
             "Incorporated in 1954, Voltas Limited is a part of the Indian multinational "
             "conglomerate, the TATA Group."),
            ("other", "Key Market & Industry segments", "Tata Steel",
             "https://www.tatasteel.com/corporate/our-value-chain/key-market-segments/", None,
             "General Engineering | Panel & appliances (B2ECA) | Steelium Panel, Galvano Panel, "
             "Appliance."),
        ],
    ),
    dict(
        from_key="tata_steel", to_key="maruti_suzuki", confidence=22, verification_status="possible",
        notes="Maruti Suzuki is India's largest passenger-car maker, and Tata Steel explicitly "
              "serves 'Auto OEMs' as a key market segment with automotive-grade coils and sheets - "
              "a plain sector-fit case. But this project also found a real counter-signal while "
              "researching it: a steel-industry commentary piece states that much premium "
              "automotive steel used by Indian OEMs (for roof pillars, springs, fasteners, starter-"
              "motor laminations) is reportedly imported, often from mills in South Korea or Japan, "
              "rather than sourced from Indian integrated producers - and Maruti's Japanese parent "
              "(Suzuki) gives it a plausible route to exactly that kind of import relationship "
              "instead. That cuts against assuming a Tata Steel relationship, which is why this is "
              "classed 'possible' (weaker) rather than 'inferred', and why the counter-signal is "
              "kept here rather than dropped. No direct source names Tata Steel as a Maruti Suzuki "
              "supplier, and competing domestic integrated producers (JSW Steel, AM/NS India) also "
              "market the same auto-grade coil categories, so sector fit alone cannot distinguish "
              "between them.",
        evidence=[
            ("other", "Maruti Suzuki", "Wikipedia", "https://en.wikipedia.org/wiki/Maruti_Suzuki", None,
             "Leading market share of 42% in the Indian passenger car market (Sept 2022)."),
            ("other", "Automotive Steel Products & Solutions", "Tata Steel",
             "https://www.tatasteel.com/products-solutions/india/segments/automotive/", None,
             "Tata Steel has taken the lead in development of specialized products for the "
             "automotive segments such as micro-alloyed high strength steels."),
            ("news_article", "India's Steel Paradox", "Gaonkikatha (Substack)",
             "https://gaonkikatha.substack.com/p/indias-steel-paradox", None,
             "The high-strength steel that stiffens the roof pillars, the springs inside the "
             "engine... much of that arrived by ship, most of it from a mill in South Korea or "
             "Japan."),
        ],
    ),
    dict(
        from_key="tata_steel", to_key="confidence_petroleum", confidence=28,
        verification_status="possible",
        notes="Confidence Petroleum describes itself as one of India's largest private-sector LPG "
              "cylinder manufacturers, matching Tata Steel's own disclosed 'Industrial - LPG (B2B)' "
              "segment (hot-rolled steel, higher width, LPG blanks) exactly by product category. "
              "Sector fit only - no second signal found, and no direct source names Tata Steel as "
              "a supplier. Other integrated producers (SAIL, JSW) and importers also supply this "
              "category, so this is a plausibility case, not a lead on a specific deal.",
        evidence=[
            ("other", "Confidence Petroleum India Ltd Summary", "IndiaInfoline",
             "https://www.indiainfoline.com/company/confidence-petroleum-india-ltd/summary", None,
             "Confidence Petroleum India Limited (CPIL) stands as one of the largest private "
             "sector entities in India's LPG cylinder manufacturing industry."),
            ("other", "Key Market & Industry segments", "Tata Steel",
             "https://www.tatasteel.com/corporate/our-value-chain/key-market-segments/", None,
             "Industrial | LPG (B2B) | Hot Rolled | Higher Width, LPG Blanks, Single Cast Supplies."),
        ],
    ),
    dict(
        from_key="tata_steel", to_key="escorts_kubota", confidence=28, verification_status="possible",
        notes="Escorts Kubota (formerly Escorts Limited) is a major Indian tractor and agricultural-"
              "machinery maker, matching Tata Steel's disclosed 'Agriculture - Agri equipment (B2B)' "
              "segment by product category. Sector fit only - no second signal found, and no direct "
              "source names Tata Steel as a supplier. Now Kubota (Japan)-controlled since 2022, "
              "which (as with Maruti Suzuki above) could plausibly route some steel/component "
              "sourcing through Kubota's own international supply chain instead of domestic mills - "
              "not confirmed either way, but noted as a reason not to treat this as a strong lead.",
        evidence=[
            ("other", "Escorts Kubota Limited", "Wikipedia",
             "https://en.wikipedia.org/wiki/Escorts_Kubota_Limited", None,
             "Major Indian tractor manufacturer; Kubota-controlled subsidiary since 2022."),
            ("other", "Key Market & Industry segments", "Tata Steel",
             "https://www.tatasteel.com/corporate/our-value-chain/key-market-segments/", None,
             "Agriculture | Agri equipment (B2B) | Bearings | Early Vendor Involvement."),
        ],
    ),
]


class Command(BaseCommand):
    help = "Seed the inferred/possible candidate-customer tier (run after seed_tata_steel)."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            tata_steel = Company.objects.get(name="Tata Steel Limited")
            auto_sector = Sector.objects.get(name="Automobile Manufacturing")
        except (Company.DoesNotExist, Sector.DoesNotExist) as exc:
            raise CommandError(
                "Tata Steel Limited / 'Automobile Manufacturing' sector not found. Run "
                "seed_tata_steel and seed_ownership_structure first."
            ) from exc

        sector_objs = {}
        for key, fields in NEW_SECTORS.items():
            obj, _ = Sector.objects.update_or_create(name=fields["name"], defaults=fields)
            sector_objs[key] = obj
        sector_objs["auto_mfg"] = auto_sector

        company_objs = {"tata_steel": tata_steel}
        for key, fields in NEW_COMPANIES.items():
            fields = dict(fields)
            sector_key = fields.pop("sector", None)
            obj, _ = Company.objects.update_or_create(name=fields["name"], defaults=fields)
            company_objs[key] = obj
            if sector_key:
                obj.sectors.set([sector_objs[sector_key]])
        self.stdout.write(self.style.SUCCESS(f"Sectors ready: {len(sector_objs)}; companies ready: {len(company_objs)}"))

        def write_edge(from_key, to_key, direction, relationship_type, defaults, evidence_list):
            edge, _ = RelationshipEdge.objects.update_or_create(
                from_company=company_objs[from_key], to_company=company_objs[to_key],
                relationship_type=relationship_type, defaults={**defaults, "direction": direction},
            )
            edge.evidence_items.all().delete()
            for source_type, title, publisher, url, published_date, excerpt in evidence_list:
                Evidence.objects.create(
                    edge=edge, source_type=source_type, title=title, publisher=publisher, url=url,
                    published_date=published_date, excerpt=excerpt,
                )
            return edge

        s = SUZUKI_MARUTI_OWNERSHIP
        write_edge(
            s["from_key"], s["to_key"], "ownership", s["relationship_type"],
            dict(stake_percent=s["stake_percent"], verification_status=s["verification_status"],
                 confidence_score=s["confidence_score"], is_foreign=s["is_foreign"], notes=s["notes"]),
            s["evidence"],
        )
        self.stdout.write(self.style.SUCCESS("Verified Suzuki->Maruti ownership edge ready"))

        count = 0
        for c in CANDIDATES:
            write_edge(
                c["from_key"], c["to_key"], "downstream", "possible_end_market_customer",
                dict(verification_status=c["verification_status"], confidence_score=c["confidence"],
                     notes=c["notes"]),
                c["evidence"],
            )
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Inferred/possible candidate edges ready: {count}"))
        self.stdout.write(self.style.SUCCESS("Done."))

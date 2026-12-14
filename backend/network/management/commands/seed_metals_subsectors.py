"""
Seeds India's Copper and Aluminium sub-sectors under a new "Metals" parent
sector, alongside the existing Iron & Steel Manufacturing sector - this is
the "sub-sectors of metals" view asked for, built on the Sector.parent /
Company.sectors M2M schema added in the v1.1 foundation pass.

This is deliberately "peer comparison" depth (real profile + one market-cap
figure, citation included), the same depth as seed_competitors.py - not
the full upstream/downstream research done for Tata Steel. That can follow
later, one company at a time, if wanted.

Real corporate-structure findings that shaped this file, not guesses:
- Hindalco Industries is tagged under BOTH Copper and Aluminium - it is,
  in its own words (hindalco.com), simultaneously "one of the world's
  largest aluminium rolling and recycling companies" and "a global leader
  in copper". This is exactly the "doesn't fit one sub-sector" case
  SectorMembership was built for.
- Vedanta Limited completed a real five-way demerger that finished
  listing on 15-24 June 2026. The ALUMINIUM business (plus Bharat
  Aluminium Co./BALCO) was spun out as the separately-listed Vedanta
  Aluminium Metal Ltd (NSE: VAML, BSE: 544780) - so THAT is the entity
  tagged under Aluminium, not Vedanta Limited. The COPPER business
  ("Sterlite Copper": Tuticorin + Silvassa) stayed with the residual
  Vedanta Limited alongside its Hindustan Zinc stake - so Vedanta Limited
  is tagged under Copper instead. They are now sibling companies, not
  parent/subsidiary, so no ownership edge connects them.
- The Tuticorin smelter itself has been shut since May 2018 after fatal
  anti-pollution protests; as of 2026 Vedanta is still in court trying
  (so far unsuccessfully) to get permission to reopen it for scrap-based
  "green copper" production - kept as a real, current, cited fact rather
  than assuming it reopened just because this file was written years later.
- Kutch Copper Limited (Adani's new Mundra copper refinery) is a wholly-
  owned, UNLISTED subsidiary of Adani Enterprises Ltd - modelled with a
  real ownership edge to its real parent, so Company.is_listed's "not an
  independently listed company" case has an actual example on the graph,
  not just a hypothetical one.

Run with:  python manage.py seed_metals_subsectors (after seed_tata_steel)
"""

from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from network.models import Company, Evidence, MetricObservation, RelationshipEdge, Sector

SECTORS = {
    "metals": dict(
        name="Metals", classification_system="ISIC Rev.4", code="24", parent_key=None,
        description="Parent grouping for metal-industry sub-sectors (Iron & Steel, Copper, Aluminium, "
                    "...) - a browsing node a company is never directly tagged with itself.",
    ),
    "copper": dict(
        name="Copper", classification_system="ISIC Rev.4", code="2420", parent_key="metals",
        description="Manufacture of basic precious and other non-ferrous metals: copper mining, smelting "
                    "and refining.",
    ),
    "aluminium": dict(
        name="Aluminium", classification_system="ISIC Rev.4", code="2420", parent_key="metals",
        description="Manufacture of basic precious and other non-ferrous metals: bauxite mining, alumina "
                    "refining and aluminium smelting.",
    ),
}

COMPANIES = {
    "hindustan_copper": dict(
        name="Hindustan Copper Limited", short_name="Hindustan Copper", country="India",
        headquarters="Kolkata, West Bengal", company_type="state_owned",
        cin="L27201WB1967GOI028825", ticker_nse="HINDCOPPER", ticker_bse="513599",
        website="https://www.hindustancopper.com",
        description="India's only vertically integrated copper producer, from mining through smelting and "
                    "refining; a Government of India enterprise (the 'GOI' in its own CIN marks that).",
    ),
    "hindalco": dict(
        name="Hindalco Industries Limited", short_name="Hindalco", country="India",
        headquarters="Mumbai, Maharashtra", company_type="public_listed",
        cin="L27020MH1958PLC011238", isin="INE038A01020", ticker_nse="HINDALCO", ticker_bse="500440",
        website="https://www.hindalco.com",
        description="Aditya Birla Group's metals flagship, founded 1958. Simultaneously one of the world's "
                    "largest aluminium rolling/recycling companies (via its global subsidiary Novelis) and a "
                    "global leader in copper (its Dahej copper complex) - its own description, and the real "
                    "reason it is tagged under both Copper and Aluminium below.",
    ),
    "vedanta": dict(
        name="Vedanta Limited", short_name="Vedanta", country="India",
        headquarters="Mumbai, Maharashtra", company_type="public_listed",
        cin="L13209MH1965PLC291394", ticker_nse="VEDL",
        website="https://www.vedantalimited.com",
        description="Diversified natural-resources major. Completed a five-way demerger (listed 15-24 June "
                    "2026) that separately listed its aluminium business (now Vedanta Aluminium Metal Ltd), "
                    "oil & gas, power, and iron & steel units; the residual Vedanta Limited retained its "
                    "copper business (branded 'Sterlite Copper': a smelter/refinery at Tuticorin, Tamil Nadu "
                    "and a refinery plus two rod plants at Silvassa) and its stake in Hindustan Zinc. The "
                    "Tuticorin smelter has been shut since May 2018 after fatal anti-pollution protests; as "
                    "of 2026 Vedanta is still in court trying - so far unsuccessfully - to get permission to "
                    "reopen it for scrap-based 'green copper' production, so current copper output is from "
                    "Silvassa only.",
    ),
    "adani_enterprises": dict(
        name="Adani Enterprises Limited", short_name="Adani Enterprises", country="India",
        headquarters="Ahmedabad, Gujarat", company_type="public_listed",
        cin="L51100GJ1993PLC019067", ticker_nse="ADANIENT", ticker_bse="512599",
        website="https://www.adanienterprises.com",
        description="Adani Group's flagship 'incubator' company for new businesses (airports, roads, data "
                    "centres, defence manufacturing, and more). Not itself tagged to a Metals sub-sector here "
                    "- its portfolio is far broader than metals - but its copper subsidiary below is.",
    ),
    "kutch_copper": dict(
        name="Kutch Copper Limited", short_name="Kutch Copper", country="India",
        headquarters="Mundra, Gujarat", company_type="subsidiary",
        description="Wholly-owned subsidiary of Adani Enterprises Ltd, not independently listed. Operates a "
                    "greenfield copper smelting/refining complex at Mundra (1 MTPA capacity across two "
                    "phases); began production in March 2024, and its 'Adani Copper' Grade-A cathode brand "
                    "achieved London Metal Exchange registration in 2026.",
    ),
    "nalco": dict(
        name="National Aluminium Company Limited", short_name="NALCO", country="India",
        headquarters="Bhubaneswar, Odisha", company_type="state_owned",
        cin="L27203OR1981GOI000920", ticker_nse="NATIONALUM", ticker_bse="532234",
        website="https://nalcoindia.com",
        description="Government of India enterprise, incorporated 1981; one of the world's largest "
                    "integrated bauxite-alumina-aluminium-power complexes and among the lowest-cost "
                    "bauxite/alumina producers globally.",
    ),
    "vedanta_aluminium": dict(
        name="Vedanta Aluminium Metal Limited", short_name="Vedanta Aluminium", country="India",
        company_type="public_listed",
        ticker_nse="VAML", ticker_bse="544780",
        website="https://vedantaaluminium.com",
        description="The Vedanta group's aluminium business, demerged from Vedanta Limited and separately "
                    "listed on the NSE/BSE since June 2026 - 'the primary aluminium undertaking of the "
                    "group' (its own description). Operates the Lanjigarh alumina refinery and Jharsuguda "
                    "aluminium smelter (both Odisha) and Bharat Aluminium Company (BALCO) at Korba, "
                    "Chhattisgarh. CIN not yet located from a public filing - left blank rather than guessed.",
    ),
}

# key -> list of sector keys it belongs to (a list, not one value, because a
# company can genuinely sit in more than one - see Hindalco above).
COMPANY_SECTORS = {
    "hindustan_copper": ["copper"],
    "hindalco": ["copper", "aluminium"],
    "vedanta": ["copper"],
    "kutch_copper": ["copper"],
    "nalco": ["aluminium"],
    "vedanta_aluminium": ["aluminium"],
    # adani_enterprises: deliberately untagged - see its description above.
}

OWNERSHIP_EDGES = [
    # (from_key, to_key, rel_type, stake_percent, verification, confidence, is_foreign,
    #  valid_from, valid_to, notes, evidence_list)
    (
        "adani_enterprises", "kutch_copper", "parent_of", "100.00", "verified", 95, False,
        date(2019, 1, 1), None,
        "Kutch Copper Limited is described as a 'wholly owned subsidiary' of Adani Enterprises Ltd in the "
        "company's own media releases. Incorporation date approximate (project set up ahead of the Mundra "
        "refinery's construction) - left loosely dated rather than invented precisely.",
        [
            ("press_release", "Adani's copper unit in Mundra begins operations", "Adani Enterprises Limited",
             "https://www.adanienterprises.com/-/media/project/enterprises/investors/corporate-announcement/aelintimationformediarelease28032024.pdf",
             date(2024, 3, 28), "Media release confirming Kutch Copper Limited as a wholly owned subsidiary of "
             "Adani Enterprises Limited."),
            ("press_release", "Adani Enterprises' Kutch Copper Limited Achieves London Metal Exchange Brand "
             "Registration for 'Adani Copper' Grade-A Cathodes", "Adani Group",
             "https://www.adani.com/newsroom/media-releases/adani-enterprises-kutch-copper-limited-achieves-london-metal-exchange-brand-registration",
             None, "Confirms KCL is 'a wholly owned subsidiary of Adani Enterprises Limited and a part of "
             "the metals and mining portfolio of the Group.'"),
        ],
    ),
]

# (company_key, metric_type, segment, value, unit, period_label, observed_date, source_name, source_url, notes)
METRICS = [
    ("hindustan_copper", "market_cap", "", "38444", "INR crore", "snapshot", date(2026, 12, 14),
     "dhan.co historical market cap", "https://dhan.co/stocks/hindustan-copper-ltd-historical-market-cap/",
     "Point-in-time market cap, not a period figure - fluctuates daily like any listed stock."),
    ("hindalco", "market_cap", "", "207801", "INR crore", "snapshot", date(2026, 11, 23),
     "Screener.in", "https://www.screener.in/company/HINDALCO/", "Point-in-time market cap."),
    ("vedanta", "market_cap", "", "91933", "INR crore", "snapshot", None,
     "Screener.in (consolidated)", "https://www.screener.in/company/VEDL/consolidated/",
     "Post-demerger size - much smaller than pre-demerger Vedanta, since the aluminium/oil & gas/power/"
     "iron & steel businesses were spun out separately in June 2026."),
    ("nalco", "market_cap", "", "54419", "INR crore", "snapshot", None,
     "Screener.in (consolidated)", "https://www.screener.in/company/NATIONALUM/consolidated/",
     "Point-in-time market cap."),
]


class Command(BaseCommand):
    help = "Seed the Copper and Aluminium metal sub-sectors (run after seed_tata_steel)."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            iron_steel_sector = Sector.objects.get(name="Iron & Steel Manufacturing")
        except Sector.DoesNotExist as exc:
            raise CommandError("Sector 'Iron & Steel Manufacturing' not found. Run seed_tata_steel first.") from exc

        sector_objs = {}
        for key, fields in SECTORS.items():
            fields = dict(fields)
            parent_key = fields.pop("parent_key", None)
            obj, _ = Sector.objects.update_or_create(name=fields["name"], defaults=fields)
            sector_objs[key] = obj
            if parent_key:
                obj.parent = sector_objs[parent_key]
                obj.save(update_fields=["parent"])
        # Iron & Steel Manufacturing becomes a child of the new "Metals" parent too,
        # so all three sub-sectors are reachable from the same browsing root.
        iron_steel_sector.parent = sector_objs["metals"]
        iron_steel_sector.save(update_fields=["parent"])
        self.stdout.write(self.style.SUCCESS(f"Sectors ready: {len(sector_objs) + 1}"))

        company_objs = {}
        for key, fields in COMPANIES.items():
            obj, _ = Company.objects.update_or_create(name=fields["name"], defaults=fields)
            company_objs[key] = obj
        for key, sector_keys in COMPANY_SECTORS.items():
            company_objs[key].sectors.set([sector_objs[sk] for sk in sector_keys])
        self.stdout.write(self.style.SUCCESS(f"Companies ready: {len(company_objs)}"))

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
        self.stdout.write(self.style.SUCCESS(f"Ownership edges ready: {edge_count} (evidence: {evidence_count})"))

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
        self.stdout.write(self.style.SUCCESS("Done."))

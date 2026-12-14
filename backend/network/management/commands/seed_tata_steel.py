"""
Seeds a real, publicly-sourced upstream/downstream/logistics network for
Tata Steel Limited (v1 case study company).

Every edge below carries at least one Evidence record with a real URL.
Re-running this command is safe: companies/sectors are upserted by name,
and each edge's evidence is replaced with the current list below.

Run with:  python manage.py seed_tata_steel
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from network.models import Company, Evidence, MetricObservation, RelationshipEdge, Sector

SECTORS = {
    "iron_steel": dict(name="Iron & Steel Manufacturing", classification_system="ISIC Rev.4", code="2410",
                        description="Manufacture of basic iron and steel."),
    "auto_mfg": dict(name="Automobile Manufacturing", classification_system="ISIC Rev.4", code="2910",
                      description="Manufacture of motor vehicles."),
    "metal_mining": dict(name="Mining of Metal Ores", classification_system="ISIC Rev.4", code="0710",
                          description="Mining of iron ores and other metal ores."),
    "construction_eng": dict(name="Construction & Civil Engineering", classification_system="ISIC Rev.4", code="4100",
                              description="Construction of buildings and heavy civil engineering."),
    "port_logistics": dict(name="Port & Marine Logistics", classification_system="ISIC Rev.4", code="5222",
                            description="Service activities incidental to water transportation."),
}

# key -> Company fields. sector uses the SECTORS key above (or None).
COMPANIES = {
    "tata_steel": dict(
        name="Tata Steel Limited", short_name="Tata Steel", country="India",
        headquarters="Mumbai, Maharashtra", sector="iron_steel", company_type="public_listed",
        ticker_bse="500470", ticker_nse="TATASTEEL", isin="INE081A01020",
        website="https://www.tatasteel.com",
        description="Integrated steel producer and India's largest private-sector steel company by "
                     "capacity; part of the Tata Group. v1 focus company of this case study.",
        is_focus_company=True,
    ),
    "noamundi": dict(
        name="Noamundi Iron Mine", short_name="Noamundi", country="India",
        headquarters="West Singhbhum district, Jharkhand", company_type="captive_facility",
        description="Tata Steel's oldest captive iron ore mine, in continuous operation since "
                     "1 June 1925 (100 years in 2025); about 1,500 employees on roll.",
    ),
    "joda_katamati": dict(
        name="Joda-Katamati Iron Ore Complex", short_name="Joda-Katamati Complex", country="India",
        headquarters="Odisha & Jharkhand", company_type="captive_facility",
        description="Aggregate node for Tata Steel's other captive iron-ore mines (Joda East, "
                     "Khondbond, Katamati, Vijaya II, Koida), which together with Noamundi meet "
                     "100% of Tata Steel's Indian iron-ore requirement.",
    ),
    "west_bokaro_jharia": dict(
        name="West Bokaro & Jharia Collieries", short_name="West Bokaro-Jharia", country="India",
        headquarters="Jharkhand", company_type="captive_facility",
        description="Captive coal mines within roughly 200 km of the Jamshedpur plant.",
    ),
    "nmdc": dict(
        name="NMDC Limited", short_name="NMDC", country="India", headquarters="Hyderabad, Telangana",
        sector="metal_mining", company_type="state_owned",
        website="https://www.nmdc.co.in",
        description="India's largest state-owned iron ore miner.",
    ),
    "aus_coking_coal": dict(
        name="Australian Coking Coal Suppliers (Queensland, via Gladstone Port)",
        short_name="Australian Coking Coal", country="Australia", headquarters="Gladstone, Queensland",
        company_type="market_segment",
        description="Aggregate node for Australia's coking-coal export supply chain, not one single "
                     "mining company. Australia supplies roughly half of India's coking-coal imports.",
    ),
    "tsm_canada": dict(
        name="Tata Steel Minerals Canada (Labrador & Northern Quebec iron ore assets)",
        short_name="TSM Canada", country="Canada", headquarters="Labrador City, Newfoundland & Labrador",
        company_type="subsidiary",
        description="Tata Steel-owned iron ore assets in the Labrador and Northern Quebec regions of Canada.",
    ),
    "nippon_steel": dict(
        name="Nippon Steel Corporation", short_name="Nippon Steel", country="Japan",
        headquarters="Tokyo", sector="iron_steel", company_type="public_listed",
        website="https://www.nipponsteel.com",
        description="Japanese steelmaker; signed a technical collaboration agreement with Tata Steel in 2002.",
    ),
    "tata_motors": dict(
        name="Tata Motors Limited", short_name="Tata Motors", country="India",
        headquarters="Mumbai, Maharashtra", sector="auto_mfg", company_type="public_listed",
        website="https://www.tatamotors.com",
        description="Tata Group's automotive arm (named 'Telco' in Tata Steel's 2002 press release).",
    ),
    "mahindra": dict(
        name="Mahindra & Mahindra Limited", short_name="Mahindra & Mahindra", country="India",
        headquarters="Mumbai, Maharashtra", sector="auto_mfg", company_type="public_listed",
        website="https://www.mahindra.com",
    ),
    "ashok_leyland": dict(
        name="Ashok Leyland Limited", short_name="Ashok Leyland", country="India",
        headquarters="Chennai, Tamil Nadu", sector="auto_mfg", company_type="public_listed",
        website="https://www.ashokleyland.com",
    ),
    "hyundai_india": dict(
        name="Hyundai Motor India Limited", short_name="Hyundai Motor India", country="India",
        headquarters="Chennai, Tamil Nadu", sector="auto_mfg", company_type="subsidiary",
        website="https://www.hyundai.co.in",
        description="India-incorporated operating subsidiary of Hyundai Motor Company (South Korea).",
    ),
    "lt": dict(
        name="Larsen & Toubro Limited", short_name="L&T", country="India",
        headquarters="Mumbai, Maharashtra", sector="construction_eng", company_type="public_listed",
        website="https://www.larsentoubro.com",
        description="Diversified engineering & construction major; former 50:50 joint-venture "
                     "partner with Tata Steel in Dhamra Port Company Limited (2011-2014).",
    ),
    "construction_segment": dict(
        name="Construction Sector - House Builders, Rural Roofing & Infrastructure",
        short_name="Construction segment", company_type="market_segment",
        description="Tata Steel's own 'Key Market Segments' category covering individual house "
                     "builders (B2C), rural roofing (B2C) and B2B infrastructure/housing, served under "
                     "the Tata Tiscon, Tata Structura, Tata Pravesh and Tata Shaktee brands.",
    ),
    "automotive_segment": dict(
        name="Automotive Sector - OEMs & Ancillaries", short_name="Automotive segment",
        company_type="market_segment",
        description="Tata Steel's own 'Key Market Segments' category for auto OEMs and ancillaries (B2B/B2ECA).",
    ),
    "general_engineering_segment": dict(
        name="General Engineering Sector - Panels, Appliances, Fabrication & Furniture",
        short_name="General engineering segment", company_type="market_segment",
    ),
    "industrial_segment": dict(
        name="Industrial Sector - LPG Cylinders, Welding & Process Industries",
        short_name="Industrial segment", company_type="market_segment",
    ),
    "agriculture_segment": dict(
        name="Agriculture Sector - Agri Equipment, Fencing, Farming & Irrigation",
        short_name="Agriculture segment", company_type="market_segment",
    ),
    "dhamra_port": dict(
        name="Dhamra Port Company Limited", short_name="Dhamra Port", country="India",
        headquarters="Dhamra, Bhadrak district, Odisha", company_type="joint_venture",
        description="18 m-draft deep-water port handling coking coal, limestone, flux, slag and "
                     "steel, with a 63 km private rail siding. Commissioned 2011 as a 50:50 L&T / "
                     "Tata Steel joint venture; 100% acquired by Adani Ports & SEZ in 2014.",
    ),
    "kictppl": dict(
        name="Kalinga International Coal Terminal Paradip Private Limited",
        short_name="KICTPPL (Paradip)", country="India", headquarters="Paradip, Odisha",
        company_type="external_facility",
        description="Private coal-import terminal at Paradip Port, independent of Tata Steel's ownership.",
    ),
    "gladstone_port": dict(
        name="Gladstone Port, Queensland", short_name="Gladstone Port", country="Australia",
        headquarters="Gladstone, Queensland", company_type="external_facility",
        description="Australian export port from which Tata Steel-chartered Capesize bulk carriers "
                     "have departed with coking coal bound for India.",
    ),
    "east_coast_railway": dict(
        name="East Coast Railway", short_name="East Coast Railway", country="India",
        headquarters="Bhubaneswar, Odisha", company_type="government_body",
        description="Indian Railways zone; notified the Dhamra Port Company siding (code DPCB) as a "
                     "full-rake handling point.",
    ),
    "adani_ports": dict(
        name="Adani Ports and Special Economic Zone Limited", short_name="Adani Ports (APSEZ)",
        country="India", headquarters="Ahmedabad, Gujarat", sector="port_logistics",
        company_type="public_listed", website="https://www.adaniports.com",
        description="Acquired 100% of Dhamra Port Company Limited from L&T and Tata Steel in 2014.",
    ),
}

# Each metric: company key, type, value, unit, period_label, observed_date, source_name, source_url
METRICS = [
    ("tata_steel", "revenue", "218543", "INR crore", "FY2025 (consolidated)", "2025-03-31",
     "Tata Steel Q4 FY2025 results press release",
     "https://www.tatasteel.com/media/23827/4qfy2025-press-release.pdf"),
    ("tata_steel", "production_volume", "5.44", "million tonnes crude steel / quarter",
     "Q4 FY2025, India operations", "2025-03-31", "Tata Steel Q4 FY2025 results press release",
     "https://www.tatasteel.com/media/23827/4qfy2025-press-release.pdf"),
    ("tata_steel", "market_cap", "202108", "INR crore", "Market cap (screener.in, live)", None,
     "screener.in", "https://www.screener.in/company/TATASTEEL/"),
    ("tata_steel", "employees", "115790", "count", "CY2025", None, "Trading Economics",
     "https://tradingeconomics.com/tata:in:employees"),
    ("tata_steel", "employees", "112262", "count", "FY2026 (fiscal year end Mar 2026)", "2026-03-31",
     "stockanalysis.com", "https://stockanalysis.com/quote/nse/TATASTEEL/revenue/"),
]

# Each edge: (from_key, to_key, direction, relationship_type, product_or_material, geography,
#             verification_status, confidence, is_foreign, valid_from, valid_to, notes, [evidence...])
# Each evidence tuple: (source_type, title, publisher, url, published_date, excerpt)
EDGES = [
    ("noamundi", "tata_steel", "upstream", "raw_material_supplier", "Iron ore",
     "West Singhbhum district, Jharkhand, India", "verified", 100, False, None, None,
     "Tata Steel's flagship captive mine, in continuous operation since 1 June 1925 "
     "(100 years in 2025); about 1,500 employees on roll.",
     [
        ("press_release", "Tata Steel's Noamundi Iron Mine celebrates 100 Years of Sustainable Mining",
         "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2024/tata-steel-s-noamundi-iron-mine-celebrates-hundred-years-of-sustainable-mining/",
         "2024-06-01", "Noamundi Iron Mine has been in operation for the past 100 years, providing a "
         "reliable source of high-quality iron ore."),
        ("other", "A Century Of Unearthing Progress", "Tata.com",
         "https://www.tata.com/newsroom/business/tata-steel-noamundi-100-years", None,
         "Employs ~1,500 people directly on its rolls and indirectly supports thousands more."),
     ]),
    ("joda_katamati", "tata_steel", "upstream", "raw_material_supplier", "Iron ore",
     "Odisha & Jharkhand, India", "verified", 95, False, None, None,
     "Aggregate of Joda East, Khondbond, Katamati, Vijaya II and Koida captive mines; together with "
     "Noamundi these meet 100% of Tata Steel's Indian iron-ore needs.",
     [
        ("company_filing", "Integrated Report and Annual Accounts 2022-23 - Manufactured Capital",
         "Tata Steel", "https://www.tatasteel.com/investors/integrated-report-2022-23/manufactured-capital.html",
         None, "Six operating iron ore mining facilities viz. Noamundi, Katamati, Joda East, "
         "Khondbond, Vijaya II and Koida."),
        ("company_filing", "Integrated Report and Annual Accounts 2024-25 - Natural Capital",
         "Tata Steel", "https://www.tatasteel.com/investors/integrated-report-2024-25/natural-capital.html",
         None, "Tata Steel meets 100% of its iron ore needs in India through its six captive mines."),
     ]),
    ("west_bokaro_jharia", "tata_steel", "upstream", "raw_material_supplier",
     "Coking coal (domestic, captive)", "Jharkhand, India", "verified", 90, False, None, None,
     "Captive collieries within ~200 km of Jamshedpur; supplied roughly 21% of India-operations coal "
     "requirement per the FY2021-22 Integrated Report, with the remainder imported.",
     [
        ("company_filing", "Integrated report & annual accounts 2021-22 - Manufactured Capital",
         "Tata Steel", "https://www.tatasteel.com/investors/integrated-report-2021-22/manufactured-capital.html",
         None, "Coal mines in West Bokaro and Jharia which provide ~21% of coal requirement for our "
         "India operations."),
        ("other", "Sustainable Mining Practices & Responsible Mining", "Tata Steel",
         "https://www.tatasteel.com/sustainability/environment/sustainable-mining/", None,
         "Captive coal mines at Jharia and West Bokaro in Jharkhand, located within 200 km radius of "
         "Jamshedpur."),
     ]),
    ("nmdc", "tata_steel", "upstream", "raw_material_supplier", "Iron ore (one-off external purchase)",
     "India", "verified", 90, False, "2014-01-01", "2014-12-31",
     "First time in Tata Steel's history it bought iron ore externally, after a Supreme Court-mandated "
     "mining ban cut captive output; about 0.8 million tonnes came from NMDC, the rest imported from "
     "Australia.",
     [
        ("news_article", "Tata Steel is buying iron ore for first time in its history", "The Economic Times",
         "https://economictimes.indiatimes.com/industry/indl-goods/svs/steel/tata-steel-is-buying-iron-ore-for-first-time-in-its-history/articleshow/45402625.cms",
         None, "The company has bought iron ore from state-run NMDC besides importing the key "
         "steel making raw material from Australia."),
     ]),
    ("aus_coking_coal", "tata_steel", "upstream", "raw_material_supplier", "Coking coal (imported)",
     "Queensland, Australia -> Odisha, India", "verified", 90, True, None, None,
     "India's steel sector imports about 95% of its coking-coal needs, with Australia the single "
     "largest source (roughly half of imports in recent years). Tata Steel planned to import ~1 "
     "million tonnes in FY24 via LNG-powered Capesize vessels from Australia.",
     [
        ("press_release",
         "Tata Steel becomes the first company in India to use LNG powered Capesize bulk carrier for "
         "its raw material movement from Australia to India", "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2023/tata-steel-becomes-the-first-company-in-india-to-use-lng-powered-capesize-bulk-carrier-for-its-raw-material-movement-from-australia-to-india/",
         "2023-07-28", "Tata Steel plans to import ~1 million tons of coking coal in FY24 from "
         "Australia in such LNG powered vessels."),
        ("news_article", "Rising Coking Coal Prices Squeeze Indian Steel Mills' Margins Amid Global "
         "Supply Disruptions", "ET Energyworld",
         "https://energy.economictimes.indiatimes.com/news/coal/indian-steel-mills-face-margin-squeeze-as-global-coking-coal-prices-rise/133366548",
         None, "India meets 95% of its coking coal needs through imports, with at least half shipped "
         "from Australia."),
     ]),
    ("tsm_canada", "tata_steel", "upstream", "raw_material_supplier", "Iron ore (equity asset)",
     "Labrador & Northern Quebec, Canada", "verified", 85, True, None, None,
     "Tata Steel-owned iron-ore assets in Canada, disclosed in the natural-capital section of its "
     "integrated annual reports.",
     [
        ("company_filing", "Integrated Report and Annual Accounts 2024-25 - Natural Capital",
         "Tata Steel", "https://www.tatasteel.com/investors/integrated-report-2024-25/natural-capital.html",
         None, "Tata Steel owns iron ore assets in the Labrador and Northern Quebec regions of Canada."),
     ]),
    ("nippon_steel", "tata_steel", "partner", "technology_partner", "Steel-making technical collaboration",
     "Japan -> India", "verified", 90, True, "2002-02-18", None,
     "Technical collaboration agreement announced in February 2002; the same announcement named Tata "
     "Steel's auto-sector customers (see downstream edges).",
     [
        ("press_release", "Tata Steel Signs Technical Agreement with Nippon Steel", "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2002/tata-steel-signs-technical-agreement-with-nippon-steel/",
         "2002-02-18", "Tata Steel is already serving the ever growing sophisticated steel market for "
         "the Indian auto majors such as Ashok Leyland, Telco, Hyundai, Mahindra & Mahindra etc."),
     ]),
    ("tata_steel", "tata_motors", "downstream", "finished_goods_customer",
     "Hot-rolled, cold-rolled & coated steel coils/sheets for auto body & chassis", "India",
     "verified", 90, False, None, None,
     "Named as 'Telco' (Tata Motors' former name) among Tata Steel's auto-sector customers in a 2002 "
     "company press release; automotive OEMs remain one of Tata Steel's five official key-market "
     "segments.",
     [
        ("press_release", "Tata Steel Signs Technical Agreement with Nippon Steel", "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2002/tata-steel-signs-technical-agreement-with-nippon-steel/",
         "2002-02-18", "Indian auto majors such as Ashok Leyland, Telco, Hyundai, Mahindra & Mahindra."),
        ("other", "Key Market & Industry segments", "Tata Steel",
         "https://www.tatasteel.com/corporate/our-value-chain/key-market-segments/", None,
         "Automotive | Auto OEMs (B2B) | Hot Rolled, Cold Rolled, Coated Steel Coils & Sheets."),
     ]),
    ("tata_steel", "mahindra", "downstream", "finished_goods_customer",
     "Hot-rolled, cold-rolled & coated steel coils/sheets for auto body & chassis", "India",
     "verified", 85, False, None, None,
     "Named among Tata Steel's auto-sector customers in the same 2002 press release.",
     [
        ("press_release", "Tata Steel Signs Technical Agreement with Nippon Steel", "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2002/tata-steel-signs-technical-agreement-with-nippon-steel/",
         "2002-02-18", "Indian auto majors such as Ashok Leyland, Telco, Hyundai, Mahindra & Mahindra."),
     ]),
    ("tata_steel", "ashok_leyland", "downstream", "finished_goods_customer",
     "Hot-rolled, cold-rolled & coated steel coils/sheets for commercial-vehicle body & chassis", "India",
     "verified", 85, False, None, None,
     "Named among Tata Steel's auto-sector customers in the same 2002 press release.",
     [
        ("press_release", "Tata Steel Signs Technical Agreement with Nippon Steel", "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2002/tata-steel-signs-technical-agreement-with-nippon-steel/",
         "2002-02-18", "Indian auto majors such as Ashok Leyland, Telco, Hyundai, Mahindra & Mahindra."),
     ]),
    ("tata_steel", "hyundai_india", "downstream", "finished_goods_customer",
     "Hot-rolled, cold-rolled & coated steel coils/sheets for auto body & chassis", "India",
     "verified", 85, False, None, None,
     "Named among Tata Steel's auto-sector customers in the same 2002 press release.",
     [
        ("press_release", "Tata Steel Signs Technical Agreement with Nippon Steel", "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2002/tata-steel-signs-technical-agreement-with-nippon-steel/",
         "2002-02-18", "Indian auto majors such as Ashok Leyland, Telco, Hyundai, Mahindra & Mahindra."),
     ]),
    ("tata_steel", "construction_segment", "downstream", "end_market_segment",
     "Tata Tiscon rebars, Tata Structura pipes, Tata Pravesh doors, Tata Shaktee roofing sheets", "India",
     "verified", 95, False, None, None, "Direct from Tata Steel's own official market-segment page.",
     [
        ("other", "Key Market & Industry segments", "Tata Steel",
         "https://www.tatasteel.com/corporate/our-value-chain/key-market-segments/", None,
         "Construction | Individual House Builders (B2C) | Tata Tiscon (Rebars), Tata Structura "
         "(Pipes), Tata Pravesh (Doors & Windows)."),
     ]),
    ("tata_steel", "automotive_segment", "downstream", "end_market_segment",
     "Hot/cold-rolled & coated coils and sheets, tubes, spring & bearing steel", "India",
     "verified", 95, False, None, None, "Direct from Tata Steel's own official market-segment page.",
     [
        ("other", "Key Market & Industry segments", "Tata Steel",
         "https://www.tatasteel.com/corporate/our-value-chain/key-market-segments/", None,
         "Automotive | Auto OEMs (B2B) / Auto Ancillaries (B2B, B2ECA)."),
     ]),
    ("tata_steel", "general_engineering_segment", "downstream", "end_market_segment",
     "Steelium panel, Galvano panel & appliance steel", "India", "verified", 95, False, None, None,
     "Direct from Tata Steel's own official market-segment page.",
     [
        ("other", "Key Market & Industry segments", "Tata Steel",
         "https://www.tatasteel.com/corporate/our-value-chain/key-market-segments/", None,
         "General Engineering | Panel & appliances, Fabrication & Capital Goods, Furnitures (B2ECA)."),
     ]),
    ("tata_steel", "industrial_segment", "downstream", "end_market_segment",
     "Wide hot-rolled coil for LPG cylinders, wire rods for welding, ferro-chrome process tubes", "India",
     "verified", 95, False, None, None, "Direct from Tata Steel's own official market-segment page.",
     [
        ("other", "Key Market & Industry segments", "Tata Steel",
         "https://www.tatasteel.com/corporate/our-value-chain/key-market-segments/", None,
         "Industrial | LPG (B2B) / Welding (B2B) / Process Industries e.g. Cement, power, steel (B2B)."),
     ]),
    ("tata_steel", "agriculture_segment", "downstream", "end_market_segment",
     "Bearing steel, GI wires, conveyance tubes", "India", "verified", 95, False, None, None,
     "Direct from Tata Steel's own official market-segment page.",
     [
        ("other", "Key Market & Industry segments", "Tata Steel",
         "https://www.tatasteel.com/corporate/our-value-chain/key-market-segments/", None,
         "Agriculture | Agri equipment (B2B) / Fencing, Farming & Irrigation (B2C)."),
     ]),
    ("lt", "dhamra_port", "partner", "joint_venture_partner", "Port infrastructure (50:50 JV)",
     "Odisha, India", "verified", 95, False, "2011-01-01", "2014-06-23",
     "Dhamra Port Company Limited was commissioned in 2011 as a 50:50 joint venture between L&T "
     "(via L&T Infrastructure Development Projects) and Tata Steel; both sold their stakes to Adani "
     "Ports & SEZ in 2014.",
     [
        ("news_article", "Adani Ports & SEZ to acquire Orissa port for Rs 5,500 crore", "The Indian Express",
         "https://indianexpress.com/article/business/business-others/adani-ports-sez-to-acquire-orissa-port-for-rs-5500-crore/",
         "2014-05-16", "DPCL was a 50:50 joint venture between L&T and Tata Steel."),
     ]),
    ("tata_steel", "dhamra_port", "partner", "joint_venture_partner", "Port infrastructure (50:50 JV)",
     "Odisha, India", "verified", 95, False, "2011-01-01", "2014-06-23",
     "Dhamra Port Company Limited was commissioned in 2011 as a 50:50 joint venture between L&T and "
     "Tata Steel; both sold their stakes to Adani Ports & SEZ in 2014.",
     [
        ("news_article", "Adani Ports & SEZ to acquire Orissa port for Rs 5,500 crore", "The Indian Express",
         "https://indianexpress.com/article/business/business-others/adani-ports-sez-to-acquire-orissa-port-for-rs-5500-crore/",
         "2014-05-16", "DPCL was a 50:50 joint venture between L&T and Tata Steel."),
     ]),
    ("adani_ports", "dhamra_port", "partner", "acquirer_owner",
     "100% acquisition of Dhamra Port Company Limited", "India", "verified", 95, False,
     "2014-06-23", None,
     "Adani Ports & SEZ acquired 100% of Dhamra Port Company Limited from L&T IDPL and Tata Steel for "
     "an enterprise value of about Rs 5,500 crore; deal signed 16 May 2014, completed 23 June 2014.",
     [
        ("news_article", "Adani acquires Dhamra port for enterprise value of Rs 5,500 crore",
         "The Times of India",
         "https://timesofindia.indiatimes.com/business/india-business/Adani-acquires-Dhamra-port-for-enterprise-value-of-Rs-5500-crore/articleshow/35213883.cms",
         "2014-05-16", "APSEZ executed a definitive agreement with L&T IDPL and Tata Steel Limited to "
         "acquire 100% stake in Dhamra Port Company Limited at an enterprise value of Rs 5500 crores."),
        ("news_article", "Adani completes acquisition of Dhamra Port in Odisha", "The Economic Times",
         "https://economictimes.indiatimes.com/industry/transportation/shipping-/-transport/adani-completes-acquisition-of-dhamra-port-in-odisha/articleshow/37094630.cms",
         "2014-06-23", "APSEZ has completed the acquisition of 100 per cent stake in the Dhamra Port "
         "Company Limited from L&TIDPL and Tata Steel."),
     ]),
    ("dhamra_port", "tata_steel", "logistics", "port_logistics_provider",
     "Coking coal, limestone, flux, slag & finished-steel handling", "Dhamra, Odisha, India",
     "verified", 90, False, "2011-01-01", None,
     "Tata Steel kept a long-standing association with Dhamra Port for handling coal, flux, "
     "limestone, slag and steel even after Adani Ports acquired the port in 2014.",
     [
        ("news_article", "Tata leadership visits Dhamra Port, reviews expansion plans", "Times of India",
         "https://timesofindia.indiatimes.com/city/bhubaneswar/tata-leadership-visits-dhamra-port-reviews-expansion-plans/articleshow/129851460.cms",
         None, "Tata Steel has a long-standing association with Dhamra Port for handling coal, flux, "
         "limestone, slag and steel."),
     ]),
    ("gladstone_port", "dhamra_port", "logistics", "raw_material_shipping_route",
     "Coking coal (Capesize bulk carrier)", "Gladstone, Queensland, Australia -> Dhamra, Odisha, India",
     "verified", 90, True, None, None,
     "MV Ubuntu Unity berthed at Dhamra Port on 24 July 2023 to discharge 1,65,700 metric tons of "
     "coking coal shipped from Australia, on Tata Steel's first LNG-powered Capesize voyage.",
     [
        ("press_release",
         "Tata Steel becomes the first company in India to use LNG powered Capesize bulk carrier for "
         "its raw material movement from Australia to India", "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2023/tata-steel-becomes-the-first-company-in-india-to-use-lng-powered-capesize-bulk-carrier-for-its-raw-material-movement-from-australia-to-india/",
         "2023-07-28", "On July 24, 2023, cape vessel 'MV Ubuntu Unity' successfully berthed at "
         "Dhamra port to discharge 1,65,700 metric tons of coal."),
     ]),
    ("gladstone_port", "kictppl", "logistics", "raw_material_shipping_route",
     "Coking coal (Capesize bulk carrier, B24 biofuel voyage)",
     "Gladstone, Queensland, Australia -> Paradip, Odisha, India", "verified", 90, True, None, None,
     "MV Cape XL departed Gladstone on 17 April 2024 with 1,48,500 metric tons of coal and berthed at "
     "KICTPPL, Paradip on 8 May 2024, on a fully-loaded B24-biofuel voyage - the first such voyage by "
     "an Indian steelmaker.",
     [
        ("press_release",
         "Tata Steel becomes the first Indian steel company to perform full laden leg on B24 biofuel "
         "for its raw material shipment from Australia to India", "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2024/tata-steel-becomes-the-first-indian-steel-company-to-perform-full-laden-leg-on-b24-biofuel-for-its-raw-material-shipment-from-australia-to-india/",
         "2024-05-09", "MV Cape XL departed from Gladstone port after loading coal. It successfully "
         "berthed at Kalinga International Coal Terminal Paradip Private Ltd. on May 8, 2024, to "
         "discharge 1,48,500 metric tons of coal."),
        ("news_article",
         "Tata Steel becomes first Indian steel company to complete fully loaded voyage from Australia "
         "to India on B24 biofuel", "The Economic Times",
         "https://economictimes.indiatimes.com/industry/transportation/shipping-/-transport/tata-steel-becomes-first-indian-steel-company-to-complete-fully-loaded-voyage-from-australia-to-india-on-b24-biofuel/articleshow/109976300.cms",
         "2024-05-09", "MV Cape XL departed from Gladstone port after loading 1,48,500 metric tons of "
         "coal on April 17, and arrived at Kalinga International Coal Terminal Paradip Private Ltd."),
     ]),
    ("kictppl", "tata_steel", "logistics", "port_logistics_provider", "Imported coking coal discharge",
     "Paradip, Odisha, India", "verified", 90, False, None, None,
     "Private coal-import terminal at Paradip Port; Tata Steel has discharged Australian "
     "coking-coal cargoes here (e.g. MV Cape XL, May 2024).",
     [
        ("press_release",
         "Tata Steel becomes the first Indian steel company to perform full laden leg on B24 biofuel "
         "for its raw material shipment from Australia to India", "Tata Steel Newsroom",
         "https://www.tatasteel.com/newsroom/press-releases/india/2024/tata-steel-becomes-the-first-indian-steel-company-to-perform-full-laden-leg-on-b24-biofuel-for-its-raw-material-shipment-from-australia-to-india/",
         "2024-05-09", "Berthed at Kalinga International Coal Terminal Paradip Private Ltd. (KICTPPL) "
         "port on May 8, 2024, to discharge 1,48,500 metric tons of coal."),
        ("other", "Kalinga International Coal Terminal", "Global Energy Monitor (gem.wiki)",
         "https://www.gem.wiki/Kalinga_International_Coal_Terminal", None,
         "An operating coal import terminal at Paradip Port, operated by Kalinga International Coal "
         "Terminal Paradip Private Limited (KICTPPL)."),
     ]),
    ("east_coast_railway", "dhamra_port", "logistics", "rail_freight_corridor",
     "Coking coal, fertiliser, container & POL outward rail traffic", "Odisha, India", "verified", 80,
     False, None, None,
     "Indian Railways notified the Dhamra Port Company siding (alpha code DPCB) as a full-rake "
     "handling point.",
     [
        ("government_record", "East Coast Railway notification - full rake handling points",
         "East Coast Railway, Indian Railways",
         "https://eastcoastrail.indianrailways.gov.in/ecor-view/HQ/Head%20Quarter/1335358381013-59(G)2011.pdf",
         None, "Dhamra Port Company Limited siding (Alpha code: DPCB) was notified as a full rake "
         "handling point for outward traffic: coking coal, fertilisers, containers & POL."),
     ]),
]


class Command(BaseCommand):
    help = "Seed the v1 case-study network: Tata Steel's upstream/downstream/logistics relationships."

    @transaction.atomic
    def handle(self, *args, **options):
        sector_objs = {}
        for key, fields in SECTORS.items():
            obj, created = Sector.objects.update_or_create(name=fields["name"], defaults=fields)
            sector_objs[key] = obj
        self.stdout.write(self.style.SUCCESS(f"Sectors ready: {len(sector_objs)}"))

        company_objs = {}
        for key, fields in dict(COMPANIES).items():
            fields = dict(fields)
            sector_key = fields.pop("sector", None)
            obj, created = Company.objects.update_or_create(name=fields["name"], defaults=fields)
            company_objs[key] = obj
            if sector_key:
                obj.sectors.set([sector_objs[sector_key]])
        self.stdout.write(self.style.SUCCESS(f"Companies ready: {len(company_objs)}"))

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
        for (from_key, to_key, direction, rel_type, product, geography, verification, confidence,
             is_foreign, valid_from, valid_to, notes, evidence_list) in EDGES:
            edge, created = RelationshipEdge.objects.update_or_create(
                from_company=company_objs[from_key], to_company=company_objs[to_key],
                relationship_type=rel_type,
                defaults=dict(
                    direction=direction, product_or_material=product, geography=geography,
                    verification_status=verification, confidence_score=confidence, is_foreign=is_foreign,
                    valid_from=valid_from, valid_to=valid_to, notes=notes,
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

        self.stdout.write(self.style.SUCCESS(f"Relationship edges ready: {edge_count}"))
        self.stdout.write(self.style.SUCCESS(f"Evidence records ready: {evidence_count}"))
        self.stdout.write(self.style.SUCCESS("Done. Run the dev server and open / to view the graph."))

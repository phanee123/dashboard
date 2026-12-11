# Monitoring Application — v1 (Tata Steel case study)

A personal, local-first "Bloomberg-for-supply-chains" project: pick a company,
see its upstream suppliers, downstream customers, and logistics routes
(domestic and foreign), with every relationship backed by a public source.

v1 is deliberately small: **one company, one sector, fully real public data,
zero paid services.** The full long-term architecture (multi-company,
inferred-relationship scoring, enterprise auth, search, pipelines) is captured
in [Roadmap](#roadmap) below rather than built up front.

## Case study company

**Tata Steel Limited** (NSE: TATASTEEL, BSE: 500470) — Iron & Steel
manufacturing. Chosen because its own public filings and press releases name
specific captive mines, specific import logistics (ports, even vessel names),
a specific historical supplier (NMDC), a Canadian subsidiary, named auto-OEM
customers, and an official market-segment breakdown — enough to build a real,
citable graph without guessing. See `backend/network/management/commands/seed_tata_steel.py`
for every node/edge and its source URL.

## Stack (v1)

| Layer | Choice |
|---|---|
| Backend | Django + Django REST Framework (Python) |
| Database | PostgreSQL 16 |
| Curation UI | Django admin (edit companies/edges/evidence without building a CRUD UI) |
| Graph view | One Django template + [Cytoscape.js](https://js.cytoscape.org/) via CDN (no frontend build step) |
| Dev/runtime | Docker Compose (`db` + `backend` services) |

Everything here is free and open-source. Nothing paid is required to reach
this v1.

### Why not the full "Bloomberg-scale" stack yet

Celery/Valkey, Dagster, OpenSearch, Apache AGE, Keycloak, React — all
discussed earlier as the eventual architecture — are deferred. A single
company with ~24 relationships doesn't need a job queue, a graph database, or
SSO. They come back in the roadmap once there's a real second company to
ingest, a real need for full-text search across evidence text, or a real
multi-user requirement.

## Data model

Every relationship is a **claim**, not a fact, and carries its own evidence:

```
Sector --------- Company ------ MetricObservation (metric_type, segment, value, unit, period_label)
                    |  \  \  \
                    |   \  \  \
                    |    \  \  CreditRating (agency, grade, outlook, previous_grade, rating_date)
                    |     \  BoardRole (person, role, title, is_current, tenure) --- Person
              RelationshipEdge (direction, type, product, verification_status,
                                 confidence_score, is_foreign, stake_percent,
                                 quantity_value/unit/period, valid_from/to)
                    |
                 Evidence (source_type, title, publisher, url, published_date)
```

`MetricObservation.segment` (e.g. `"Standalone"`, `"Consolidated"`,
`"Consolidated: India"`, `"Consolidated: UK"`) lets the same `metric_type`
(revenue, EBITDA, ...) carry several simultaneous, non-comparable values for
the same period - and `unit` is free text precisely so a segment can report
in its own currency (Tata Steel's UK/Netherlands figures are seeded in GBP/
EUR million, not force-converted to INR crore).

- `verification_status`: `verified` (direct primary evidence) · `corroborated`
  (multiple independent sources) · `inferred` (derived from indirect signals)
  · `possible` (weak signal, needs review). Every edge seeded in v1 is
  `verified`, each with at least one real source URL. (The `inferred`/
  `possible` tiers exist in the schema but have no seeded examples yet —
  that's the still-pending "undisclosed supplier" feature, see Roadmap.)
- `direction`: `upstream` (supplier) · `downstream` (customer) ·
  `logistics` (ports/rail/shipping) · `partner` (JV / technology tie-up) ·
  `ownership` (shareholding/parent-subsidiary, with an optional `stake_percent`).
- `valid_from` / `valid_to`: relationships are time-bound. Two examples now
  in the data: Tata Steel's and L&T's joint-venture stake in Dhamra Port
  Company Limited is modelled as valid 2011–2014 (Adani Ports bought both
  stakes in 2014), and NINL's subsidiary relationship starts 2025-07-24 with
  a note that a board-approved merger into Tata Steel itself was pending
  completion as of this data.
- `is_foreign`: flags relationships that cross a border (e.g. Gladstone Port,
  Australia → Dhamra Port, India).
- Not every node is a legal company — captive mines, ports, a railway zone,
  and a philanthropic trust group are modelled too (`company_type` includes
  `captive_facility`, `external_facility`, `government_body`, `trust`),
  because they're real nodes in the network even though they aren't a
  standard operating company.
- `Person` / `BoardRole` are deliberately **not** graph nodes — they live in
  the company detail view, not the Cytoscape canvas. The payoff: a
  `BoardRole` serializer computes `also_serves_at`, i.e. every other company
  in the database where that same person currently holds a role. Two
  companies with zero `RelationshipEdge` between them can still show up as
  linked this way — e.g. Natarajan Chandrasekaran currently chairs both Tata
  Steel and Tata Motors, which the app surfaces automatically, not by
  hand-coding a Tata-Steel-to-Tata-Motors edge.

## Running it

Requires Docker (already installed/running if you're reading this on the dev
machine this was built on).

```powershell
docker compose up -d --build
```

This builds the backend image, starts Postgres, waits for it to be healthy,
then runs migrations, seeds the Tata Steel network, and starts the dev server.

Open:
- **Graph view:** http://localhost:8000/
- **API root:** http://localhost:8000/api/companies/
- **Network endpoint:** http://localhost:8000/api/companies/231/network/?hops=2
- **Admin (curation UI):** http://localhost:8000/admin/

To create an admin login:

```powershell
docker compose exec backend python manage.py createsuperuser
```

To re-run the seed commands after editing them (safe — everything is upserted
by name, in dependency order):

```powershell
docker compose exec backend python manage.py seed_tata_steel
docker compose exec backend python manage.py seed_ownership_structure
docker compose exec backend python manage.py seed_related_party_transactions
docker compose exec backend python manage.py seed_credit_ratings
docker compose exec backend python manage.py seed_financial_history
docker compose exec backend python manage.py seed_edge_quantities
```

(Use `docker compose exec -T ...` — without `-T`, exec allocates a pseudo-TTY
that has produced garbled/truncated output from this shell in this setup.)

To run the test suite:

```powershell
docker compose exec backend python manage.py test network
```

### Known issue: don't run Django from a host venv against this Postgres

On this machine, connecting from a host-side Python/psycopg (outside Docker)
to the Postgres container's published port 5432 fails with a password-auth
error that never reaches Postgres's own logs — almost certainly something in
Docker Desktop's Windows port-forwarding (or local security software)
mangling the connection, not a real credentials problem (`docker exec ...
psql` against the same container works fine). That's why the backend runs
**inside** Docker Compose too, talking to `db` over the internal network,
instead of a host venv talking to a published port. A `.venv` is still useful
for editor tooling/autocomplete; just don't expect `manage.py runserver` from
it to reach the dockerized Postgres.

## Project layout

```
backend/
  config/            Django project settings/urls
  network/
    models.py         Company, Sector, RelationshipEdge, Evidence, MetricObservation,
                       Person, BoardRole
    admin.py           Curation UI
    serializers.py / views.py / urls.py    REST API (+ BFS network traversal,
                       + board-interlock lookup)
    management/commands/
      seed_tata_steel.py                   Core supply-chain/logistics dataset
      seed_ownership_structure.py          Ownership tree + board/KMP (depends on the above)
      seed_related_party_transactions.py   RPT-disclosed edges + board-data corrections
                                            (depends on both of the above)
      seed_credit_ratings.py               Five rating agencies' actions on Tata Steel
                                            (depends on seed_tata_steel)
      seed_financial_history.py            Multi-year standalone/consolidated/segment
                                            financials (depends on seed_tata_steel)
      seed_edge_quantities.py              Quantifies existing edges ('how much', not just
                                            'who'); depends on all three layers above
    templates/network/graph.html            Cytoscape.js graph view
    tests.py
docker-compose.yml   db + backend services
```

Each data "layer" gets its own seed command rather than one growing file —
`seed_ownership_structure.py` is the pattern to follow for the next layers
below (e.g. a future `seed_related_party_transactions.py`).

## Roadmap

### Profile depth (what makes the data "airtight")

In priority order, highest leverage first:

1. ~~**Ownership & corporate structure**~~ — done. CIN/LEI identifiers,
   Tata Trusts → Shapoorji Pallonji → Tata Sons → Tata Steel ownership chain
   (plus the reverse 3.06% cross-holding), subsidiaries (NINL, Nederland, UK,
   Thailand), and current board/KMP with the board-interlock lookup.
2. ~~**Related-party transactions**~~ — done. SEBI LODR Regulation 23
   disclosures surfaced TM International Logistics (a 2002 JV with Japan's
   NYK and Germany's IQ Martrade, now 74%-owned after an August 2026
   buyout), Tata International Singapore (a named RPT counterparty for
   export sales), Tata Steel Foundation (the CSR subsidiary, with real
   spend figures), and the Tata brand royalty arrangement with Tata Sons.
   Also corrected two board-data approximations from layer 1 (Chandrasekaran's
   exact appointment date/DIN; added Noel Tata's own Tata Steel directorship,
   which he's now retiring from) and added a second live interlock
   (Narendran now also chairs Tata International).
3. ~~**Credit rating rationale**~~ — done. Five agencies now on record for
   Tata Steel: CARE (AA+ Stable, domestic), ICRA (A1+ short-term, with an
   explicit note on Tata Sons parental support), Moody's (Baa2 Stable,
   international), India Ratings/Fitch (AAA Stable, domestic - the
   strongest grade of the five), S&P Global (BBB Stable, international).
   The domestic-vs-international split (AAA/AA+ vs Baa2/BBB) is kept as a
   real, informative disagreement between scales rather than collapsed into
   one number, and two agencies' own rationale text cites likely Tata Sons
   support as a ratings factor - tying straight back to the ownership layer.
4. ~~**Multi-period, segment-level financials**~~ — done. `MetricObservation`
   gained a `segment` field; Tata Steel now has a 3-year standalone/
   consolidated revenue series, a 4-year consolidated EBITDA series (FY23
   dip, FY26 recovery), net worth/net debt, and geographic-segment revenue
   and EBITDA for India/Netherlands/UK/South-East Asia/NINL. Kept as a real
   number rather than smoothed over: in H1 FY2025-26 the UK segment ran an
   EBITDA **loss** (-£107m) while Netherlands and India were profitable the
   same half-year - a single blended group EBITDA figure would have hidden
   that.
5. ~~**Edge quantification**~~ — done. `RelationshipEdge` gained
   `quantity_value`/`quantity_unit`/`quantity_period`. Eight edges are now
   quantified: Noamundi's exact 9.5 MTPA output (of 19 MTPA capacity),
   West Bokaro/Jharia's 21% coal share, NMDC's 0.8 Mt one-off purchase,
   the two actual Capesize voyage tonnages, the RPT 0.14% sale-of-goods
   figure, and the brand-royalty ₹200cr group cap. Left deliberately
   **unquantified**, on purpose: the named auto-OEM customer edges and the
   five end-market-segment edges - Tata Steel's public disclosure doesn't
   break sales down by customer or segment mix, and this project isn't
   going to invent a number to fill that gap. That absence is itself a
   finding about the ceiling of public-data-only "airtightness."
6. **The actual inferred/possible tier** — every edge today is `verified`.
   Adding `inferred`/`possible` candidate edges (product/geography/capacity
   matching, or wider news scraping for named-but-unconfirmed deals) is the
   "undisclosed supplier" feature from the original brief, and needs a real
   scoring methodology, not just more verified nodes.
7. **Competitor/peer set** — JSW Steel, SAIL, ArcelorMittal Nippon Steel
   India — so `Sector` means "compare against," not just a label.
8. Lower priority but real: legal/regulatory (litigation, mining-lease
   status), ESG/safety (DGMS mine safety data, mandated CSR spend), trade/
   customs shipment data (upgrades the two Australia voyages we have from
   anecdotes to a systematic pattern), earnings-call transcripts, and a
   geospatial plant/port map view.

### Architecture (not built yet, deliberately)

Celery/Valkey, Dagster, OpenSearch, Apache AGE, Keycloak, React — all
discussed as the eventual stack — are deferred until there's a real second
company to ingest at scale, a real full-text search need, or a real
multi-user need:

1. **Second company as its own focus node** — some edges (Tata Steel →
   Tata Motors) already exist, so the graph should connect once Tata Motors
   gets its own seed layer.
2. **Sector classification depth** — proper NAICS/ISIC/NIC table + crosswalks,
   many-to-many secondary sectors per company.
3. **Search** — PostgreSQL full-text + `pg_trgm` first; OpenSearch only if/when
   document volume justifies it.
4. **Graph queries at scale** — Apache AGE (openCypher on Postgres) if/when
   recursive CTEs stop being fast enough.
5. **Ingestion pipelines** — Dagster + Scrapy/Tika/Tesseract for pulling
   filings and news on a schedule, instead of hand-written seed commands.
6. **Background jobs** — Celery + Valkey, once there's something worth
   running async.
7. **Real frontend** — React + Cytoscape.js once the single Django template
   page stops being enough (multi-company search/browse, comparisons).
8. **Auth** — Keycloak/OIDC, only needed once this stops being single-user.

None of this is scheduled — it's here so "add OpenSearch" doesn't get
proposed again without first checking if it's actually needed yet.

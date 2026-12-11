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
Sector --------- Company ------ MetricObservation (revenue/employees/market cap/...)
                    |  \
                    |   \
              RelationshipEdge (direction, type, product, verification_status,
                                 confidence_score, is_foreign, valid_from/to)
                    |
                 Evidence (source_type, title, publisher, url, published_date)
```

- `verification_status`: `verified` (direct primary evidence) · `corroborated`
  (multiple independent sources) · `inferred` (derived from indirect signals)
  · `possible` (weak signal, needs review). Every edge seeded in v1 is
  `verified`, each with at least one real source URL.
- `direction`: `upstream` (supplier) · `downstream` (customer) ·
  `logistics` (ports/rail/shipping) · `partner` (JV / technology tie-up).
- `valid_from` / `valid_to`: relationships are time-bound. Example: Tata
  Steel's and L&T's joint-venture stake in Dhamra Port Company Limited is
  modelled as valid 2011–2014, because Adani Ports bought both stakes in
  2014 — modelling it as a permanent fact would have been wrong.
- `is_foreign`: flags relationships that cross a border (e.g. Gladstone Port,
  Australia → Dhamra Port, India).
- Not every node is a legal company — captive mines, ports and a railway
  zone are modelled too (`company_type` includes `captive_facility`,
  `external_facility`, `government_body`), because they're real nodes in the
  upstream/downstream/logistics graph even though they aren't separately
  incorporated.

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

To re-run the seed after editing it (safe — upserts by name):

```powershell
docker compose exec backend python manage.py seed_tata_steel
```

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
    models.py         Company, Sector, RelationshipEdge, Evidence, MetricObservation
    admin.py           Curation UI
    serializers.py / views.py / urls.py    REST API (+ BFS network traversal)
    management/commands/seed_tata_steel.py  The actual sourced dataset
    templates/network/graph.html            Cytoscape.js graph view
    tests.py
docker-compose.yml   db + backend services
```

## Roadmap (not built yet, deliberately)

In rough order of "when it'd actually start mattering":

1. **Second company + real cross-company links** — e.g. add Tata Motors as
   its own focus company; some edges (Tata Steel → Tata Motors) already
   exist, so the graph should connect.
2. **Inference** — currently every edge is human-curated and `verified`.
   Adding `inferred`/`possible` edges (e.g. via NetworkX/scikit-learn
   candidate scoring, or spaCy extraction from filings) is the actual
   "undisclosed supplier" feature from the original brief, and needs the
   verified dataset as ground truth first.
3. **Sector classification depth** — replace the simple `Sector` rows with a
   proper NAICS/ISIC/NIC table + crosswalks, and model many-to-many secondary
   sectors per company.
4. **Search** — PostgreSQL full-text + `pg_trgm` first; OpenSearch only if/when
   document volume justifies it.
5. **Graph queries at scale** — Apache AGE (openCypher on Postgres) if/when
   recursive CTEs stop being fast enough.
6. **Ingestion pipelines** — Dagster + Scrapy/Tika/Tesseract for pulling
   filings and news on a schedule, instead of hand-written seed commands.
7. **Background jobs** — Celery + Valkey, once there's something worth
   running async (bulk re-scoring, scheduled refreshes).
8. **Real frontend** — React + Cytoscape.js (or similar) once the single
   Django template page stops being enough (multi-company search/browse,
   comparisons, saved views).
9. **Auth** — Keycloak/OIDC, only needed once this stops being single-user.

None of this is scheduled — it's here so "add OpenSearch" doesn't get
proposed again without first checking if it's actually needed yet.

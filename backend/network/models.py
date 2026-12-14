"""
Core data model for the business network (v1).

Every relationship is treated as a time-bound CLAIM backed by evidence,
not as an unqualified fact. That is the whole point of the project:
distinguish what is publicly verified from what is merely plausible.

    Company  ---- RelationshipEdge (from -> to) ---- Company
                         |
                      Evidence (1..n sources)

    Company ---- MetricObservation (revenue/employees/market cap/... over time)
    Company ---- Sector (many-to-many, via SectorMembership - a company can
                          genuinely operate in more than one, e.g. Hindalco
                          is a major producer in both Copper and Aluminium)
    Sector  ---- parent Sector (e.g. Metals -> Copper / Iron & Steel / Aluminium)
    Company ---- MarketCapCategory (SEBI/AMFI's large/mid/small-cap list, dated)
"""

from django.db import models


class Sector(models.Model):
    """An industry classification, e.g. ISIC Rev.4 2410 'Manufacture of basic
    iron and steel'. `parent` makes this a browsable hierarchy (Metals ->
    Copper / Iron & Steel / Aluminium) without a fixed depth - a sector with
    children is a browsing node; a sector with none is a leaf you can list
    companies for. Multiple companies can share a (leaf) sector - that's how
    the "peers" feature (CompanyDetailSerializer.get_peers) finds comparable
    companies.
    """

    name = models.CharField(max_length=200, unique=True)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children",
        help_text="e.g. 'Copper' and 'Iron & Steel Manufacturing' both have parent 'Metals'. "
        "Leave blank for a top-level sector.",
    )
    classification_system = models.CharField(
        max_length=50,
        default="ISIC Rev.4",
        help_text="e.g. ISIC Rev.4, NAICS 2022, NIC 2008",
    )
    code = models.CharField(max_length=20, blank=True)
    description = models.TextField(blank=True)
    # Note: companies sharing a Sector become each other's "peers" in
    # CompanyDetailSerializer.get_peers() - except any pair already linked
    # by an ownership RelationshipEdge (a subsidiary isn't a competitor).

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.classification_system} {self.code})".strip()


class Company(models.Model):
    """A node in the business network.

    Not every node is a legal company: captive mines, ports and rail
    corridors are modelled here too (as 'facility' / 'government_body'
    types) because they are real nodes in the upstream/downstream/logistics
    graph even though they are not independently incorporated.
    """

    COMPANY_TYPE_CHOICES = [
        ("public_listed", "Public Listed Company"),
        ("private", "Private Company"),
        ("state_owned", "State-Owned Enterprise"),
        ("subsidiary", "Subsidiary / Business Unit"),
        ("joint_venture", "Joint Venture"),
        ("captive_facility", "Captive Facility (mine/colliery owned by the focus company)"),
        ("external_facility", "External Facility (port/terminal operated by a third party)"),
        ("government_body", "Government Body / Public Infrastructure"),
        ("market_segment", "Aggregate Market Segment (not a single legal entity)"),
        ("trust", "Trust / Foundation"),
        ("other", "Other"),
    ]

    name = models.CharField(max_length=255)
    short_name = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)
    headquarters = models.CharField(max_length=255, blank=True)
    sectors = models.ManyToManyField(
        Sector, through="SectorMembership", related_name="companies", blank=True,
        help_text="A company can genuinely sit in more than one sector (Hindalco is a major "
        "producer in both Copper and Aluminium) - see SectorMembership for how much of its "
        "business each one represents, once that figure is actually sourced.",
    )
    company_type = models.CharField(max_length=30, choices=COMPANY_TYPE_CHOICES, default="other")

    ticker_bse = models.CharField("BSE code", max_length=20, blank=True)
    ticker_nse = models.CharField("NSE symbol", max_length=20, blank=True)
    isin = models.CharField("ISIN", max_length=20, blank=True)
    cin = models.CharField(
        "CIN", max_length=30, blank=True,
        help_text="Corporate Identification Number (India, via MCA) - free to verify at mca.gov.in",
    )
    lei = models.CharField(
        "LEI", max_length=20, blank=True,
        help_text="Legal Entity Identifier (GLEIF Global LEI Index, free/global) - lets this entity "
        "be cross-referenced against other LEI-tagged datasets later.",
    )

    website = models.URLField(blank=True, max_length=300)
    description = models.TextField(blank=True)

    is_focus_company = models.BooleanField(
        default=False,
        help_text="Marks the company the v1 graph view centers on (Tata Steel).",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Companies"

    def __str__(self):
        return self.name

    @property
    def sector_names(self):
        """Comma-joined sector names, for places (templates, admin list
        columns) that just want something to print - use `.sectors.all()`
        directly wherever the distinction between sectors actually matters.
        """
        return ", ".join(s.name for s in self.sectors.all())

    @property
    def is_listed(self):
        """Whether a cap-tier classification could even exist for this
        company - deliberately NOT based on company_type, because several
        state_owned enterprises here (NMDC, SAIL, NALCO, Hindustan Copper)
        are also independently listed, so "state-owned" doesn't mean
        "unlisted". An actual exchange ticker is the honest signal.

        Used to tell apart two different reasons a company might show no
        market-cap category, which deserve different wording in the UI:
        not is_listed -> "not applicable" (a mine/port/subsidiary/foreign
        private firm/aggregate segment structurally can't have one);
        is_listed but no MarketCapCategory row yet -> "not yet classified"
        (a real gap in what's been researched, not a structural one).
        """
        return bool(self.ticker_bse or self.ticker_nse)


class SectorMembership(models.Model):
    """One company's membership in one sector - an explicit through-model
    rather than a bare many-to-many, specifically so a company that
    genuinely operates in more than one sector can be tagged in both,
    equally, and a revenue/output split between them can be added later
    (`revenue_contribution_percent`) without a second migration once that
    figure is actually sourced - e.g. Hindalco's segment-reporting split
    between its Aluminium and Copper businesses.
    """

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="sector_memberships")
    sector = models.ForeignKey(Sector, on_delete=models.CASCADE, related_name="sector_memberships")
    revenue_contribution_percent = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        help_text="% of this company's revenue/output from this sector's business line, where "
        "publicly disclosed (e.g. segment reporting). Leave blank rather than estimate.",
    )
    notes = models.TextField(blank=True)
    source_url = models.URLField(max_length=500, blank=True)

    class Meta:
        ordering = ["company__name", "sector__name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "sector"], name="unique_company_sector"),
        ]
        verbose_name_plural = "Sector memberships"

    def __str__(self):
        pct = f" ({self.revenue_contribution_percent}%)" if self.revenue_contribution_percent is not None else ""
        return f"{self.company} - {self.sector}{pct}"


class MarketCapCategory(models.Model):
    """SEBI's large/mid/small-cap classification (in force since a October
    2017 circular, republished by AMFI roughly every 6 months) is a RANK
    among *every* listed company - top 100 by 6-month average market cap is
    Large Cap, 101st-250th is Mid Cap, 251st onward is Small Cap - not a
    rupee threshold this project could compute on its own from the handful
    of companies it tracks. So this records the actual *published*
    classification for one company as of one list, with its own citation,
    the same pattern as CreditRating (and for the same reason: the list is
    re-issued periodically, and a company moving tiers is itself a real,
    dated fact worth keeping rather than overwriting).

    Only applies to listed public companies - leave unset for facilities,
    subsidiaries, foreign private entities, and aggregate market segments.
    """

    CATEGORY_CHOICES = [
        ("large_cap", "Large Cap (top 100 by market cap)"),
        ("mid_cap", "Mid Cap (ranked 101st-250th)"),
        ("small_cap", "Small Cap (ranked 251st onward)"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="market_cap_categories")
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    rank = models.PositiveIntegerField(null=True, blank=True, help_text="Exact rank in the list, if stated.")
    effective_date = models.DateField(
        null=True, blank=True,
        help_text="Start date of the AMFI list period this classification is from (republished "
        "roughly twice a year).",
    )
    source_name = models.CharField(max_length=255, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-effective_date"]
        verbose_name_plural = "Market cap categories"

    def __str__(self):
        return f"{self.company} - {self.get_category_display()} (as of {self.effective_date or 'n/a'})"


class MetricObservation(models.Model):
    """'Size' is not one number. Each observation is one metric, for one
    period, from one source - so revenue/employees/capacity/market cap can
    each evolve independently and keep their own citation.
    """

    METRIC_TYPE_CHOICES = [
        ("revenue", "Revenue"),
        ("ebitda", "EBITDA"),
        ("net_profit", "Net Profit / PAT"),
        ("net_worth", "Net Worth"),
        ("net_debt", "Net Debt"),
        ("employees", "Employees"),
        ("market_cap", "Market Capitalization"),
        ("production_volume", "Production Volume"),
        ("production_capacity", "Production Capacity"),
        ("other", "Other"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="metrics")
    metric_type = models.CharField(max_length=30, choices=METRIC_TYPE_CHOICES)
    segment = models.CharField(
        max_length=100, blank=True,
        help_text="e.g. 'Standalone', 'Consolidated', 'Consolidated: India', "
        "'Consolidated: Netherlands' - the reporting basis/segment this figure is for.",
    )
    value = models.DecimalField(max_digits=20, decimal_places=2, help_text="Can be negative (e.g. an EBITDA loss).")
    unit = models.CharField(max_length=50, help_text="e.g. 'INR crore', 'EUR million', 'count', 'million tonnes'")
    period_label = models.CharField(max_length=50, blank=True, help_text="e.g. 'FY2024-25', 'H1 FY2025-26'")
    observed_date = models.DateField(null=True, blank=True)
    source_name = models.CharField(max_length=255, blank=True)
    source_url = models.URLField(blank=True, max_length=400)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-observed_date"]

    def __str__(self):
        return f"{self.company.short_name or self.company.name} - {self.get_metric_type_display()}: {self.value} {self.unit}"


class CreditRating(models.Model):
    """A dated rating action from one agency. Kept separate from
    MetricObservation because a rating grade ('AA+', 'Baa2') is ordinal/
    categorical, not numeric - but the intent is the same: one observation,
    one period, one source, so the rating history (and agencies disagreeing
    with each other) stays visible instead of collapsing to one number.
    """

    AGENCY_CHOICES = [
        ("crisil", "CRISIL Ratings"),
        ("icra", "ICRA"),
        ("care", "CARE Ratings"),
        ("india_ratings", "India Ratings (Fitch Group)"),
        ("moodys", "Moody's Ratings"),
        ("sp_global", "S&P Global Ratings"),
        ("fitch", "Fitch Ratings"),
        ("other", "Other"),
    ]
    OUTLOOK_CHOICES = [
        ("stable", "Stable"),
        ("positive", "Positive"),
        ("negative", "Negative"),
        ("rating_watch", "Rating Watch"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="credit_ratings")
    agency = models.CharField(max_length=30, choices=AGENCY_CHOICES)
    rating_type = models.CharField(
        max_length=150, blank=True,
        help_text="e.g. 'Long-term bank facilities', 'Issuer rating', 'Debt instrument rating'",
    )
    grade = models.CharField(max_length=20, help_text="e.g. 'AA+', 'Baa2', 'AAA', 'A1+'")
    outlook = models.CharField(max_length=20, blank=True, choices=OUTLOOK_CHOICES)
    rating_date = models.DateField(null=True, blank=True)
    previous_grade = models.CharField(max_length=20, blank=True)
    previous_outlook = models.CharField(max_length=20, blank=True)
    rationale_excerpt = models.TextField(blank=True)
    source_name = models.CharField(max_length=255, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-rating_date"]

    def __str__(self):
        return f"{self.company} - {self.get_agency_display()} {self.grade} ({self.outlook or 'n/a'})"


class RelationshipEdge(models.Model):
    """One directed, evidence-backed claim between two nodes.

    `direction` describes the role of this edge in the value chain
    (relative to the flow of goods/services/money), independent of which
    node happens to be the current graph focus - this lets multi-hop edges
    (e.g. an overseas port feeding a domestic port) carry a sensible label
    on their own.
    """

    DIRECTION_CHOICES = [
        ("upstream", "Upstream (Supplier)"),
        ("downstream", "Downstream (Customer)"),
        ("logistics", "Logistics / Infrastructure"),
        ("partner", "Partner / Joint Venture / Technology Tie-up"),
        ("ownership", "Ownership / Shareholding"),
    ]

    VERIFICATION_CHOICES = [
        ("verified", "Verified - direct primary evidence"),
        ("corroborated", "Corroborated - multiple independent sources"),
        ("inferred", "Inferred - derived from indirect signals"),
        ("possible", "Possible - weak signal, needs analyst review"),
    ]

    from_company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="outgoing_edges")
    to_company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="incoming_edges")

    direction = models.CharField(max_length=20, choices=DIRECTION_CHOICES)
    relationship_type = models.CharField(
        max_length=50,
        help_text="e.g. raw_material_supplier, finished_goods_customer, port_logistics_provider, "
        "joint_venture_partner, technology_partner, end_market_segment",
    )
    product_or_material = models.CharField(max_length=255, blank=True)
    geography = models.CharField(max_length=255, blank=True, help_text="e.g. 'Queensland, Australia -> Odisha, India'")

    verification_status = models.CharField(max_length=20, choices=VERIFICATION_CHOICES, default="verified")
    confidence_score = models.PositiveSmallIntegerField(default=100, help_text="0-100")
    is_foreign = models.BooleanField(default=False, help_text="Crosses an international border")
    stake_percent = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        help_text="For direction=ownership: from_company's % stake in to_company. Leave blank when "
        "not precisely disclosed rather than guessing.",
    )
    quantity_value = models.DecimalField(
        max_digits=18, decimal_places=3, null=True, blank=True,
        help_text="The 'how much' for non-ownership edges: a volume, a rupee value, or a % share - "
        "whatever the source actually discloses. Pair with quantity_unit to say what it means. "
        "Leave blank rather than estimate a figure the source doesn't give.",
    )
    quantity_unit = models.CharField(
        max_length=200, blank=True,
        help_text="e.g. '% of India-operations coal requirement', 'million tonnes/year actual "
        "output', 'metric tons (single voyage)', '% of turnover (RPT disclosure)'",
    )
    quantity_period = models.CharField(
        max_length=50, blank=True,
        help_text="When quantity_value was measured, e.g. 'FY2024-25', '2014', 'single voyage, Jul 2023' "
        "- may be narrower than valid_from/valid_to, which cover the whole relationship.",
    )

    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True, help_text="Leave blank if still ongoing")

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["direction", "from_company__name"]

    def __str__(self):
        return f"{self.from_company} -> {self.to_company} ({self.relationship_type})"


class Evidence(models.Model):
    """One citable source backing a RelationshipEdge. An edge can have
    several; the more independent sources, the stronger the claim.
    """

    SOURCE_TYPE_CHOICES = [
        ("company_filing", "Company Filing / Annual Report"),
        ("press_release", "Company Press Release"),
        ("news_article", "News Article"),
        ("industry_report", "Industry / Trade Body Report"),
        ("government_record", "Government / Regulatory Record"),
        ("other", "Other"),
    ]

    edge = models.ForeignKey(RelationshipEdge, on_delete=models.CASCADE, related_name="evidence_items")
    source_type = models.CharField(max_length=30, choices=SOURCE_TYPE_CHOICES)
    title = models.CharField(max_length=500)
    publisher = models.CharField(max_length=255, blank=True)
    url = models.URLField(max_length=500)
    published_date = models.DateField(null=True, blank=True)
    excerpt = models.TextField(blank=True)
    retrieved_date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ["-published_date"]
        verbose_name_plural = "Evidence"

    def __str__(self):
        return self.title


class Person(models.Model):
    """A real individual (director/KMP), kept separate from Company so the
    same person can hold roles at several companies at once - that overlap
    is exactly what makes board-interlock analysis possible: if two
    companies in this network share a current director, that's a real,
    citable governance link even when no RelationshipEdge exists between
    them.
    """

    name = models.CharField(max_length=255)
    din = models.CharField(
        "DIN", max_length=20, blank=True,
        help_text="Director Identification Number (India, via MCA), where known.",
    )
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "People"

    def __str__(self):
        return self.name


class BoardRole(models.Model):
    """One person's role at one company, with its own tenure and citation."""

    ROLE_CHOICES = [
        ("chairman", "Chairman"),
        ("md_ceo", "Managing Director & CEO"),
        ("managing_director", "Managing Director"),
        ("ceo", "CEO"),
        ("cfo", "CFO"),
        ("executive_director", "Executive Director"),
        ("independent_director", "Independent Director"),
        ("non_executive_director", "Non-Executive Director"),
        ("company_secretary", "Company Secretary"),
        ("other", "Other"),
    ]

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="roles")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="board_roles")
    role = models.CharField(max_length=30, choices=ROLE_CHOICES)
    title_text = models.CharField(
        max_length=255, blank=True, help_text="Exact title if it differs from the role label, "
        "e.g. 'Executive Director & Chief Financial Officer'.",
    )
    is_current = models.BooleanField(default=True)
    appointed_date = models.DateField(null=True, blank=True)
    ceased_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    source_name = models.CharField(max_length=255, blank=True)
    source_url = models.URLField(blank=True, max_length=400)

    class Meta:
        ordering = ["company__name", "-is_current", "role"]

    def __str__(self):
        return f"{self.person} - {self.title_text or self.get_role_display()} @ {self.company}"

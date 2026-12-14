from django.test import TestCase
from django.urls import reverse

from .models import BoardRole, Company, CreditRating, Evidence, Person, RelationshipEdge, Sector


class NetworkApiTests(TestCase):
    def setUp(self):
        self.focus = Company.objects.create(name="Focus Co", short_name="Focus", is_focus_company=True)
        self.supplier = Company.objects.create(name="Supplier Co", company_type="captive_facility")
        self.customer = Company.objects.create(name="Customer Co", company_type="public_listed")
        # Two hops away: Upstream Origin -> Supplier -> Focus
        self.upstream_origin = Company.objects.create(name="Upstream Origin", company_type="external_facility")

        self.edge_supplier = RelationshipEdge.objects.create(
            from_company=self.supplier, to_company=self.focus, direction="upstream",
            relationship_type="raw_material_supplier", verification_status="verified", confidence_score=100,
        )
        Evidence.objects.create(
            edge=self.edge_supplier, source_type="news_article", title="Example source",
            publisher="Example Publisher", url="https://example.com/source",
        )
        RelationshipEdge.objects.create(
            from_company=self.focus, to_company=self.customer, direction="downstream",
            relationship_type="finished_goods_customer", verification_status="verified", confidence_score=90,
        )
        RelationshipEdge.objects.create(
            from_company=self.upstream_origin, to_company=self.supplier, direction="logistics",
            relationship_type="raw_material_shipping_route", verification_status="verified",
            confidence_score=80, is_foreign=True,
        )

    def test_network_endpoint_one_hop(self):
        resp = self.client.get(f"/api/companies/{self.focus.id}/network/?hops=1")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        node_ids = {n["id"] for n in data["nodes"]}
        self.assertIn(self.focus.id, node_ids)
        self.assertIn(self.supplier.id, node_ids)
        self.assertIn(self.customer.id, node_ids)
        self.assertNotIn(self.upstream_origin.id, node_ids)  # 2 hops away, excluded at hops=1
        self.assertEqual(len(data["edges"]), 2)

    def test_network_endpoint_two_hops_includes_foreign_logistics_chain(self):
        resp = self.client.get(f"/api/companies/{self.focus.id}/network/?hops=2")
        data = resp.json()
        node_ids = {n["id"] for n in data["nodes"]}
        self.assertIn(self.upstream_origin.id, node_ids)
        foreign_edges = [e for e in data["edges"] if e["is_foreign"]]
        self.assertEqual(len(foreign_edges), 1)

    def test_edge_evidence_is_included(self):
        resp = self.client.get(f"/api/companies/{self.focus.id}/network/?hops=1")
        data = resp.json()
        edge = next(e for e in data["edges"] if e["id"] == self.edge_supplier.id)
        self.assertEqual(len(edge["evidence_items"]), 1)
        self.assertEqual(edge["evidence_items"][0]["url"], "https://example.com/source")

    def test_company_list_endpoint(self):
        resp = self.client.get("/api/companies/")
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(len(resp.json()), 4)

    def test_supply_chain_edge_carries_quantity(self):
        self.edge_supplier.quantity_value = "9.5"
        self.edge_supplier.quantity_unit = "million tonnes/year"
        self.edge_supplier.quantity_period = "FY2024-25"
        self.edge_supplier.save()
        resp = self.client.get(f"/api/companies/{self.focus.id}/network/?hops=1")
        data = resp.json()
        found = next(e for e in data["edges"] if e["id"] == self.edge_supplier.id)
        self.assertEqual(str(found["quantity_value"]), "9.500")
        self.assertEqual(found["quantity_unit"], "million tonnes/year")

    def test_ownership_edge_carries_stake_percent(self):
        parent = Company.objects.create(name="Parent Co", company_type="private")
        edge = RelationshipEdge.objects.create(
            from_company=parent, to_company=self.focus, direction="ownership",
            relationship_type="promoter_shareholder", verification_status="verified",
            confidence_score=90, stake_percent="33.19",
        )
        resp = self.client.get(f"/api/companies/{self.focus.id}/network/?hops=1")
        data = resp.json()
        found = next(e for e in data["edges"] if e["id"] == edge.id)
        self.assertEqual(found["direction"], "ownership")
        self.assertEqual(str(found["stake_percent"]), "33.19")


class PeerComparisonTests(TestCase):
    def setUp(self):
        self.sector = Sector.objects.create(name="Iron & Steel Manufacturing", code="2410")
        self.tata_steel = Company.objects.create(name="Tata Steel Limited")
        self.tata_steel.sectors.set([self.sector])
        self.competitor = Company.objects.create(name="JSW Steel Limited")
        self.competitor.sectors.set([self.sector])
        self.subsidiary = Company.objects.create(name="Tata Steel UK Limited")
        self.subsidiary.sectors.set([self.sector])
        RelationshipEdge.objects.create(
            from_company=self.tata_steel, to_company=self.subsidiary, direction="ownership",
            relationship_type="parent_of", verification_status="verified", confidence_score=90,
        )

    def test_peers_excludes_own_subsidiary_but_includes_competitor(self):
        resp = self.client.get(f"/api/companies/{self.tata_steel.id}/")
        peer_names = {p["name"] for p in resp.json()["peers"]}
        self.assertIn("JSW Steel Limited", peer_names)
        self.assertNotIn("Tata Steel UK Limited", peer_names)

    def test_company_with_no_sector_has_no_peers(self):
        lone = Company.objects.create(name="No Sector Co")
        resp = self.client.get(f"/api/companies/{lone.id}/")
        self.assertEqual(resp.json()["peers"], [])


class BoardInterlockTests(TestCase):
    """The actual point of the Person/BoardRole model: two companies with no
    RelationshipEdge between them should still show up as linked when they
    share a current director.
    """

    def setUp(self):
        self.company_a = Company.objects.create(name="Company A")
        self.company_b = Company.objects.create(name="Company B")
        self.person = Person.objects.create(name="Jane Doe")
        self.role_a = BoardRole.objects.create(
            person=self.person, company=self.company_a, role="chairman", is_current=True,
        )
        self.role_b = BoardRole.objects.create(
            person=self.person, company=self.company_b, role="chairman", is_current=True,
        )

    def test_company_detail_surfaces_interlock_with_unconnected_company(self):
        resp = self.client.get(f"/api/companies/{self.company_a.id}/")
        self.assertEqual(resp.status_code, 200)
        roles = resp.json()["board_roles"]
        self.assertEqual(len(roles), 1)
        also_at = roles[0]["also_serves_at"]
        self.assertEqual(len(also_at), 1)
        self.assertEqual(also_at[0]["company_name"], "Company B")

    def test_ceased_role_is_not_counted_as_interlock(self):
        self.role_b.is_current = False
        self.role_b.save()
        resp = self.client.get(f"/api/companies/{self.company_a.id}/")
        roles = resp.json()["board_roles"]
        current_roles = [r for r in roles if r["is_current"]]
        self.assertEqual(len(current_roles[0]["also_serves_at"]), 0)


class CreditRatingTests(TestCase):
    def test_multiple_agencies_can_disagree_on_the_same_company(self):
        company = Company.objects.create(name="Rated Co")
        CreditRating.objects.create(
            company=company, agency="care", rating_type="Long-term bank facilities",
            grade="AA+", outlook="stable", previous_grade="AA", previous_outlook="negative",
        )
        CreditRating.objects.create(
            company=company, agency="sp_global", rating_type="Issuer credit rating",
            grade="BBB", outlook="stable",
        )
        resp = self.client.get(f"/api/companies/{company.id}/")
        self.assertEqual(resp.status_code, 200)
        ratings = resp.json()["credit_ratings"]
        self.assertEqual(len(ratings), 2)
        grades = {r["agency"]: r["grade"] for r in ratings}
        self.assertEqual(grades, {"care": "AA+", "sp_global": "BBB"})
        care_rating = next(r for r in ratings if r["agency"] == "care")
        self.assertEqual(care_rating["previous_grade"], "AA")

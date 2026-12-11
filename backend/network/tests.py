from django.test import TestCase
from django.urls import reverse

from .models import Company, Evidence, RelationshipEdge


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

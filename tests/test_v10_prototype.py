"""Unit tests for the LapIntel V10 autonomous agent prototype."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import v10_agent_prototype as v10


class V10AgentPrototypeTests(unittest.TestCase):
    def test_evaluate_laptop_deal_eligible_deal(self):
        raw = v10.evaluate_laptop_deal_v10(
            store="Globaldata",
            sku_or_mpn="83DH003KPG",
            brand="Lenovo",
            model_name="Legion Slim 5 16AHP9",
            listed_price_eur=1249.0,
            gpu_model="RTX 4070",
            ram_gb=32,
            storage_gb=1000,
            promo_discount_eur=50.0,
            gpu_tgp_watts=140,
            display_nits=350,
            color_gamut_srgb_pct=100,
            battery_wh=80.0,
            weight_kg=2.3,
            os_status="none_or_freedos",
            keyboard_layout="PT",
            is_new_condition=True,
            in_stock_confirmed=True,
            historical_bonus_pts=4.0,
        )
        data = json.loads(raw)
        self.assertTrue(data["eligible"])
        self.assertIsNone(data["ineligibility_reason"])
        self.assertEqual(data["effective_price_eur"], 1309.0)  # (1249 - 50) + 110 surcharge
        self.assertEqual(data["os_install_surcharge_eur"], 110.0)
        self.assertGreaterEqual(data["value_score"], 115.0)
        self.assertIn(data["tier"], {"Diamante", "Ouro"})

    def test_evaluate_laptop_deal_rejects_spanish_keyboard(self):
        raw = v10.evaluate_laptop_deal_v10(
            store="TestStore",
            sku_or_mpn="SKU-ES",
            brand="ASUS",
            model_name="TUF Gaming",
            listed_price_eur=1199.0,
            gpu_model="RTX 4060",
            ram_gb=16,
            storage_gb=512,
            keyboard_layout="ES",
            is_new_condition=True,
            in_stock_confirmed=True,
        )
        data = json.loads(raw)
        self.assertFalse(data["eligible"])
        self.assertIn("Teclado espanhol", data["ineligibility_reason"])

    def test_evaluate_laptop_deal_rejects_refurbished(self):
        raw = v10.evaluate_laptop_deal_v10(
            store="TestStore",
            sku_or_mpn="SKU-REFURB",
            brand="Lenovo",
            model_name="IdeaPad",
            listed_price_eur=800.0,
            gpu_model="RTX 4050",
            ram_gb=16,
            storage_gb=512,
            is_new_condition=False,
            in_stock_confirmed=True,
        )
        data = json.loads(raw)
        self.assertFalse(data["eligible"])
        self.assertIn("recondicionado", data["ineligibility_reason"])

    def test_evaluate_laptop_deal_rejects_out_of_stock(self):
        raw = v10.evaluate_laptop_deal_v10(
            store="TestStore",
            sku_or_mpn="SKU-OOS",
            brand="HP",
            model_name="Victus",
            listed_price_eur=999.0,
            gpu_model="RTX 4060",
            ram_gb=16,
            storage_gb=512,
            is_new_condition=True,
            in_stock_confirmed=False,
        )
        data = json.loads(raw)
        self.assertFalse(data["eligible"])
        self.assertIn("Sem stock", data["ineligibility_reason"])

    def test_evaluate_laptop_deal_rejects_budget_exceeded(self):
        raw = v10.evaluate_laptop_deal_v10(
            store="TestStore",
            sku_or_mpn="SKU-EXPENSIVE",
            brand="ASUS",
            model_name="ROG Strix",
            listed_price_eur=1700.0,
            gpu_model="RTX 4080",
            ram_gb=32,
            storage_gb=1000,
            is_new_condition=True,
            in_stock_confirmed=True,
        )
        data = json.loads(raw)
        self.assertFalse(data["eligible"])
        self.assertIn("excede o máximo", data["ineligibility_reason"])

    def test_dry_run_demo_executes_cleanly(self):
        result = v10.run_dry_run_demo()
        self.assertTrue(result["eligible"])
        self.assertGreaterEqual(result["value_score"], 115.0)
        self.assertEqual(result["effective_price_eur"], 1309.0)
        self.assertIn("spec", result)
        self.assertEqual(result["spec"]["brand"], "Lenovo")

    def test_v10_to_canonical_contracts_integration(self):
        result = v10.run_dry_run_demo()
        canonical_decision = v10.to_canonical_decision(result)
        self.assertTrue(canonical_decision.eligible)
        self.assertEqual(canonical_decision.status, "ACEITE")
        self.assertEqual(canonical_decision.installation_cost_eur, 110.0)
        self.assertEqual(canonical_decision.purchase_total_eur, 1309.0)
        self.assertEqual(canonical_decision.loja, "Globaldata")

        canonical_spec = v10.to_canonical_spec(result["spec"])
        self.assertEqual(canonical_spec.marca, "Lenovo")
        self.assertEqual(canonical_spec.tgp_w, 140)
        self.assertEqual(canonical_spec.os_status, "none")
        self.assertEqual(canonical_spec.keyboard_layout, "pt")
        self.assertFalse(canonical_decision.artificial_discount)
        self.assertEqual(canonical_decision.promotion_authenticity, "GENUINE_DISCOUNT")
        self.assertEqual(canonical_decision.cross_store_competitiveness, "MARKET_LEADER")
        self.assertEqual(canonical_decision.cross_store_best_store, "Globaldata")
        self.assertEqual(canonical_decision.cross_store_best_price, 1199.0)

    def test_evaluate_laptop_deal_blocks_history_bonus_on_artificial_discount_and_tracks_peers(self):
        base_kwargs = dict(
            store="Globaldata",
            sku_or_mpn="83DH003KPG",
            brand="Lenovo",
            model_name="Legion Slim 5 16AHP9",
            listed_price_eur=1249.0,
            promo_discount_eur=50.0,
            gpu_model="RTX 4070",
            gpu_tgp_watts=140,
            ram_gb=32,
            storage_gb=1000,
            os_status="included",
            is_new_condition=True,
            in_stock_confirmed=True,
            historical_bonus_pts=4.0,
            peer_best_store="PCDIGA",
            peer_best_price_eur=1120.0,
        )
        genuine = json.loads(v10.evaluate_laptop_deal_v10(**base_kwargs, artificial_discount=False))
        fake = json.loads(v10.evaluate_laptop_deal_v10(**base_kwargs, artificial_discount=True))

        self.assertEqual(genuine["promotion_authenticity"], "GENUINE_DISCOUNT")
        self.assertFalse(genuine["artificial_discount"])
        self.assertEqual(fake["promotion_authenticity"], "ARTIFICIAL_DISCOUNT")
        self.assertTrue(fake["artificial_discount"])
        self.assertAlmostEqual(genuine["value_score"] - fake["value_score"], 4.0, places=2)
        self.assertEqual(fake["cross_store_best_store"], "PCDIGA")
        self.assertEqual(fake["cross_store_best_price"], 1120.0)
        self.assertEqual(fake["cross_store_competitiveness"], "UNCOMPETITIVE_VS_PEERS")

        canonical = v10.to_canonical_decision(
            {
                **fake,
                "spec": {
                    "store": "Globaldata",
                    "sku_or_mpn": "83DH003KPG",
                    "brand": "Lenovo",
                    "model_name": "Legion Slim 5 16AHP9",
                    "listed_price_eur": 1249.0,
                },
            }
        )
        self.assertTrue(canonical.artificial_discount)
        self.assertEqual(canonical.promotion_authenticity, "ARTIFICIAL_DISCOUNT")
        self.assertEqual(canonical.cross_store_best_store, "PCDIGA")
        self.assertEqual(canonical.cross_store_best_price, 1120.0)
        self.assertEqual(canonical.cross_store_competitiveness, "UNCOMPETITIVE_VS_PEERS")

    def test_fast_html_visible_title_and_text_strips_scripts(self):
        src_dir = Path(__file__).resolve().parents[1] / "src"
        if str(src_dir) not in sys.path:
            sys.path.insert(0, str(src_dir))
        import fast_html

        sample_html = (
            "<html><head><title>  Just a   moment... </title>"
            "<style>.hidden{display:none}</style>"
            "<script>var challenge = 'captcha_script';</script></head>"
            "<body><noscript>Enable JS</noscript>"
            "<main><h1>Checking your browser</h1><p>Laptop Store PT</p></main>"
            "</body></html>"
        )
        title, visible = fast_html.visible_title_and_text(sample_html)
        self.assertEqual(title, "Just a moment...")
        self.assertIn("Checking your browser", visible)
        self.assertIn("Laptop Store PT", visible)
        self.assertNotIn("captcha_script", visible)
        self.assertNotIn("display:none", visible)
        self.assertNotIn("Enable JS", visible)
        self.assertEqual(fast_html.visible_title_and_text(""), ("", ""))

        orig_flag = fast_html.HAS_SELECTOLAX
        try:
            fast_html.HAS_SELECTOLAX = False
            bs_title, bs_visible = fast_html.visible_title_and_text(sample_html)
            self.assertEqual(bs_title, "Just a moment...")
            self.assertIn("Checking your browser", bs_visible)
            self.assertNotIn("captcha_script", bs_visible)
        finally:
            fast_html.HAS_SELECTOLAX = orig_flag


if __name__ == "__main__":
    unittest.main()

"""Regression tests for Clickfiel category recovery and Shopify URL canonicalization."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

import scraper
import tracker


class ClickfielAndShopifyCanonicalTests(unittest.TestCase):
    def test_shopify_collection_url_is_canonicalized(self):
        url_a = "https://www.uptechbox.com/collections/computadores-portateis/products/lenovo-loq-15"
        url_b = "https://www.uptechbox.com/collections/natal-com-a-lenovo/products/lenovo-loq-15?variant=123"
        url_c = "https://www.globaldata.pt/computadores/portatil-asus-tuf-a16"
        self.assertEqual(
            scraper.canonical_product_url(url_a),
            "https://www.uptechbox.com/products/lenovo-loq-15",
        )
        self.assertEqual(
            scraper.canonical_product_url(url_b),
            "https://www.uptechbox.com/products/lenovo-loq-15?variant=123",
        )
        self.assertEqual(scraper.canonical_product_url(url_c), url_c)

    def test_discover_category_deduplicates_shopify_collection_urls(self):
        html = """
        <article>
          <a href="/collections/gaming/products/lenovo-loq-15">Portatil Lenovo LOQ 15 RTX 5060</a>
          <span class="price">1299,00 €</span>
        </article>
        <article>
          <a href="/collections/natal/products/lenovo-loq-15">Portatil Lenovo LOQ 15 RTX 5060</a>
          <span class="price">1299,00 €</span>
        </article>
        """
        cat = {
            "loja": "UPTECHBOX",
            "url": "https://www.uptechbox.com/collections/computadores-portateis",
            "product_path_hints": ["/products/"],
        }
        items = scraper.discover_category(html, cat, 20)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://www.uptechbox.com/products/lenovo-loq-15")

    def test_merge_candidate_deduplicates_shopify_collection_urls(self):
        target: dict[str, dict] = {}
        first = {
            "loja": "UPTECHBOX",
            "titulo": "Portatil Lenovo LOQ 15",
            "preco": 1299.0,
            "url": "https://www.uptechbox.com/collections/computadores-portateis/products/lenovo-loq-15",
        }
        second = {
            "loja": "UPTECHBOX",
            "titulo": "Portatil Lenovo LOQ 15",
            "preco": 1299.0,
            "url": "https://www.uptechbox.com/collections/portateis-gaming/products/lenovo-loq-15",
            "stock": True,
        }
        self.assertTrue(tracker._merge_candidate(target, first, "categoria"))
        self.assertFalse(tracker._merge_candidate(target, second, "promocao"))
        self.assertEqual(len(target), 1)
        canonical = "https://www.uptechbox.com/products/lenovo-loq-15"
        self.assertIn(canonical, target)
        self.assertTrue(target[canonical]["stock"])
        self.assertEqual(target[canonical]["discovery_sources"], ["categoria", "promocao"])

    def test_clickfiel_config_uses_new_category_and_excludes_refurbished(self):
        cfg = json.loads((Path(__file__).resolve().parents[1] / "config" / "config.json").read_text(encoding="utf-8"))
        cf = next(c for c in cfg["category_urls"] if c["loja"] == "Clickfiel")
        self.assertEqual(cf["url"], "https://www.clickfiel.pt/categorias/computadores/portateis/portateis")
        self.assertIn("?pagina={page}", cf["pagination_template"])
        self.assertGreaterEqual(cf["max_category_pages"], 6)
        self.assertTrue(
            scraper.product_path_ok(
                "https://www.clickfiel.pt/categorias/computadores/portateis/portateis/Portatil-ASUS-Vivobook-15-90NB17I1-M00HN0-4711636620833",
                cf["product_path_hints"],
            )
        )
        self.assertFalse(
            scraper.product_path_ok(
                "https://www.clickfiel.pt/categorias/computadores/portateis/portateis-recondicionados/Portatil-Lenovo-123",
                cf["product_path_hints"],
            )
        )

    def test_profile_order_returns_three_tried_profiles_when_no_fresh_remain(self):
        original_learning = tracker.LEARNING
        try:
            tracker.LEARNING = {
                "stores": {
                    "TEST_STORE": {
                        "attempts": 100,
                        "successes": 80,
                        "blocks": 20,
                        "profiles": {
                            p: {"attempts": 10, "successes": 10 - i, "blocks": i, "errors": 0}
                            for i, p in enumerate(tracker.PROFILES)
                        },
                        "contexts": {},
                        "methods": {},
                    }
                }
            }
            order = tracker.profile_order("TEST_STORE", "category")
            self.assertEqual(len(order), 3)
            self.assertEqual(order, tracker.PROFILES[:3])
        finally:
            tracker.LEARNING = original_learning

    def test_ssr_next_candidates_extracts_pcdiga_payload_with_escaped_quote(self):
        html = (
            '<script>self.__next_f.push([1,"{\\"title\\":\\"Portátil Lenovo LOQ 15 15.6\\\\\\" Grey\\",'
            '\\"partnumber\\":\\"83JG00H8PG\\",\\"sku\\":\\"P087833\\",\\"id\\":\\"abc\\",'
            '\\"ean\\":\\"199276826220\\",\\"stock_status\\":\\"IN_STOCK\\",'
            '\\"url_key\\":\\"/computadores-e-software/computadores-laptop/computadores-portateis/'
            'portatil-lenovo-loq-15-83jg00h8pg-199276826220\\",\\"price\\":1399}"])</script>'
        )
        cat = {
            "loja": "PCDiga",
            "url": "https://www.pcdiga.com/computadores/portateis",
            "product_path_hints": ["/portatil-lenovo-"],
        }
        items = scraper.discover_category(html, cat, 10)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["preco"], 1399.0)
        self.assertTrue(items[0]["stock"])
        self.assertEqual(items[0]["ean"], "199276826220")
        self.assertEqual(items[0]["mpn"], "83JG00H8PG")
        self.assertIn('15.6"', items[0]["titulo"])


if __name__ == "__main__":
    unittest.main()

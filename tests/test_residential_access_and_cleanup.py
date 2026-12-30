from __future__ import annotations

import os
import threading
import types
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

import manufacturer_source_guard
import scraper
import sitemap_strategy_epoch_guard
import tracker


class CleanupAndResidentialAccessTests(unittest.TestCase):
    def test_prune_auto_learning_keys_removes_hash_leaks_and_keeps_fixed_bucket(self):
        data = {
            "schema_version": 2,
            "stores": {
                "Novo Atalho": {
                    "methods": {
                        "category": 5,
                        "category_variant:auto_deadbeef": 3,
                        "category_variant:auto_promo": 4,
                    },
                    "contexts": {
                        "category_variant:auto_12345678": {"chrome131": {"attempts": 1}},
                        "category_variant:auto_promo": {"chrome131": {"attempts": 2}},
                    },
                    "discovery": {
                        "segment:auto_abcdef01": {"attempts": 1},
                        "segment:auto_promo": {"attempts": 2},
                        "category": {"attempts": 5},
                    },
                }
            },
        }
        pruned = tracker._prune_auto_learning_keys(data)
        store = pruned["stores"]["Novo Atalho"]
        self.assertEqual(set(store["methods"]), {"category", "category_variant:auto_promo"})
        self.assertEqual(set(store["contexts"]), {"category_variant:auto_promo"})
        self.assertEqual(set(store["discovery"]), {"segment:auto_promo", "category"})

    def test_sanitize_persisted_specs_strips_private_keys_and_truncates_evidence(self):
        raw = {
            "cpu_modelo": "ryzen 7 260",
            "_purchase_item": {"url": "https://example.test/p"},
            "evidencias": {"storage": "x" * 500, "ram": "16GB DDR5"},
        }
        cleaned = tracker._sanitize_persisted_specs(raw)
        self.assertIn("_purchase_item", raw)
        self.assertNotIn("_purchase_item", cleaned)
        self.assertEqual(len(cleaned["evidencias"]["storage"]), 240)
        self.assertEqual(cleaned["evidencias"]["ram"], "16GB DDR5")

    def test_scraper_pairs_reads_li_strong_specs(self):
        html = """
        <ul>
          <li><strong>Processador:</strong> Intel® Core™ i7-13645HX 14-Core</li>
          <li><strong>Memória RAM:</strong> 16GB DDR5-5600MHz</li>
          <li><strong>Placa Gráfica:</strong> Intel® UHD Graphics + NVIDIA® GeForce RTX™ 5060 8GB GDDR7</li>
          <li><strong>TGP:</strong> 100W</li>
          <li><strong>Armazenamento:</strong> SSD 512GB M.2 PCIe 4.0</li>
          <li><strong>Sistema Operativo:</strong> FreeDOS</li>
        </ul>
        """
        soup = BeautifulSoup(html, "html.parser")
        spec = scraper.extract("Portátil Lenovo LOQ", soup)
        self.assertIn(spec["cpu_modelo"], {"i7-13645hx", "core i7-13645hx"})
        self.assertEqual(spec["gpu_modelo"], "rtx 5060")
        self.assertEqual(spec["ram_gb"], 16)
        self.assertEqual(spec["armazenamento_tb"], 0.5)
        self.assertEqual(spec["tgp_w"], 100)
        self.assertEqual(spec["os_status"], "none")

    def test_jsonld_primary_product_falls_back_to_canonical_url(self):
        html = """
        <html>
          <head>
            <link rel="canonical" href="https://www.pcdiga.com/portatil-lenovo-loq" />
            <script type="application/ld+json">
              {
                "@context": "https://schema.org",
                "@type": "Product",
                "name": "Portátil Lenovo LOQ Gaming",
                "sku": "P087277",
                "gtin13": "199276826244",
                "mpn": "83JE01KTPG",
                "offers": {
                  "@type": "Offer",
                  "price": "1499.99",
                  "availability": "https://schema.org/InStock"
                }
              }
            </script>
          </head>
        </html>
        """
        soup = BeautifulSoup(html, "html.parser")
        self.assertEqual(scraper.jsonld_products(soup), [])
        product = tracker.jsonld_primary_product(soup, "https://www.pcdiga.com/other")
        self.assertEqual(product["preco"], 1499.99)
        self.assertEqual(product["ean"], "199276826244")
        self.assertEqual(product["mpn"], "83JE01KTPG")
        self.assertEqual(product["sku"], "P087277")
        self.assertTrue(product["stock"])

    def test_access_mode_returns_normal_in_residential_mode(self):
        fake_learning = {
            "schema_version": 2,
            "stores": {
                "CHIP7": {
                    "attempts": 50,
                    "successes": 0,
                    "blocks": 50,
                    "errors": {},
                    "profiles": {},
                    "methods": {"sitemap": 20},
                    "contexts": {
                        "sitemap": {
                            "chrome131": {"attempts": 20, "successes": 0, "blocks": 20, "errors": 0, "results": {}}
                        }
                    },
                    "discovery": {},
                }
            },
        }
        with patch.object(tracker, "LEARNING", fake_learning):
            with patch.dict(os.environ, {"LAPINTEL_RESIDENTIAL_ACCESS": "0"}):
                self.assertEqual(tracker.access_mode("CHIP7", "sitemap"), "probe")
            with patch.dict(os.environ, {"LAPINTEL_RESIDENTIAL_ACCESS": "1"}):
                self.assertEqual(tracker.access_mode("CHIP7", "sitemap"), "normal")
                self.assertEqual(tracker.access_mode("CHIP7", "category"), "normal")
                self.assertEqual(tracker.access_mode("CHIP7", "product"), "normal")

    def test_sitemap_strategy_epoch_guard_switches_for_residential_mode(self):
        module = types.SimpleNamespace(
            _SITEMAP_STRATEGY_EPOCH_GUARD_INSTALLED=False,
            last_cat=None,
            bucket=lambda _store: {"methods": {}, "contexts": {}, "discovery": {}},
        )

        def scan_store(cat, _config, _settings):
            module.last_cat = cat
            return [], {}

        module.scan_store = scan_store
        sitemap_strategy_epoch_guard.install(module)

        with patch.dict(os.environ, {"LAPINTEL_RESIDENTIAL_ACCESS": "1"}):
            module.scan_store({"loja": "CHIP7", "sitemap_enabled": False}, {}, {})
            self.assertTrue(module.last_cat["sitemap_enabled"])
            self.assertEqual(module.last_cat["max_sitemaps"], 2)
            self.assertEqual(module.last_cat["sitemap_probe_limit"], 24)
            self.assertEqual(module.last_cat["product_path_hints"], ["/computadores/portateis/"])
            self.assertEqual(module.last_cat["sitemap_strategy_version"], "chip7-residential-sitemap-v1")

            module.scan_store({"loja": "PCDiga", "sitemap_enabled": False}, {}, {})
            self.assertTrue(module.last_cat["sitemap_enabled"])
            self.assertEqual(module.last_cat["max_sitemaps"], 6)
            self.assertEqual(module.last_cat["sitemap_strategy_version"], "pcdiga-residential-sitemap-v1")

            module.scan_store({"loja": "Worten", "sitemap_enabled": True}, {}, {})
            self.assertFalse(module.last_cat["sitemap_enabled"])
            self.assertEqual(module.last_cat["search_index_engines"], ["duckduckgo", "brave"])
            self.assertEqual(module.last_cat["search_index_max_queries"], 3)
            self.assertEqual(module.last_cat["sitemap_strategy_version"], "worten-residential-search-v2")

    def test_manufacturer_guard_is_thread_safe_and_resets_per_run(self):
        calls = []
        fake_resp = types.SimpleNamespace(url="https://psref.lenovo.com/Detail/LOQ/123", status_code=200, text="<html></html>")
        module = types.SimpleNamespace(
            _MANUFACTURER_SOURCE_GUARD_INSTALLED=False,
            LOCK=threading.RLock(),
            RUN_STARTED=100.0,
            scraper=scraper,
            enrich=lambda item, _cfg: (
                {"loja": "Lenovo", "titulo": item["titulo"], "mpn": "83JE01KTPG", "specs": {"marca": "Lenovo"}},
                {"error": None},
            ),
        )

        def fake_fetch(_mod, _item, _cfg):
            calls.append(threading.get_ident())
            return fake_resp, "Lenovo PSREF", {"error": None}

        manufacturer_source_guard.install(module)
        cfg = {"settings": {"manufacturer_enrichment_enabled": True, "manufacturer_enrichment_max_per_run": 2, "manufacturer_enrichment_max_per_brand": 2}}
        with (
            patch.object(manufacturer_source_guard.lenovo, "detail_urls", return_value=["https://psref.lenovo.com/Detail/LOQ/123"]),
            patch.object(manufacturer_source_guard, "_lenovo_document", side_effect=fake_fetch),
        ):
            threads = [threading.Thread(target=module.enrich, args=({"titulo": f"Lenovo LOQ {i}"}, cfg)) for i in range(6)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(len(calls), 2)

            module.RUN_STARTED = 200.0
            module.enrich({"titulo": "Lenovo LOQ next"}, cfg)
            self.assertEqual(len(calls), 3)


if __name__ == "__main__":
    unittest.main()

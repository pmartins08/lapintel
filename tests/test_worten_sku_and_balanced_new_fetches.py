from __future__ import annotations

import copy
import unittest
from types import SimpleNamespace

import scraper
import search_index_identity_guard as identity_guard
import search_index_live_validation_guard as live_guard
import tracker


WORTEN_SKU = "8676209"
WORTEN_URL = f"https://www.worten.pt/produtos/portatil-gaming-asus-v16-5060a-{WORTEN_SKU}"


class _Response:
    def __init__(self, text: str, status_code: int = 200):
        self.text = text
        self.status_code = status_code


class _Requests:
    def __init__(self, response: _Response):
        self.response = response

    def get(self, *args, **kwargs):
        return self.response


class WortenSkuAndBalancedNewFetchesTests(unittest.TestCase):
    def test_worten_url_extracts_strong_sku_and_ignores_non_product_paths(self):
        self.assertEqual(
            identity_guard._strong_url_identity(WORTEN_URL, tracker),
            {
                "sku": WORTEN_SKU,
                "identity_status": "STRONG_URL_SKU",
                "identity_source": "product_url",
            },
        )
        self.assertEqual(
            identity_guard._strong_url_identity(
                "https://www.worten.pt/informatica-e-acessorios/computadores-portateis-8676209",
                tracker,
            ),
            {},
        )
        self.assertEqual(
            identity_guard._strong_url_identity(
                "https://www.worten.pt/produtos/portatil-gaming-sem-sku",
                tracker,
            ),
            {},
        )

    def _worten_module(self, html: str):
        watch = [{
            "url": WORTEN_URL,
            "title": "Portátil Gaming ASUS V16",
            "price_hint": None,
            "price_status": "INDEX_ONLY",
            "consensus": False,
            "sku": WORTEN_SKU,
            "identity_status": "STRONG_URL_SKU",
            "identity_source": "product_url",
        }]

        def scan_store(_cat, _config, _settings):
            return [], {
                "candidatos": 0,
                "search_index": {"status": "discovery_available", "watchlist": copy.deepcopy(watch)},
            }

        return SimpleNamespace(
            scan_store=scan_store,
            scraper=scraper,
            requests=_Requests(_Response(html, 200)),
            budget_available=lambda _store: True,
            consume_request=lambda _store: True,
            headers=lambda _profile: {},
            record_learning=lambda *args: None,
            page_identifiers=lambda _soup: {},
            jsonld_primary_product=tracker.jsonld_primary_product,
            now_iso=lambda: "2026-12-29T23:55:00Z",
            LOGGER=SimpleNamespace(info=lambda *args, **kwargs: None),
        )

    def test_live_validation_promotes_worten_via_jsonld_sku_and_high_price(self):
        html = f"""
        <html><head>
          <meta property="product:price:amount" content="1146.57">
          <script type="application/ld+json">
            {{"@type":"Product","name":"Portátil Gaming ASUS V16","sku":"{WORTEN_SKU}","offers":{{"@type":"Offer","price":"1146.57","availability":"https://schema.org/InStock"}}}}
          </script>
        </head><body><h1>Portátil Gaming ASUS V16</h1></body></html>
        """
        module = self._worten_module(html)
        live_guard.install(module)
        items, stat = module.scan_store({"loja": "Worten"}, {}, {})
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["sku"], WORTEN_SKU)
        self.assertEqual(items[0]["preco"], 1146.57)
        self.assertTrue(items[0]["stock"])
        self.assertEqual(items[0]["price_page_confidence"], "HIGH")
        self.assertEqual(stat["search_index"]["live_validation"]["validated"], 1)

    def test_live_validation_rejects_mismatched_worten_jsonld_sku(self):
        html = """
        <html><head>
          <meta property="product:price:amount" content="1146.57">
          <script type="application/ld+json">
            {"@type":"Product","name":"Portátil Gaming ASUS V16","sku":"9999999","offers":{"@type":"Offer","price":"1146.57"}}
          </script>
        </head><body><h1>Portátil Gaming ASUS V16</h1></body></html>
        """
        module = self._worten_module(html)
        live_guard.install(module)
        items, stat = module.scan_store({"loja": "Worten"}, {}, {})
        self.assertEqual(items, [])
        self.assertEqual(stat["search_index"]["watchlist"][0]["live_validation_status"], "identity_mismatch")

    def test_select_balanced_new_fetches_interleaves_stores_preserving_order(self):
        items = [
            {"loja": "Globaldata", "url": "g1"},
            {"loja": "Globaldata", "url": "g2"},
            {"loja": "Globaldata", "url": "g3"},
            {"loja": "PcComponentes", "url": "p1"},
            {"loja": "PcComponentes", "url": "p2"},
            {"loja": "You Get", "url": "y1"},
        ]
        selected = tracker._select_balanced_new_fetches(items, 5)
        self.assertEqual(
            [row["url"] for row in selected],
            ["g1", "p1", "y1", "g2", "p2"],
        )

    def test_prune_auto_learning_keys_removes_campaign_auto_hashes(self):
        data = {
            "schema_version": 2,
            "stores": {
                "Novo Atalho": {
                    "discovery": {
                        "campaign:auto_21c2ba6f": {"attempts": 1},
                        "campaign:auto_promo": {"attempts": 3},
                        "category": {"attempts": 5},
                    }
                }
            },
        }
        pruned = tracker._prune_auto_learning_keys(data)
        self.assertEqual(
            set(pruned["stores"]["Novo Atalho"]["discovery"]),
            {"campaign:auto_promo", "category"},
        )

    def test_adaptive_fetch_caps_product_fallback_and_skips_same_profile_retry_on_timeout(self):
        from unittest.mock import patch

        calls = []

        def fake_get(*_args, **kwargs):
            calls.append(kwargs.get("impersonate"))
            raise TimeoutError("simulated timeout")

        fake_learning = {"schema_version": 2, "stores": {}}
        with (
            patch.object(tracker, "LEARNING", fake_learning),
            patch.object(tracker, "REQUESTS_USED", 0),
            patch.object(tracker, "MAX_REQUESTS", 100),
            patch.object(tracker, "MAX_REQUESTS_PER_STORE", 50),
            patch.object(tracker, "RUN_DEADLINE", 0.0),
            patch.object(tracker, "profile_order", return_value=["chrome131", "firefox147", "safari17_0"]),
            patch.object(tracker.requests, "get", side_effect=fake_get),
        ):
            tracker.adaptive_fetch("https://example.test/p", {}, 1, store="PCDiga", method="product")
            product_calls = len(calls)
            calls.clear()
            tracker.adaptive_fetch(
                "https://publojas.pcdiga.com/p", {}, 1, store="PCDiga", method="product_fallback:publojas.pcdiga.com"
            )
            fallback_calls = len(calls)

        self.assertEqual(product_calls, 3)
        self.assertEqual(fallback_calls, 1)

    def test_url_is_excluded_blocks_refurbished_query_and_paths(self):
        self.assertTrue(
            scraper.url_is_excluded(
                "https://www.pccomponentes.pt/portatil-lenovo-ideapad-slim-3-15-6-amd-ryzen-7-5825u-16gb-512gb-ssd-sem-sistema-operativo-pt?refurbished=like-new"
            )
        )
        self.assertTrue(
            scraper.url_is_excluded(
                "https://www.clickfiel.pt/categorias/computadores/portateis/portateis-recondicionados/portatil-lenovo"
            )
        )
        self.assertTrue(
            scraper.url_is_excluded("https://www.worten.pt/produtos/portatil-asus-outlet-8676209")
        )
        self.assertTrue(
            scraper.url_is_excluded("https://example.test/p?condition=open-box")
        )
        self.assertFalse(
            scraper.url_is_excluded(
                "https://www.worten.pt/produtos/portatil-gaming-asus-v16-5060a-intel-core-7-240h-rtx-5060-8676209"
            )
        )
        self.assertFalse(
            scraper.url_is_excluded(
                "https://www.pccomponentes.pt/portatil-acer-nitro-v-16-amd-ryzen-7-260-16gb-512gb-ssd-rtx-5050"
            )
        )


if __name__ == "__main__":
    unittest.main()

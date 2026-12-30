from __future__ import annotations

import threading
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

import scraper
import tracker


class Block1CoreReviewFixesTests(unittest.TestCase):
    def test_extract_calls_pairs_once_per_page(self):
        import subprocess
        import sys

        script = """
from unittest.mock import patch
from bs4 import BeautifulSoup
import scraper

soup = BeautifulSoup("<table><tr><td>Memória RAM</td><td>16GB DDR5</td></tr></table>", "html.parser")
with patch.object(scraper, "pairs", wraps=scraper.pairs) as wrapped:
    spec = scraper.extract("Portátil ASUS TUF RTX 5060 16GB 1TB", soup)
assert wrapped.call_count == 1, wrapped.call_count
assert spec["ram_gb"] == 16, spec["ram_gb"]
"""
        proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_quality_treats_li_strong_ram_as_structured_source(self):
        base = {
            "cpu_modelo": "core i7-13645hx",
            "gpu_tipo": "dedicada",
            "ram_gb": 16,
            "bateria_wh": 60,
            "peso_kg": 2.2,
            "ecra_res": "fhd",
            "ecra_hz": 144,
        }
        q_table, _ = scraper.quality({**base, "fontes": {"ram": "table"}})
        q_li, _ = scraper.quality({**base, "fontes": {"ram": "li_strong"}})
        q_title, _ = scraper.quality({**base, "fontes": {"ram": "titulo_fallback"}})
        self.assertEqual(q_li, q_table)
        self.assertGreater(q_li, q_title)

    def test_score_rejects_4gb_and_8gb_ram(self):
        settings = {"budget_soft": 1400.0, "budget_hard": 1600.0}
        weights = {"gpu_base": {"rtx 5060": 85}, "cpu_base": {"tier_2": 85}}
        r4 = scraper.score({"ram_gb": 4, "gpu_tipo": "integrada"}, 500.0, weights, settings)
        r8 = scraper.score({"ram_gb": 8, "gpu_tipo": "integrada"}, 500.0, weights, settings)
        self.assertEqual(r4["status"], "REJEITADO")
        self.assertEqual(r8["status"], "REJEITADO")
        self.assertEqual(r8["alertas"], ["8GB RAM confirmado - insuficiente."])
        self.assertEqual(r4["alertas"], ["<=8GB RAM confirmado - insuficiente."])

    def test_title_tokens_excludes_all_five_official_brands(self):
        tokens = tracker._title_tokens("Portátil Acer Nitro Gigabyte Aorus ASUS Lenovo HP 16GB")
        for brand in ("acer", "gigabyte", "asus", "lenovo", "hp"):
            self.assertNotIn(brand, tokens)
        self.assertIn("nitro", tokens)
        self.assertIn("aorus", tokens)

    def test_cached_specs_copy_does_not_mutate_original_cache(self):
        original = {"ram_gb": 16, "gpu_modelo": "rtx 5060"}
        item = {"loja": "StoreA", "url": "https://example.pt/p/1", "preco": 999.0, "stock": True}
        previous_meta = {
            "price": 999.0,
            "ean": "4711636569217",
            "specs": {
                "price_confirmed": 999.0,
                "price_page_confidence": "HIGH",
                "price_evidence_sources": ["jsonld", "meta"],
                "price_evidence_count": 2,
                "price_checked_at": tracker.now_iso(),
            },
        }
        hydrated = tracker._hydrate_cached_item(item, original, previous_meta, {"price_confirmation_ttl_hours": 24})
        self.assertEqual(hydrated["specs"]["price_confirmed"], 999.0)
        self.assertEqual(hydrated["ean"], "4711636569217")
        self.assertNotIn("price_confirmed", original)

    def test_access_learning_concurrent_reads_and_writes_are_thread_safe(self):
        errors: list[Exception] = []
        fake_learning = {"schema_version": 2, "stores": {}}
        with patch.object(tracker, "LEARNING", fake_learning):
            def writer():
                try:
                    for i in range(120):
                        tracker.record_learning("TestStore", f"profile_{i % 6}", "success", f"m_{i % 8}")
                        tracker.record_discovery_yield("TestStore", f"d_{i % 8}", 1, 2)
                except Exception as exc:
                    errors.append(exc)

            def reader():
                try:
                    for i in range(120):
                        tracker.access_mode("TestStore", f"m_{i % 8}")
                        tracker.profile_order("TestStore", f"m_{i % 8}")
                        tracker.discovery_score("TestStore", f"d_{i % 8}")
                except Exception as exc:
                    errors.append(exc)

            threads = [
                threading.Thread(target=writer),
                threading.Thread(target=writer),
                threading.Thread(target=reader),
                threading.Thread(target=reader),
            ]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(errors, [])

    def test_failed_refresh_fallback_excluded_from_market_price_evidence(self):
        records = [
            {
                "item": {"loja": "StoreA", "ean": "4711636569217", "preco": 1200.0, "detail_source": "live"},
                "spec": {},
            },
            {
                "item": {"loja": "StoreB", "ean": "4711636569217", "preco": 1200.0, "detail_source": "price_refresh_failed"},
                "spec": {"market_price_confirmed": 1200.0},
            },
            {
                "item": {"loja": "StoreC", "ean": "4711636569217", "preco": 1200.0, "detail_source": "identity_refresh_failed"},
                "spec": {},
            },
        ]
        result = tracker.apply_exact_market_price_evidence(records, {})
        self.assertEqual(result["confirmed_groups"], 0)
        for rec in records:
            self.assertNotIn("market_price_confirmed", rec["spec"])


if __name__ == "__main__":
    unittest.main()

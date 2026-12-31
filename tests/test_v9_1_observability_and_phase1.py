from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

import golden_sample_audit
import matching_guard
import run_quality_metrics
import scraper
import tracker


class Phase1V91Tests(unittest.TestCase):
    def test_novo_atalho_has_history_fallback_configured(self):
        cfg = json.loads((ROOT / "config" / "config.json").read_text(encoding="utf-8"))
        row = next(r for r in cfg["category_urls"] if r["loja"] == "Novo Atalho")
        self.assertEqual(row["history_fallback_below"], 12)
        self.assertEqual(row["history_fallback_limit"], 16)
        self.assertEqual(row["history_fallback_max_age_hours"], 36)
        self.assertTrue(row["laptop_only"])

    def test_rog_strix_laptop_chassis_codes_allowed_peripherals_rejected(self):
        self.assertTrue(scraper.eligible("ASUS ROG Strix G614JV i7 16GB Placa Gráfica RTX 4060"))
        self.assertTrue(scraper.eligible("ASUS ROG Strix G16 RTX 5060 16GB + Rato Gaming"))
        self.assertFalse(scraper.eligible("ASUS ROG Strix Scope II Teclado Mecânico"))
        self.assertFalse(scraper.eligible("ASUS ROG Strix GeForce RTX 4070 Placa Gráfica"))

    def test_propagate_exact_os_evidence_links_ean_and_mpn_without_mixing_distinct_eans(self):
        records = [
            {
                "item": {"loja": "StoreA", "ean": "4711636569217", "mpn": "G614JV-N3001", "detail_source": "live", "titulo": "ROG"},
                "spec": {"os_status": "windows"},
            },
            {
                "item": {"loja": "StoreB", "ean": "4711636569217", "mpn": "G614JV-N3001", "detail_source": "live", "titulo": "ROG"},
                "spec": {"os_status": "unknown"},
            },
            {
                "item": {"loja": "StoreC", "mpn": "G614JV-N3001", "detail_source": "live", "titulo": "ROG"},
                "spec": {"os_status": "none"},
            },
        ]
        res = matching_guard.propagate_exact_os_evidence(tracker, records)
        self.assertEqual(res, {"propagated": 0, "conflicts": 1})
        self.assertEqual(records[1]["spec"]["os_status"], "conflict")
        self.assertEqual(records[1]["spec"]["os_source"], "cross_store_conflict")

        distinct_eans = [
            {
                "item": {"loja": "StoreA", "ean": "1111111111111", "mpn": "SHARED-MPN", "detail_source": "live", "titulo": "A"},
                "spec": {"os_status": "windows"},
            },
            {
                "item": {"loja": "StoreB", "ean": "2222222222222", "mpn": "SHARED-MPN", "detail_source": "live", "titulo": "B"},
                "spec": {"os_status": "unknown"},
            },
        ]
        res_d = matching_guard.propagate_exact_os_evidence(tracker, distinct_eans)
        self.assertEqual(res_d, {"propagated": 0, "conflicts": 0})
        self.assertEqual(distinct_eans[1]["spec"]["os_status"], "unknown")

    def test_weighted_coverage_and_degradation_detection(self):
        # 6*3 + 5*2 + 4*1 = 32; 15/32 = 46.9%
        stores = {
            "FNAC": {"aceites": 10, "candidatos": 20, "avaliados": 18, "bloqueada": False},
            "Radio Popular": {"aceites": 5, "candidatos": 10, "avaliados": 8, "bloqueada": False},
            "Globaldata": {"aceites": 20, "candidatos": 50, "avaliados": 40, "bloqueada": False},
            "Darty": {"aceites": 15, "candidatos": 30, "avaliados": 25, "bloqueada": False},
            "MEO": {"aceites": 8, "candidatos": 12, "avaliados": 12, "bloqueada": False},
            "Auchan": {"aceites": 6, "candidatos": 10, "avaliados": 9, "bloqueada": False},
            "Worten": {"aceites": 0, "candidatos": 0, "avaliados": 0, "bloqueada": True},
        }
        cov = run_quality_metrics.compute_weighted_coverage(stores)
        self.assertEqual(cov["weighted_numerator"], 15)
        self.assertEqual(cov["weighted_denominator"], 32)
        self.assertEqual(cov["weighted_coverage_pct"], 46.9)
        self.assertEqual(cov["stores_with_accepted"], 6)

        prev_runs = [
            {"stores": {"Worten": {"aceites": 0}, "Auchan": {"aceites": 5}}},
            {"stores": {"Worten": {"aceites": 0}, "Auchan": {"aceites": 4}}},
        ]
        current = {"stores": stores, "total_accepted": 64}
        summary = run_quality_metrics.summarize_run_quality(current, prev_runs)
        codes = {w["code"] for w in summary["degradation_warnings"]}
        self.assertTrue(summary["degraded"])
        self.assertIn("LOW_ACTIVE_STORES", codes)
        self.assertIn("LOW_TOTAL_ACCEPTED", codes)
        self.assertIn("TIER1_CONSECUTIVE_ZERO", codes)

    def test_golden_sample_audit_is_deterministic(self):
        offers = {}
        for i in range(35):
            url = f"https://example.pt/portatil-asus-tuf-{i}"
            offers[url] = [
                {
                    "loja": "Darty",
                    "titulo": f"Portátil Gaming ASUS TUF F16 RTX 5060 #{i}",
                    "url": url,
                    "configuration_key": f"cfg-{i}",
                    "price": 1100.0 + i,
                    "effective_value_score": 122.0 - i,
                    "effective_tier": "DIAMANTE" if i == 0 else "OURO",
                    "stock": True,
                    "specs": {
                        "gpu_tipo": "dedicada",
                        "ram_gb": 16,
                        "vram_gb": 8,
                        "os_status": "windows" if i % 2 == 0 else "unknown",
                        "price_page_confidence": "HIGH",
                    },
                }
            ]
        fake_history = {"offers": offers, "learning": {"runs": []}}
        r1 = golden_sample_audit.audit_history(fake_history, sample_random=5, seed=42)
        r2 = golden_sample_audit.audit_history(fake_history, sample_random=5, seed=42)
        self.assertEqual(r1["top30_count"], 30)
        self.assertEqual(r1["random_sample_count"], 5)
        self.assertEqual(r1["non_laptop_in_top30"], 0)
        self.assertEqual(r1["ram_vram_equal_suspicious_count"], 0)
        self.assertEqual(len(r1["diamond_offers"]), 1)
        self.assertTrue(r1["diamond_offers"][0]["diamond_alert_trusted"])
        self.assertEqual(r1["random_sample"], r2["random_sample"])


if __name__ == "__main__":
    unittest.main()

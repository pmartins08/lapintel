from __future__ import annotations

import json
import logging
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

import golden_sample_audit
import matching_guard
import promotion_runtime_guard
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

    def test_rog_strix_laptop_chassis_codes_allowed_peripherals_and_desktops_rejected(self):
        self.assertTrue(scraper.eligible("ASUS ROG Strix G614JV i7 16GB Placa Gráfica RTX 4060"))
        self.assertTrue(scraper.eligible("ASUS ROG Strix G16 RTX 5060 16GB + Rato Gaming"))
        self.assertFalse(scraper.eligible("ASUS ROG Strix Scope II Teclado Mecânico"))
        self.assertFalse(scraper.eligible("ASUS ROG Strix GeForce RTX 4070 Placa Gráfica"))
        self.assertFalse(scraper.eligible("ASUS ROG Strix G700TF Desktop Placa Gráfica RTX 5080"))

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

    def test_propagate_exact_os_evidence_blocks_transitive_conflict_and_ambiguous_bridge(self):
        transitive = [
            {
                "item": {"loja": "StoreA", "ean": "9990001112223", "mpn": "MPN-X", "detail_source": "live", "titulo": "A"},
                "spec": {"ram_gb": 16, "os_status": "windows"},
            },
            {
                "item": {"loja": "StoreB", "ean": "9990001112223", "mpn": "MPN-Y", "detail_source": "live", "titulo": "B"},
                "spec": {"ram_gb": None, "os_status": "unknown"},
            },
            {
                "item": {"loja": "StoreC", "mpn": "MPN-Y", "detail_source": "live", "titulo": "C"},
                "spec": {"ram_gb": 32, "os_status": "unknown"},
            },
        ]
        res_t = matching_guard.propagate_exact_os_evidence(tracker, transitive)
        self.assertEqual(res_t, {"propagated": 0, "conflicts": 0})
        self.assertEqual(transitive[1]["spec"]["os_status"], "unknown")
        self.assertEqual(transitive[2]["spec"]["os_status"], "unknown")

        ambiguous_bridge = [
            {
                "item": {"loja": "StoreA", "ean": "1111111111111", "mpn": "MPN-BRIDGE", "detail_source": "live", "titulo": "A"},
                "spec": {"os_status": "windows"},
            },
            {
                "item": {"loja": "StoreB", "ean": "1111111111111", "detail_source": "live", "titulo": "B"},
                "spec": {"os_status": "unknown"},
            },
            {
                "item": {"loja": "StoreC", "mpn": "MPN-BRIDGE", "detail_source": "live", "titulo": "C"},
                "spec": {"os_status": "unknown"},
            },
            {
                "item": {"loja": "StoreD", "ean": "2222222222222", "mpn": "MPN-BRIDGE", "detail_source": "live", "titulo": "D"},
                "spec": {"os_status": "unknown"},
            },
        ]
        res_b = matching_guard.propagate_exact_os_evidence(tracker, ambiguous_bridge)
        self.assertEqual(res_b, {"propagated": 1, "conflicts": 0})
        self.assertEqual(ambiguous_bridge[1]["spec"]["os_status"], "windows")
        self.assertEqual(ambiguous_bridge[2]["spec"]["os_status"], "unknown")
        self.assertEqual(ambiguous_bridge[3]["spec"]["os_status"], "unknown")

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

    def test_golden_sample_audit_is_deterministic_and_checks_quality_and_promo_state(self):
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
                        "cpu_modelo": "Intel Core i7-13620H",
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

        low_quality_row = golden_sample_audit._summarize_record(
            {
                "loja": "Darty",
                "titulo": "Portátil ASUS TUF F16",
                "url": "https://example.pt/low-quality",
                "price": 999.0,
                "effective_value_score": 125.0,
                "effective_tier": "DIAMANTE",
                "stock": True,
                "specs": {
                    "gpu_tipo": "desconhecida",
                    "os_status": "windows",
                    "price_page_confidence": "HIGH",
                },
            }
        )
        self.assertFalse(low_quality_row["diamond_alert_trusted"])
        self.assertEqual(low_quality_row["diamond_alert_hold_reason"], "spec_quality_low")

        promo_row = golden_sample_audit._summarize_record(
            {
                "loja": "Radio Popular",
                "titulo": "Portátil Lenovo LOQ",
                "url": "https://example.pt/promo-row",
                "price": 999.99,
                "value_score": 88.1,
                "tier": "OURO",
                "promotion_checkout_price": 849.99,
                "promotion_value_score": 102.8,
                "promotion_tier": "OURO",
                "stock": True,
                "specs": {"os_status": "windows", "price_page_confidence": "HIGH"},
            }
        )
        self.assertEqual(promo_row["price"], 849.99)
        self.assertEqual(promo_row["value_score"], 102.8)
        self.assertEqual(promo_row["tier"], "OURO")

    def test_promotion_runtime_guard_marks_original_assessment_and_item_on_hold(self):
        fake_tracker = types.SimpleNamespace(
            LOGGER=logging.getLogger("test_promo_hold"),
            discovery_routes=lambda cat, store: [],
            _discover_html=lambda *args, **kwargs: 0,
            candidate_priority=lambda item, weights, settings: 0.0,
            select_with_cache=lambda items, spec_cache, max_items, weights, settings: items,
            enrich=lambda item, config: (item, {}),
            needs_price_refresh=lambda *args, **kwargs: False,
            record_offer=lambda *args, **kwargs: (None, "k"),
            maybe_alert=lambda *args, **kwargs: (False, False),
            diamond_alert_trust_check=lambda *args, **kwargs: (False, "os_status_unknown"),
            ntfy_send=lambda *args, **kwargs: True,
            scraper=types.SimpleNamespace(
                _PRICE_GUARD_ORIGINALS={"value_score": lambda rank, price, cfg: 125.0},
                tier_from_value=lambda val, cfg: "DIAMANTE",
                exceptional_deal_bonus=lambda price, conf, cfg: 0.0,
            ),
        )
        promotion_runtime_guard.install(fake_tracker)
        item = {
            "loja": "Radio Popular",
            "titulo": "Portátil ASUS TUF F16",
            "url": "https://example.pt/promo-hold",
            "preco": 1000.0,
            "stock": True,
            "promotion_price_live_confirmed": True,
            "promotions": [
                {
                    "kind": "DIRECT_DISCOUNT",
                    "percent": 10,
                    "title": "10% direto",
                    "eligibility": "explicit",
                    "applicable": True,
                }
            ],
        }
        assessment = {"status": "ACEITE", "score_ranking": 85.0, "value_score": 108.0}
        sent, suppressed = fake_tracker.maybe_alert(
            {}, item, {"os_status": "unknown"}, assessment, "OURO", None, "k", {"alerta_min_tier": "OURO"}
        )
        self.assertFalse(sent)
        self.assertTrue(suppressed)
        self.assertIs(assessment.get("diamond_alert_trusted"), False)
        self.assertEqual(assessment.get("diamond_alert_hold_reason"), "os_status_unknown")
        self.assertIs(item.get("_diamond_alert_trusted"), False)

    def test_cross_store_diamond_trust_hold_is_counted_and_deduplicated(self):
        best_offer = {
            "loja": "Darty",
            "url": "https://example.pt/asus-tuf-1",
            "titulo": "Portátil ASUS TUF F16",
            "price": 1000.0,
            "tier": "DIAMANTE",
            "value_score": 124.0,
            "diamond_alert_trusted": False,
        }
        other_offer = {
            "loja": "FNAC",
            "url": "https://example.pt/fnac-asus-tuf-1",
            "titulo": "Portátil ASUS TUF F16",
            "price": 1150.0,
            "tier": "OURO",
            "value_score": 102.0,
        }
        group = {
            "configuration_key": "cfg-cross-1",
            "spread_eur": 150.0,
            "offers": [best_offer, other_offer],
        }
        sent = tracker.maybe_alert_cross_store(
            {"alert_state": {}},
            group,
            {"alerta_min_tier": "DIAMANTE", "cross_store_alert_min_eur": 50.0},
        )
        self.assertFalse(sent)
        self.assertIs(best_offer.get("cross_store_diamond_held"), True)

        # Alerta individual saiu antes do Trust Gate (sem flags no assessment/item)
        only_cross = [
            {
                "item": {"loja": "Darty", "url": "https://example.pt/asus-tuf-1"},
                "assessment": {},
            }
        ]
        self.assertEqual(tracker._count_diamond_trust_holds(only_cross, {"groups": [group]}), 1)

        # Mesmo portátil retido nos dois caminhos -> conta apenas 1 vez
        both_paths = [
            {
                "item": {"loja": "Darty", "url": "https://example.pt/asus-tuf-1", "_diamond_alert_trusted": False},
                "assessment": {"diamond_alert_trusted": False},
            }
        ]
        self.assertEqual(tracker._count_diamond_trust_holds(both_paths, {"groups": [group]}), 1)


if __name__ == "__main__":
    unittest.main()

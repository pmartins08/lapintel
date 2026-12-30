from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for path in (str(ROOT), str(SRC)):
    if path not in sys.path:
        sys.path.insert(0, path)

import history_integrity_guard
import market_guard
import matching_guard
import price_change_alert_guard
import promotion_guard
import scraper
import search_index_live_validation_guard
import tracker


class P0NonLaptopAndVramTests(unittest.TestCase):
    def test_rejects_non_laptop_titles_and_keeps_valid_bundles(self):
        forbidden = [
            "Placa Gráfica Asus RTX 5070 Ti 16GB GDDR7",
            "Placa Mãe Asus ROG Strix B850-F Gaming WiFi",
            "Water Cooler CPU ASUS ROG Ryuo IV SLC 360mm ARGB Preto",
            "Cadeira Gaming ASUS ROG Courser | Preto",
            "Consola Portátil Asus ROG Ally X",
            "Consola Lenovo Legion Go",
            "TABLET LENOVO IDEATAB 11 128GB PACK",
            "TABL LENOVO YOGA TB710FU PACK",
            "Desktop Profissional Asus ExpertCenter P500MV",
            "Bundle PC Completo LYT V4 + Monitor Asus TUF 27\"",
            "RATO HP 100",
            "TECLADO + RATO HP 200 C/ FIOS",
            "CANETA LENOVO USI PEN2 CBOOK",
            "CAPA TABLET LENOVO M8 FOLIO PRETO",
            "Monitor Gaming ASUS TUF 27\" 180Hz",
        ]
        for title in forbidden:
            with self.subTest(title=title):
                self.assertFalse(scraper.eligible(title))

        allowed = [
            "Portátil Gaming ASUS TUF F16 RTX 5060 16GB DDR5",
            'ASUS ExpertBook P1 P1503CVA (15,6" FHD, Core 5, 16GB, 512GB) + Rato',
            "Computador Portátil ASUS S14 OLED 16GB Mochila + Rato",
            "Portátil ASUS TUF F16 16GB, Placa Gráfica NVIDIA GeForce RTX 5060",
            "ASUS ROG Strix G16 RTX 5060 16GB + Rato Gaming",
            "Portátil ASUS ROG Strix G16 RTX 5060 16GB + Rato Gaming",
        ]
        for title in allowed:
            with self.subTest(title=title):
                self.assertTrue(scraper.eligible(title))
        self.assertFalse(scraper.eligible("Rato Gaming ASUS ROG"))
        self.assertFalse(scraper.eligible("ASUS ROG Gladius III Rato Gaming"))
        self.assertFalse(scraper.eligible("ASUS ROG Strix Scope II Teclado Mecânico"))
        self.assertFalse(scraper.eligible("ASUS ROG Strix GeForce RTX 4070 Placa Gráfica"))
        self.assertTrue(scraper.eligible("ASUS ROG Strix SCAR 18 RTX 5080 + Rato Gaming"))

    def test_rejects_non_laptop_urls(self):
        self.assertTrue(
            scraper.url_is_excluded(
                "https://www.uptechbox.com/collections/componentes-placas-graficas/products/asus-dual-5060ti-16gb"
            )
        )
        self.assertTrue(
            scraper.url_is_excluded(
                "https://www.uptechbox.com/collections/computadores-desktop-gaming/products/bundlev5"
            )
        )
        self.assertTrue(
            scraper.url_is_excluded(
                "https://www.radiopopular.pt/produto/tablet-lenovo-idea-tab-128gb-pack"
            )
        )
        self.assertFalse(
            scraper.url_is_excluded(
                "https://www.uptechbox.com/products/lenovo-legion-5-16irx9-082-16-25k-165hz-i7-14650hx-16gb-512gb-ssd-rtx4060-8gb"
            )
        )

    def test_nram_ignores_gddr_vram(self):
        self.assertIsNone(scraper.nram("16GB GDDR7"))
        self.assertIsNone(scraper.nram("NVIDIA GeForce RTX 5060 8GB GDDR7"))
        self.assertEqual(scraper.nram("RTX 5060 8GB GDDR7 | 16GB DDR5"), 16)

    def test_history_integrity_guard_purges_non_laptop_entries(self):
        history = {
            "offers": {
                "https://www.uptechbox.com/collections/componentes-placas-graficas/products/gpu-1": [
                    {
                        "url": "https://www.uptechbox.com/collections/componentes-placas-graficas/products/gpu-1",
                        "loja": "UPTECHBOX",
                        "titulo": "Placa Gráfica Asus RTX 5070 Ti 16GB GDDR7",
                        "price": 1399.99,
                        "timestamp": "2026-12-29T00:00:00Z",
                    }
                ],
                "https://www.globaldata.pt/water-cooler-cpu-asus-rog-ryuo.html": [
                    {
                        "url": "https://www.globaldata.pt/water-cooler-cpu-asus-rog-ryuo.html",
                        "loja": "Globaldata",
                        "titulo": "Water Cooler CPU ASUS ROG Ryuo IV SLC 360mm ARGB Preto",
                        "price": 389.90,
                        "timestamp": "2026-12-29T00:00:00Z",
                    }
                ],
                "https://www.fnac.pt/Portatil-ASUS-TUF-F16/a99999": [
                    {
                        "url": "https://www.fnac.pt/Portatil-ASUS-TUF-F16/a99999",
                        "loja": "FNAC",
                        "titulo": "Portátil Gaming ASUS TUF F16 RTX 5060 16GB DDR5",
                        "price": 1199.00,
                        "timestamp": "2026-12-29T00:00:00Z",
                    }
                ],
            }
        }
        repaired, removed = history_integrity_guard.repair_history_data(history)
        self.assertEqual(len(removed), 2)
        self.assertEqual(list(repaired["offers"].keys()), ["https://www.fnac.pt/Portatil-ASUS-TUF-F16/a99999"])


class P0WorkflowSecurityTests(unittest.TestCase):
    def test_workflows_pin_shas_drop_self_hosted_and_scope_permissions(self):
        tracker_yml = (ROOT / ".github" / "workflows" / "tracker.yml").read_text(encoding="utf-8")
        ci_yml = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

        for text in (tracker_yml, ci_yml):
            self.assertNotIn("self-hosted", text)
            self.assertNotIn("choose-runner", text)
            self.assertNotIn("RUNNER_CHECK_TOKEN", text)
            self.assertNotIn("ntfy.sh", text)
            self.assertIn("permissions:\n  contents: read", text)
            uses_refs = re.findall(r"uses:\s*([^\s#]+)", text)
            self.assertTrue(uses_refs)
            for ref in uses_refs:
                self.assertRegex(ref, r"@[0-9a-f]{40}$")

        self.assertIn("flush-alerts", tracker_yml)
        self.assertIn("NTFY_OUTBOX_PATH", tracker_yml)
        self.assertIn("push:\n    branches: [main]", ci_yml)
        self.assertIn("history_integrity_guard.py", ci_yml)


class P0TrustGateAndOsPropagationTests(unittest.TestCase):
    def test_diamond_alert_trust_check_enforces_price_os_and_quality(self):
        item = {"loja": "Worten", "url": "https://www.worten.pt/p/1"}
        self.assertEqual(
            tracker.diamond_alert_trust_check(
                item,
                {"price_page_confidence": "MEDIUM", "os_status": "windows"},
                {"qualidade_dados": "ALTA"},
                "DIAMANTE",
            ),
            (False, "price_confidence_not_high"),
        )
        self.assertEqual(
            tracker.diamond_alert_trust_check(
                item,
                {"price_page_confidence": "HIGH", "os_status": "unknown"},
                {"qualidade_dados": "ALTA"},
                "DIAMANTE",
            ),
            (False, "os_status_unknown"),
        )
        self.assertEqual(
            tracker.diamond_alert_trust_check(
                item,
                {"price_page_confidence": "HIGH", "os_status": "conflict"},
                {"qualidade_dados": "ALTA"},
                "DIAMANTE",
            ),
            (False, "os_status_conflict"),
        )
        self.assertEqual(
            tracker.diamond_alert_trust_check(
                item,
                {"price_page_confidence": "HIGH", "os_status": "none"},
                {"qualidade_dados": "BAIXA"},
                "DIAMANTE",
            ),
            (False, "spec_quality_low"),
        )
        self.assertEqual(
            tracker.diamond_alert_trust_check(
                item,
                {"price_page_confidence": "HIGH", "os_status": "none"},
                {"qualidade_dados": "MEDIA"},
                "DIAMANTE",
            ),
            (True, None),
        )
        self.assertEqual(
            tracker.diamond_alert_trust_check(
                item,
                {},
                {"status": "ACEITE", "value_score": 120.0},
                "DIAMANTE",
            ),
            (True, None),
        )

    def test_maybe_alert_holds_untrusted_diamond_without_sending(self):
        item = {
            "loja": "Globaldata",
            "titulo": "Portátil Lenovo LOQ 15IRX10 RTX 5060",
            "url": "https://www.globaldata.pt/loq-1",
            "preco": 1099.0,
            "stock": True,
        }
        spec = {"price_page_confidence": "MEDIUM", "os_status": "unknown"}
        assessment = {"status": "ACEITE", "value_score": 122.0, "score_ranking": 85.0, "qualidade_dados": "MEDIA"}
        settings = {"alerta_min_tier": "DIAMANTE", "min_value_score_alerta": 120.0}
        with patch.object(tracker, "ntfy_send", return_value=True) as mocked:
            sent, suppressed = tracker.maybe_alert(
                {"alert_state": {}, "offers": {}}, item, spec, assessment, "DIAMANTE", None, item["url"], settings
            )
        self.assertFalse(sent)
        self.assertTrue(suppressed)
        self.assertFalse(assessment["diamond_alert_trusted"])
        mocked.assert_not_called()

    def test_propagate_exact_os_evidence_agrees_and_flags_conflict(self):
        records_agree = [
            {
                "item": {"loja": "PCDiga", "ean": "0199276826244", "detail_source": "live", "titulo": "Lenovo LOQ Sem SO"},
                "spec": {"os_status": "none"},
            },
            {
                "item": {"loja": "Globaldata", "ean": "0199276826244", "detail_source": "live", "titulo": "Lenovo LOQ 15IRX10"},
                "spec": {"os_status": "unknown"},
            },
        ]
        summary = matching_guard.propagate_exact_os_evidence(tracker, records_agree)
        self.assertEqual(summary, {"propagated": 1, "conflicts": 0})
        self.assertEqual(records_agree[1]["spec"]["os_status"], "none")
        self.assertEqual(records_agree[1]["spec"]["os_source"], "cross_store_exact_id")

        records_conflict = [
            {
                "item": {"loja": "PCDiga", "ean": "0199276826999", "detail_source": "live", "titulo": "Lenovo LOQ Sem SO"},
                "spec": {"os_status": "none"},
            },
            {
                "item": {"loja": "FNAC", "ean": "0199276826999", "detail_source": "live", "titulo": "Lenovo LOQ Windows 11"},
                "spec": {"os_status": "windows"},
            },
            {
                "item": {"loja": "Globaldata", "ean": "0199276826999", "detail_source": "live", "titulo": "Lenovo LOQ"},
                "spec": {"os_status": "unknown"},
            },
        ]
        summary_c = matching_guard.propagate_exact_os_evidence(tracker, records_conflict)
        self.assertEqual(summary_c, {"propagated": 0, "conflicts": 1})
        self.assertEqual(records_conflict[2]["spec"]["os_status"], "conflict")


class P1ScopedStockAndP2OutboxTests(unittest.TestCase):
    def test_enrich_ignores_footer_out_of_stock_noise_when_jsonld_in_stock(self):
        html = """
        <html>
          <head>
            <script type="application/ld+json">
              {
                "@context": "https://schema.org",
                "@type": "Product",
                "name": "Portátil Gaming ASUS TUF F16 RTX 5060 16GB DDR5 1TB SSD",
                "url": "https://example.pt/portatil-asus-tuf-f16",
                "sku": "FX608-123",
                "offers": {
                  "@type": "Offer",
                  "price": "1199.00",
                  "priceCurrency": "EUR",
                  "availability": "https://schema.org/InStock"
                }
              }
            </script>
          </head>
          <body>
            <main class="product-main">
              <h1>Portátil Gaming ASUS TUF F16 RTX 5060 16GB DDR5 1TB SSD</h1>
              <span class="current-price">1199,00 €</span>
              <button>Adicionar ao carrinho</button>
              <div class="related-products">Produto relacionado: Esgotado</div>
            </main>
            <footer>Alerta de stock indisponível em outros artigos</footer>
          </body>
        </html>
        """
        resp = SimpleNamespace(status_code=200, text=html, url="https://example.pt/portatil-asus-tuf-f16")
        with patch.object(tracker, "adaptive_fetch", return_value=(resp, "direct", "ok")), patch.object(
            tracker, "record_result"
        ):
            result, err = tracker.enrich(
                {"loja": "LojaTeste", "url": resp.url, "titulo": "Portátil ASUS TUF F16", "preco": 1199.0},
                {"category_urls": []},
            )
        self.assertIsNone(err["error"])
        self.assertTrue(result["stock"])

    def test_enrich_marks_out_of_stock_inside_primary_container(self):
        html = """
        <html>
          <head>
            <script type="application/ld+json">
              {
                "@context": "https://schema.org",
                "@type": "Product",
                "name": "Portátil Gaming ASUS TUF F16 RTX 5060 16GB DDR5 1TB SSD",
                "url": "https://example.pt/portatil-asus-tuf-f16",
                "offers": {
                  "@type": "Offer",
                  "price": "1199.00",
                  "availability": "https://schema.org/InStock"
                }
              }
            </script>
          </head>
          <body>
            <main class="product-main">
              <h1>Portátil Gaming ASUS TUF F16 RTX 5060 16GB DDR5 1TB SSD</h1>
              <div class="availability">Esgotado</div>
            </main>
          </body>
        </html>
        """
        resp = SimpleNamespace(status_code=200, text=html, url="https://example.pt/portatil-asus-tuf-f16")
        with patch.object(tracker, "adaptive_fetch", return_value=(resp, "direct", "ok")), patch.object(
            tracker, "record_result"
        ):
            result, err = tracker.enrich(
                {"loja": "LojaTeste", "url": resp.url, "titulo": "Portátil ASUS TUF F16", "preco": 1199.0},
                {"category_urls": []},
            )
        self.assertIsNone(err["error"])
        self.assertFalse(result["stock"])

    def test_ntfy_outbox_queues_without_secret_and_flushes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            outbox = Path(tmpdir) / "outbox.json"
            with patch.dict(
                os.environ,
                {"NTFY_TOPIC": "super-secret-topic", "NTFY_OUTBOX_PATH": str(outbox)},
                clear=False,
            ), patch.object(tracker.requests, "post") as post_mock:
                queued = tracker.ntfy_send("💎 DIAMANTE: Teste", "Corpo", priority=5, tags=["computer"])
                self.assertTrue(queued)
                post_mock.assert_not_called()
                raw = outbox.read_text(encoding="utf-8")
                self.assertNotIn("super-secret-topic", raw)

            with patch.dict(os.environ, {"NTFY_TOPIC": "super-secret-topic"}, clear=False), patch.object(
                tracker, "_deliver_ntfy_payload", return_value=True
            ) as deliver_mock:
                flushed = tracker.flush_ntfy_outbox(outbox)
                self.assertEqual(flushed, 1)
                deliver_mock.assert_called_once()
                self.assertFalse(outbox.exists())


class CodeRabbitPR68RegressionTests(unittest.TestCase):
    def test_live_validation_does_not_copy_unrelated_structured_fields_or_conflicting_price(self):
        html_visible_only = """
        <html><body>
          <h1>Portátil ASUS TUF F16 RTX 5060</h1>
          <span>EAN: 4711636569217</span>
          <meta property="product:price:amount" content="1199.00" />
          <span class="current-price">1199,00 €</span>
        </body></html>
        """
        fake_resp = SimpleNamespace(status_code=200, text=html_visible_only)
        fake_tracker = SimpleNamespace(
            scraper=scraper,
            budget_available=lambda _s: True,
            consume_request=lambda _s: True,
            headers=lambda _p: {},
            record_learning=lambda *_a: None,
            now_iso=lambda: "2026-12-30T00:00:00Z",
            requests=SimpleNamespace(get=lambda *_a, **_kw: fake_resp),
            page_identifiers=lambda _soup: {"ean": "4711636569217"},
            jsonld_primary_product=lambda *_a: {
                "titulo": "Portátil MSI Katana 15",
                "mpn": "MSI-999",
                "sku": "SKU-MSI",
                "ean": "9999999999999",
                "stock": False,
                "preco": 999.0,
            },
        )
        row = {
            "url": "https://example.pt/portatil-asus-tuf-f16",
            "title": "Portátil ASUS TUF F16",
            "identity_status": "STRONG_URL_EAN",
            "ean": "4711636569217",
        }
        cand, status = search_index_live_validation_guard._validate_row(
            row, store="Worten", tracker_module=fake_tracker, settings={}
        )
        self.assertEqual(status, "validated")
        self.assertEqual(cand["titulo"], "Portátil ASUS TUF F16")
        self.assertNotIn("stock", cand)
        self.assertNotIn("mpn", cand)
        self.assertNotIn("sku", cand)

        # SKU match with conflicting structured price vs page evidence must be rejected
        html_conflict = """
        <html><body>
          <meta property="product:price:amount" content="699.00" />
          <span class="current-price">699,00 €</span>
        </body></html>
        """
        fake_tracker.requests = SimpleNamespace(
            get=lambda *_a, **_kw: SimpleNamespace(status_code=200, text=html_conflict)
        )
        fake_tracker.page_identifiers = lambda _soup: {}
        fake_tracker.jsonld_primary_product = lambda *_a: {
            "titulo": "Portátil ASUS V16",
            "sku": "8676209",
            "preco": 1499.0,
            "stock": True,
        }
        sku_row = {
            "url": "https://www.worten.pt/produtos/portatil-asus-8676209",
            "title": "Portátil ASUS V16",
            "identity_status": "STRONG_URL_SKU",
            "sku": "8676209",
        }
        cand2, status2 = search_index_live_validation_guard._validate_row(
            sku_row, store="Worten", tracker_module=fake_tracker, settings={}
        )
        self.assertIsNone(cand2)
        self.assertEqual(status2, "structured_price_conflict")

        # Structured-only SKU match must NOT copy unrelated visible EAN from another product
        html_unrelated_visible = """
        <html><body>
          <meta property="product:price:amount" content="1199.00" />
          <span class="current-price">1199,00 €</span>
          <aside>SKU: 9999999 EAN: 4711636569217</aside>
        </body></html>
        """
        fake_tracker.requests = SimpleNamespace(
            get=lambda *_a, **_kw: SimpleNamespace(status_code=200, text=html_unrelated_visible)
        )
        fake_tracker.page_identifiers = lambda _soup: {"sku": "9999999", "ean": "4711636569217"}
        fake_tracker.jsonld_primary_product = lambda *_a: {
            "titulo": "Portátil ASUS V16",
            "sku": "8676209",
            "preco": 1199.0,
            "stock": True,
        }
        cand3, status3 = search_index_live_validation_guard._validate_row(
            sku_row, store="Worten", tracker_module=fake_tracker, settings={}
        )
        self.assertEqual(status3, "validated")
        self.assertEqual(cand3["sku"], "8676209")
        self.assertNotIn("ean", cand3)

    def test_flush_outbox_retains_undelivered_and_cli_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            outbox = Path(tmpdir) / "outbox.json"
            payloads = [{"title": "A", "message": "m1"}, {"title": "B", "message": "m2"}]
            outbox.write_text(json.dumps(payloads), encoding="utf-8")

            with patch.dict(os.environ, {"NTFY_TOPIC": ""}, clear=False):
                self.assertEqual(tracker.flush_ntfy_outbox(outbox), 0)
                self.assertTrue(outbox.is_file())
                self.assertEqual(len(json.loads(outbox.read_text(encoding="utf-8"))), 2)

            with patch.dict(os.environ, {"NTFY_TOPIC": "topic-x"}, clear=False), patch.object(
                tracker, "_deliver_ntfy_payload", side_effect=[True, False]
            ):
                with self.assertRaises(SystemExit) as ctx:
                    tracker.flush_alerts_cli(["--outbox", str(outbox)])
                self.assertEqual(ctx.exception.code, 1)
                remaining = json.loads(outbox.read_text(encoding="utf-8"))
                self.assertEqual(remaining, [{"title": "B", "message": "m2"}])

    def test_propagate_exact_os_evidence_recomputes_stale_derived_states(self):
        records_now_disagree = [
            {
                "item": {"loja": "StoreA", "ean": "4711636569217", "detail_source": "live", "titulo": "LOQ"},
                "spec": {"os_status": "windows"},
            },
            {
                "item": {"loja": "StoreB", "ean": "4711636569217", "detail_source": "history_cache", "titulo": "LOQ"},
                "spec": {"os_status": "windows", "os_source": "cross_store_exact_id", "os_propagated_from_identifier": "ean:4711636569217"},
            },
            {
                "item": {"loja": "StoreC", "ean": "4711636569217", "detail_source": "live", "titulo": "LOQ"},
                "spec": {"os_status": "none"},
            },
        ]
        res1 = matching_guard.propagate_exact_os_evidence(tracker, records_now_disagree)
        self.assertEqual(res1, {"propagated": 0, "conflicts": 1})
        self.assertEqual(records_now_disagree[1]["spec"]["os_status"], "conflict")
        self.assertEqual(records_now_disagree[1]["spec"]["os_source"], "cross_store_conflict")

        records_now_agree = [
            {
                "item": {"loja": "StoreA", "ean": "4711636569217", "detail_source": "live", "titulo": "LOQ"},
                "spec": {"os_status": "windows"},
            },
            {
                "item": {"loja": "StoreB", "ean": "4711636569217", "detail_source": "history_cache", "titulo": "LOQ"},
                "spec": {"os_status": "conflict", "os_source": "cross_store_conflict"},
            },
        ]
        res2 = matching_guard.propagate_exact_os_evidence(tracker, records_now_agree)
        self.assertEqual(res2, {"propagated": 1, "conflicts": 0})
        self.assertEqual(records_now_agree[1]["spec"]["os_status"], "windows")
        self.assertEqual(records_now_agree[1]["spec"]["os_source"], "cross_store_exact_id")

        records_local_conflict = [
            {
                "item": {"loja": "StoreA", "ean": "4711636569217", "detail_source": "live", "titulo": "LOQ Windows"},
                "spec": {"os_status": "windows"},
            },
            {
                "item": {"loja": "StoreB", "ean": "4711636569217", "detail_source": "live", "titulo": "LOQ Misto"},
                "spec": {"os_status": "conflict"},
            },
            {
                "item": {"loja": "StoreC", "ean": "4711636569217", "detail_source": "live", "titulo": "LOQ"},
                "spec": {"os_status": "unknown"},
            },
        ]
        res3 = matching_guard.propagate_exact_os_evidence(tracker, records_local_conflict)
        self.assertEqual(res3, {"propagated": 0, "conflicts": 1})
        self.assertEqual(records_local_conflict[2]["spec"]["os_status"], "conflict")
        self.assertEqual(records_local_conflict[2]["spec"]["os_source"], "cross_store_conflict")

    def test_price_change_alert_guard_respects_diamond_trust_gate(self):
        fake = SimpleNamespace(
            maybe_alert=lambda *_a, **_kw: (False, True),
            ntfy_send=lambda *_a, **_kw: True,
            diamond_alert_trust_check=tracker.diamond_alert_trust_check,
            now_iso=lambda: "2026-12-30T00:00:00Z",
            LOGGER=SimpleNamespace(info=lambda *_a, **_kw: None),
        )
        price_change_alert_guard.install(fake)
        item = {
            "loja": "Globaldata",
            "titulo": "Portátil Lenovo LOQ",
            "url": "https://example.pt/loq",
            "preco": 999.0,
            "stock": True,
        }
        assessment = {"status": "ACEITE", "value_score": 122.0, "qualidade_dados": "ALTA"}
        settings = {"alerta_min_tier": "DIAMANTE", "min_value_score_alerta": 120.0, "alerta_queda_preco_eur": 5.0}
        with patch.object(fake, "ntfy_send", return_value=True) as send_mock:
            sent, suppressed = fake.maybe_alert(
                {"alert_state": {}, "offers": {}},
                item,
                {"os_status": "unknown", "price_page_confidence": "HIGH"},
                assessment,
                "DIAMANTE",
                {"price": 1099.0},
                item["url"],
                settings,
            )
        self.assertFalse(sent)
        self.assertTrue(suppressed)
        send_mock.assert_not_called()

        # Held rise (1000 -> 1010) must retry and send once trust recovers, even if history advanced to 1010
        history_retry = {
            "alert_state": {item["url"]: {"price": 1000.0, "effective_price": 1000.0, "tier": "DIAMANTE"}},
            "offers": {},
        }
        item_rise = dict(item, preco=1010.0)
        with patch.object(fake, "ntfy_send", return_value=True) as send_mock2:
            sent1, sup1 = fake.maybe_alert(
                history_retry,
                item_rise,
                {"os_status": "unknown", "price_page_confidence": "HIGH"},
                assessment,
                "DIAMANTE",
                {"price": 1000.0},
                item["url"],
                settings,
            )
            self.assertFalse(sent1)
            self.assertTrue(sup1)
            send_mock2.assert_not_called()

            sent2, sup2 = fake.maybe_alert(
                history_retry,
                item_rise,
                {"os_status": "windows", "price_page_confidence": "HIGH"},
                assessment,
                "DIAMANTE",
                {"price": 1010.0},
                item["url"],
                settings,
            )
            self.assertTrue(sent2)
            self.assertFalse(sup2)
            send_mock2.assert_called_once()

            sent3, sup3 = fake.maybe_alert(
                history_retry,
                item_rise,
                {"os_status": "windows", "price_page_confidence": "HIGH"},
                assessment,
                "DIAMANTE",
                {"price": 1010.0},
                item["url"],
                settings,
            )
            self.assertFalse(sent3)
            self.assertTrue(sup3)
            send_mock2.assert_called_once()

    def test_campaign_auto_keys_normalized_on_read(self):
        fake_learning = {"schema_version": 2, "stores": {}}
        with patch.object(tracker, "LEARNING", fake_learning):
            tracker.record_discovery_yield("TestStore", "campaign:auto_promo", 2, 0)
            tracker.record_discovery_yield("TestStore", "campaign:auto_promo", 2, 0)
            self.assertEqual(tracker.discovery_score("TestStore", "campaign:auto_deadbeef"), 0.0)
            self.assertEqual(
                promotion_guard._discovery_attempts(tracker, "TestStore", "campaign:auto_deadbeef"),
                2,
            )

    def test_market_disagreement_ignores_failed_refreshes(self):
        records = [
            {
                "item": {"loja": "StoreA", "ean": "4711636569217", "preco": 1200.0, "detail_source": "live"},
                "spec": {},
            },
            {
                "item": {"loja": "StoreB", "ean": "4711636569217", "preco": 1500.0, "detail_source": "identity_refresh_failed"},
                "spec": {},
            },
        ]
        summary = market_guard.mark_unresolved_market_disagreements(records, {})
        self.assertEqual(summary, {"groups": 0, "offers": 0})
        self.assertNotIn("market_price_disagreement", records[0]["spec"])

    def test_enrich_detects_sibling_availability_outside_product_info(self):
        html = """
        <html>
          <head>
            <script type="application/ld+json">
              {
                "@context": "https://schema.org",
                "@type": "Product",
                "name": "Portátil Gaming ASUS TUF F16 RTX 5060 16GB DDR5 1TB SSD",
                "url": "https://example.pt/portatil-asus-tuf-f16",
                "offers": {
                  "@type": "Offer",
                  "price": "1199.00",
                  "availability": "https://schema.org/InStock"
                }
              }
            </script>
          </head>
          <body>
            <div class="product-info"><h1>Portátil Gaming ASUS TUF F16 RTX 5060 16GB DDR5 1TB SSD</h1></div>
            <div class="availability">Esgotado</div>
            <footer>Em stock noutra loja</footer>
          </body>
        </html>
        """
        resp = SimpleNamespace(status_code=200, text=html, url="https://example.pt/portatil-asus-tuf-f16")
        with patch.object(tracker, "adaptive_fetch", return_value=(resp, "direct", "ok")), patch.object(
            tracker, "record_result"
        ):
            result, err = tracker.enrich(
                {"loja": "LojaTeste", "url": resp.url, "titulo": "Portátil ASUS TUF F16", "preco": 1199.0},
                {"category_urls": []},
            )
        self.assertIsNone(err["error"])
        self.assertFalse(result["stock"])


if __name__ == "__main__":
    unittest.main()

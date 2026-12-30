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
import matching_guard
import scraper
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
        ]
        for title in allowed:
            with self.subTest(title=title):
                self.assertTrue(scraper.eligible(title))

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


if __name__ == "__main__":
    unittest.main()

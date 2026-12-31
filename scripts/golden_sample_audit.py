#!/usr/bin/env python3
"""Auditoria estratificada Golden Sample (Top 30 + N aleatórias) para o LapIntel PT."""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "src"):
    val = str(candidate)
    if val not in sys.path:
        sys.path.insert(0, val)

import run_quality_metrics
import scraper
import tracker


def _to_float(raw: Any, default: float = 0.0) -> float:
    if raw is None:
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def _effective_state(record: dict[str, Any]) -> tuple[Any, float, str | None]:
    if (
        record.get("effective_price") is not None
        or record.get("effective_value_score") is not None
        or record.get("effective_tier") is not None
    ):
        price = record.get("effective_price")
        if price is None and record.get("promotion_applied"):
            price = record.get("promotion_checkout_price")
        if price is None:
            price = record.get("price")
        val = _to_float(
            record.get("effective_value_score")
            if record.get("effective_value_score") is not None
            else record.get("value_score")
        )
        tier = record.get("effective_tier") or record.get("tier")
        return price, val, tier

    if (
        record.get("promotion_checkout_price") is not None
        or record.get("promotion_value_score") is not None
        or record.get("promotion_tier") is not None
    ):
        price = (
            record.get("promotion_checkout_price")
            if record.get("promotion_checkout_price") is not None
            else record.get("price")
        )
        val = _to_float(
            record.get("promotion_value_score")
            if record.get("promotion_value_score") is not None
            else record.get("value_score")
        )
        tier = record.get("promotion_tier") or record.get("tier")
        return price, val, tier

    return record.get("price"), _to_float(record.get("value_score")), record.get("tier")


def _effective_value(record: dict[str, Any]) -> float:
    return _effective_state(record)[1]


def _effective_tier(record: dict[str, Any]) -> str | None:
    return _effective_state(record)[2]


def _price_confidence(spec: dict[str, Any]) -> str:
    page = str(spec.get("price_page_confidence") or "").upper()
    market = str(spec.get("market_price_confidence") or "").upper()
    market_ok = market == "HIGH" and not bool(spec.get("market_price_conflict"))
    if page == "HIGH" or market_ok:
        return "HIGH"
    if page == "MEDIUM":
        return "MEDIUM"
    return "UNKNOWN"


def _summarize_record(record: dict[str, Any]) -> dict[str, Any]:
    spec = record.get("specs") if isinstance(record.get("specs"), dict) else {}
    price, val, tier = _effective_state(record)
    price_conf = _price_confidence(spec)
    os_status = spec.get("os_status") or "unknown"
    check_spec = dict(spec)
    check_spec["os_status"] = os_status
    spec_quality = scraper.quality(check_spec)[1]
    trusted, hold_reason = tracker.diamond_alert_trust_check(
        record,
        check_spec,
        {
            "price_confidence": price_conf,
            "value_score": val,
            "qualidade_dados": spec_quality,
        },
        tier,
    )
    return {
        "loja": record.get("loja"),
        "titulo": record.get("titulo"),
        "url": record.get("url"),
        "configuration_key": record.get("configuration_key") or record.get("url"),
        "price": price,
        "value_score": round(val, 1),
        "tier": tier,
        "stock": record.get("stock"),
        "price_confidence": price_conf,
        "os_status": os_status,
        "diamond_alert_trusted": trusted if str(tier or "").upper() == "DIAMANTE" else None,
        "diamond_alert_hold_reason": hold_reason if str(tier or "").upper() == "DIAMANTE" else None,
    }


def _dedupe_by_config(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ordered = sorted(rows, key=lambda r: (-_effective_value(r), str(r.get("url") or "")))
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for row in ordered:
        key = str(row.get("configuration_key") or row.get("url") or "")
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def audit_history(
    history: dict[str, Any],
    *,
    sample_random: int = 10,
    seed: int = 42,
) -> dict[str, Any]:
    offers = history.get("offers") if isinstance(history.get("offers"), dict) else {}
    latest_records: list[dict[str, Any]] = []
    non_laptop_in_history = 0
    ram_vram_equal = 0

    for url, entries in offers.items():
        if not isinstance(entries, list) or not entries:
            continue
        rec = entries[-1]
        if not isinstance(rec, dict):
            continue
        title = str(rec.get("titulo") or "")
        if scraper.url_is_excluded(str(url)) or (title and not scraper.eligible(title)):
            non_laptop_in_history += 1
        spec = rec.get("specs") if isinstance(rec.get("specs"), dict) else {}
        if (
            str(spec.get("gpu_tipo") or "").lower() == "dedicada"
            and spec.get("ram_gb") is not None
            and spec.get("vram_gb") is not None
            and float(spec["ram_gb"]) >= 16
            and abs(float(spec["ram_gb"]) - float(spec["vram_gb"])) < 0.01
        ):
            ram_vram_equal += 1
        latest_records.append(rec)

    deduped = _dedupe_by_config(latest_records)
    top30_raw = deduped[:30]
    remainder = deduped[30:]
    rng = random.Random(seed)
    random_k = min(max(0, int(sample_random)), len(remainder))
    random_raw = rng.sample(remainder, random_k) if random_k > 0 else []

    top30 = [_summarize_record(r) for r in top30_raw]
    random10 = [_summarize_record(r) for r in random_raw]
    diamond_offers = [
        _summarize_record(r)
        for r in deduped
        if str(_effective_tier(r) or "").upper() == "DIAMANTE"
    ]

    def _pct(num: int, den: int) -> float:
        return round((num / den) * 100.0, 1) if den > 0 else 0.0

    non_laptop_in_top30 = sum(
        1
        for r in top30_raw
        if scraper.url_is_excluded(str(r.get("url") or ""))
        or (str(r.get("titulo") or "") and not scraper.eligible(str(r.get("titulo") or "")))
    )
    price_high_top30 = sum(1 for r in top30 if r["price_confidence"] == "HIGH")
    os_conf_top30 = sum(1 for r in top30 if r["os_status"] in {"windows", "none"})
    stock_conf_top30 = sum(1 for r in top30 if r["stock"] is True)

    runs = [r for r in ((history.get("learning") or {}).get("runs") or []) if isinstance(r, dict)]
    latest_run_quality = (
        run_quality_metrics.summarize_run_quality(runs[-1], runs[:-1]) if runs else None
    )

    return {
        "total_unique_configs": len(deduped),
        "total_latest_offers": len(latest_records),
        "non_laptop_in_history": non_laptop_in_history,
        "non_laptop_in_top30": non_laptop_in_top30,
        "ram_vram_equal_suspicious_count": ram_vram_equal,
        "top30_count": len(top30),
        "random_sample_count": len(random10),
        "price_high_pct_top30": _pct(price_high_top30, len(top30)),
        "os_confirmed_pct_top30": _pct(os_conf_top30, len(top30)),
        "stock_confirmed_pct_top30": _pct(stock_conf_top30, len(top30)),
        "diamond_offers": diamond_offers,
        "top30": top30,
        "random_sample": random10,
        "latest_run_quality": latest_run_quality,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Auditoria Golden Sample do LapIntel PT.")
    parser.add_argument("--history", type=Path, default=ROOT / "data" / "history.json")
    parser.add_argument("--sample-random", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    history = json.loads(args.history.read_text(encoding="utf-8"))
    report = audit_history(history, sample_random=args.sample_random, seed=args.seed)

    print("=" * 72)
    print("LapIntel PT — Golden Sample Audit (V9.1)")
    print("=" * 72)
    print(f"Ofertas únicas: {report['total_unique_configs']} | Últimas URLs: {report['total_latest_offers']}")
    print(f"Não-portáteis no histórico: {report['non_laptop_in_history']} | no Top 30: {report['non_laptop_in_top30']}")
    print(f"Suspeitas RAM==VRAM: {report['ram_vram_equal_suspicious_count']}")
    print(
        f"Top 30 | Preço HIGH: {report['price_high_pct_top30']}% | "
        f"SO confirmado: {report['os_confirmed_pct_top30']}% | "
        f"Stock=True: {report['stock_confirmed_pct_top30']}%"
    )
    print(f"Ofertas DIAMANTE ({len(report['diamond_offers'])}):")
    for row in report["diamond_offers"]:
        print(
            f"  - {row['loja']} | {row['price']}€ | V={row['value_score']} | "
            f"price={row['price_confidence']} | os={row['os_status']} | "
            f"trusted={row['diamond_alert_trusted']} ({row['diamond_alert_hold_reason'] or 'ok'})"
        )
    q = report.get("latest_run_quality")
    if isinstance(q, dict):
        cov = q["coverage"]
        print(
            f"Última run | C_w={cov['weighted_coverage_pct']}% "
            f"({cov['weighted_numerator']}/{cov['weighted_denominator']}) | "
            f"lojas_aceites={cov['stores_with_accepted']}/{cov['stores_total']} | "
            f"degradada={q['degraded']} | avisos={len(q['degradation_warnings'])}"
        )
        for w in q["degradation_warnings"]:
            print(f"  ! [{w['severity']}] {w['code']}: {w['message']}")
    print("=" * 72)

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Relatório JSON gravado em: {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

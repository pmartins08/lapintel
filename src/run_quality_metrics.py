from __future__ import annotations

from typing import Any


STORE_WEIGHTS: dict[str, int] = {
    # Tier-1 PT (peso 3)
    "Worten": 3,
    "PCDiga": 3,
    "FNAC": 3,
    "Radio Popular": 3,
    "Globaldata": 3,
    "PcComponentes": 3,
    # Tier-2 PT (peso 2)
    "Darty": 2,
    "CHIP7": 2,
    "Novo Atalho": 2,
    "MEO": 2,
    "Auchan": 2,
    # Tier-3 PT (peso 1)
    "Tek4life": 1,
    "UPTECHBOX": 1,
    "Clickfiel": 1,
    "You Get": 1,
}

TIER1_STORES: frozenset[str] = frozenset(
    store for store, weight in STORE_WEIGHTS.items() if weight == 3
)


def compute_weighted_coverage(stores_stats: dict[str, Any] | None) -> dict[str, Any]:
    """Calcula a cobertura ponderada C_w = sum(w_i * a_i) / sum(w_i) e níveis da escada por loja."""
    stats = stores_stats if isinstance(stores_stats, dict) else {}
    denominator = sum(STORE_WEIGHTS.values())
    numerator = 0
    accepted_stores: list[str] = []
    accessible = 0
    discovered = 0
    evaluated = 0

    for store, weight in STORE_WEIGHTS.items():
        row = stats.get(store)
        if not isinstance(row, dict):
            continue
        if not bool(row.get("bloqueada")):
            accessible += 1
        if int(row.get("candidatos") or 0) > 0:
            discovered += 1
        if int(row.get("avaliados") or 0) > 0:
            evaluated += 1
        if int(row.get("aceites") or 0) > 0:
            numerator += weight
            accepted_stores.append(store)

    pct = round((numerator / denominator) * 100.0, 1) if denominator > 0 else 0.0
    return {
        "weighted_numerator": numerator,
        "weighted_denominator": denominator,
        "weighted_coverage_pct": pct,
        "stores_total": len(STORE_WEIGHTS),
        "stores_accessible": accessible,
        "stores_with_discovered": discovered,
        "stores_with_evaluated": evaluated,
        "stores_with_accepted": len(accepted_stores),
        "accepted_stores": sorted(accepted_stores),
    }


def detect_degradation(
    current_run: dict[str, Any],
    previous_runs: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Deteta degradação silenciosa quando uma run termina verde mas perde cobertura."""
    warnings: list[dict[str, Any]] = []
    stores_stats = current_run.get("stores") if isinstance(current_run.get("stores"), dict) else {}
    coverage = compute_weighted_coverage(stores_stats)
    total_accepted = int(current_run.get("total_accepted") or 0)

    if coverage["stores_with_accepted"] < 7:
        warnings.append(
            {
                "code": "LOW_ACTIVE_STORES",
                "severity": "warning",
                "message": (
                    f"Apenas {coverage['stores_with_accepted']}/{coverage['stores_total']} "
                    "lojas com ofertas aceites (mínimo operacional: 7)."
                ),
            }
        )

    if total_accepted < 120:
        warnings.append(
            {
                "code": "LOW_TOTAL_ACCEPTED",
                "severity": "warning",
                "message": (
                    f"Apenas {total_accepted} ofertas aceites na run "
                    "(mínimo operacional: 120)."
                ),
            }
        )

    history = [r for r in (previous_runs or []) if isinstance(r, dict)]
    if len(history) >= 2:
        prev2 = history[-2:]
        for store in sorted(TIER1_STORES):
            cur_acc = int(((stores_stats.get(store) or {}).get("aceites")) or 0)
            prev_accs = [
                int((((r.get("stores") or {}).get(store)) or {}).get("aceites") or 0)
                for r in prev2
            ]
            if cur_acc == 0 and all(v == 0 for v in prev_accs):
                warnings.append(
                    {
                        "code": "TIER1_CONSECUTIVE_ZERO",
                        "severity": "warning",
                        "store": store,
                        "message": f"Loja Tier-1 '{store}' com 0 ofertas aceites em 3 runs consecutivas.",
                    }
                )

    if history:
        prev_stores = history[-1].get("stores") if isinstance(history[-1].get("stores"), dict) else {}
        for store in sorted(STORE_WEIGHTS):
            if store in TIER1_STORES:
                continue
            prev_acc = int(((prev_stores.get(store) or {}).get("aceites")) or 0)
            cur_acc = int(((stores_stats.get(store) or {}).get("aceites")) or 0)
            if prev_acc > 0 and cur_acc == 0:
                warnings.append(
                    {
                        "code": "NON_TIER1_NEW_DROP",
                        "severity": "info",
                        "store": store,
                        "message": (
                            f"Loja '{store}' caiu de {prev_acc} para 0 ofertas aceites face à run anterior."
                        ),
                    }
                )

    return warnings


def summarize_run_quality(
    current_run: dict[str, Any],
    previous_runs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Agrega cobertura ponderada C_w e sinais de degradação operacional."""
    coverage = compute_weighted_coverage(current_run.get("stores"))
    warnings = detect_degradation(current_run, previous_runs)
    degraded = any(w.get("severity") in {"warning", "critical"} for w in warnings)
    return {
        "schema_version": 1,
        "coverage": coverage,
        "degradation_warnings": warnings,
        "degraded": degraded,
    }

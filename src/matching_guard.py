from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import median

from version import VERSION


ROOT = Path(__file__).resolve().parent.parent
MATCHING_STATE_PATH = ROOT / "data" / "matching_state.json"
SCHEMA_VERSION = 1
CRITICAL_FIELDS = (
    "cpu_modelo",
    "gpu_modelo",
    "ram_gb",
    "armazenamento_tb",
    "ecra_res",
    "ecra_hz",
)
MARKET_IDENTITY_FIELDS = (
    "market_identity_conflict",
    "market_identity_conflict_identifier",
    "market_identity_conflict_fields",
)

_CAPTURE_ACTIVE = False
_CAPTURED_RECORDS: list[dict] = []
_CAPTURED_MATCHING: dict = {}
_CAPTURED_CONFLICTS: list[dict] = []


def _normal_id(value: object) -> str:
    return "".join(ch.lower() for ch in str(value or "") if ch.isalnum())


def _canonical_cpu_identity(value: object) -> str:
    """Normaliza apenas aliases inequívocos, sem aproximar famílias distintas."""
    text = str(value or "").lower().replace("™", " ").replace("®", " ")
    text = re.sub(r"\b(?:intel|processor|processador)\b", " ", text)
    text = re.sub(r"[_–—]+", "-", text)
    text = re.sub(r"\s+", " ", text).strip()

    # `Core i7-13620H`, `Intel i7 13620H` e `i7-13620h` são o mesmo CPU.
    legacy = re.search(r"\b(?:core\s+)?(i[3579])\s*[- ]?\s*(\d{4,5}[a-z]{0,3})\b", text)
    if legacy:
        return f"{legacy.group(1)}-{legacy.group(2)}"

    # Para Core 7 350 / Core Ultra / Ryzen preservamos a família: isto impede
    # que, por exemplo, `Core 7 350` seja confundido com `Ryzen AI 7 350`.
    return re.sub(r"[\s-]+", " ", text).strip()


def _resolution_dimensions(value: object) -> tuple[int, int] | None:
    values = [int(raw) for raw in re.findall(r"\d{3,4}", str(value or ""))]
    if len(values) < 2:
        return None
    return tuple(sorted(values[:2]))


def _critical_equal(tracker_module, field: str, left: object, right: object) -> bool:
    if field == "cpu_modelo":
        return _canonical_cpu_identity(left) == _canonical_cpu_identity(right)

    if field == "ecra_res":
        left_dims = _resolution_dimensions(left)
        right_dims = _resolution_dimensions(right)
        if left_dims is not None and right_dims is not None:
            return left_dims == right_dims

    comparator = getattr(tracker_module, "_spec_equal", None)
    if callable(comparator):
        return bool(comparator(left, right))
    return str(left).strip().lower() == str(right).strip().lower()


def _market_key(item: dict) -> str | None:
    ean = _normal_id(item.get("ean"))
    if ean:
        return f"ean:{ean}"
    mpn = _normal_id(item.get("mpn"))
    if mpn:
        return f"mpn:{mpn}"
    return None


def _same_strong_identifier(left_item: dict, right_item: dict) -> tuple[str | None, str | None]:
    left_ean = _normal_id(left_item.get("ean"))
    right_ean = _normal_id(right_item.get("ean"))
    if left_ean and left_ean == right_ean:
        return "ean", left_ean
    left_mpn = _normal_id(left_item.get("mpn"))
    right_mpn = _normal_id(right_item.get("mpn"))
    if left_mpn and left_mpn == right_mpn:
        return "mpn", left_mpn
    return None, None


def configuration_conflicts(tracker_module, left_spec: dict, right_spec: dict) -> list[str]:
    conflicts: list[str] = []
    for field in CRITICAL_FIELDS:
        left = left_spec.get(field)
        right = right_spec.get(field)
        if left is None or right is None:
            continue
        if not _critical_equal(tracker_module, field, left, right):
            conflicts.append(field)
    return conflicts


def ambiguous_market_identifiers(tracker_module, records: list[dict]) -> dict[str, list[str]]:
    grouped: dict[str, list[dict]] = {}
    for record in records:
        key = _market_key(record.get("item") or {})
        if key:
            grouped.setdefault(key, []).append(record)

    ambiguous: dict[str, list[str]] = {}
    for key, members in grouped.items():
        fields: set[str] = set()
        for left in range(len(members)):
            for right in range(left + 1, len(members)):
                left_spec = members[left].get("spec") or {}
                right_spec = members[right].get("spec") or {}
                fields.update(configuration_conflicts(tracker_module, left_spec, right_spec))
        if fields:
            ambiguous[key] = sorted(fields)
    return ambiguous


def propagate_exact_os_evidence(
    tracker_module,
    records: list[dict],
    *,
    ambiguous: dict[str, list[str]] | None = None,
) -> dict:
    """Propaga os_status confirmado (windows/none) apenas entre EAN/MPN exatos sem conflito."""
    from purchase_policy import enrich_purchase_specs

    blocked = ambiguous or {}
    for record in records:
        if not isinstance(record, dict):
            continue
        spec = record.get("spec")
        if isinstance(spec, dict) and spec.get("os_source") in {"cross_store_exact_id", "cross_store_conflict"}:
            spec["os_status"] = "unknown"
            spec.pop("os_source", None)
            spec.pop("os_propagated_from_identifier", None)

    eligible_records: list[dict] = []
    for record in records:
        if not isinstance(record, dict):
            continue
        item = record.get("item") or {}
        spec = record.get("spec")
        if not isinstance(spec, dict):
            continue
        ean = _normal_id(item.get("ean"))
        mpn = _normal_id(item.get("mpn"))
        if not (ean or mpn):
            continue
        if (ean and f"ean:{ean}" in blocked) or (mpn and f"mpn:{mpn}" in blocked):
            continue
        eligible_records.append(record)

    n = len(eligible_records)
    parent = list(range(n))

    def find(idx: int) -> int:
        while parent[idx] != idx:
            parent[idx] = parent[parent[idx]]
            idx = parent[idx]
        return idx

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    by_ean: dict[str, list[int]] = {}
    by_mpn: dict[str, list[int]] = {}
    for idx, rec in enumerate(eligible_records):
        item = rec.get("item") or {}
        ean = _normal_id(item.get("ean"))
        mpn = _normal_id(item.get("mpn"))
        if ean:
            by_ean.setdefault(ean, []).append(idx)
        if mpn:
            by_mpn.setdefault(mpn, []).append(idx)

    conflicting_roots: set[int] = set()
    conflict_pairs: list[tuple[int, int]] = []

    def _try_pair(i: int, j: int, *, check_ean_mismatch: bool) -> None:
        li = eligible_records[i].get("item") or {}
        ri = eligible_records[j].get("item") or {}
        if check_ean_mismatch:
            le, re_id = _normal_id(li.get("ean")), _normal_id(ri.get("ean"))
            if le and re_id and le != re_id:
                return
        if configuration_conflicts(
            tracker_module,
            eligible_records[i].get("spec") or {},
            eligible_records[j].get("spec") or {},
        ):
            conflict_pairs.append((i, j))
            return
        union(i, j)

    for indices in by_ean.values():
        for a in range(len(indices)):
            for b in range(a + 1, len(indices)):
                _try_pair(indices[a], indices[b], check_ean_mismatch=False)
    for indices in by_mpn.values():
        for a in range(len(indices)):
            for b in range(a + 1, len(indices)):
                _try_pair(indices[a], indices[b], check_ean_mismatch=True)

    for i, j in conflict_pairs:
        conflicting_roots.add(find(i))
        conflicting_roots.add(find(j))

    grouped: dict[int, list[dict]] = {}
    for idx, rec in enumerate(eligible_records):
        root = find(idx)
        if root in conflicting_roots:
            continue
        grouped.setdefault(root, []).append(rec)

    propagated = 0
    conflicts = 0
    failed_sources = {"price_refresh_failed", "identity_refresh_failed"}
    norm_fn = getattr(getattr(tracker_module, "scraper", None), "norm", None)
    if not callable(norm_fn):
        import scraper as _scraper
        norm_fn = _scraper.norm

    for members in grouped.values():
        stores = {str((m.get("item") or {}).get("loja") or "") for m in members}
        stores.discard("")
        if len(stores) < 2:
            continue

        # Mantém registos com EANs não vazios contraditórios fora da mesma propagação.
        distinct_eans = {_normal_id((m.get("item") or {}).get("ean")) for m in members}
        distinct_eans.discard("")
        if len(distinct_eans) > 1:
            continue

        group_key = next(
            (k for k in (_market_key(m.get("item") or {}) for m in members) if k),
            "exact_id",
        )

        for member in members:
            spec = member["spec"]
            if "os_status" not in spec:
                enrich_purchase_specs(
                    spec,
                    (member.get("item") or {}).get("titulo", ""),
                    [],
                    norm_fn,
                )

        has_local_conflict = any(
            member["spec"].get("os_status") == "conflict"
            and (member.get("item") or {}).get("detail_source") not in failed_sources
            and member["spec"].get("os_source") != "cross_store_conflict"
            for member in members
        )
        confirmed_statuses = {
            member["spec"].get("os_status")
            for member in members
            if member["spec"].get("os_status") in {"windows", "none"}
            and (member.get("item") or {}).get("detail_source") not in failed_sources
            and member["spec"].get("os_source") != "cross_store_exact_id"
        }
        if not has_local_conflict and len(confirmed_statuses) == 1:
            agreed_os = next(iter(confirmed_statuses))
            for member in members:
                spec = member["spec"]
                if spec.get("os_status") in {None, "unknown"}:
                    spec["os_status"] = agreed_os
                    spec["os_source"] = "cross_store_exact_id"
                    spec["os_propagated_from_identifier"] = group_key
                    propagated += 1
        elif has_local_conflict or len(confirmed_statuses) > 1:
            for member in members:
                spec = member["spec"]
                if spec.get("os_status") in {None, "unknown"}:
                    spec["os_status"] = "conflict"
                    spec["os_source"] = "cross_store_conflict"
                    conflicts += 1

    return {"propagated": propagated, "conflicts": conflicts}


def _conflict_row(left_item: dict, right_item: dict, result: dict) -> dict:
    return {
        "level": result.get("level"),
        "reason": result.get("reason"),
        "fields": list(result.get("conflicting_fields") or []),
        "identifier_type": result.get("identifier_type"),
        "identifier": result.get("identifier"),
        "left_store": left_item.get("loja"),
        "left_url": left_item.get("url"),
        "left_title": left_item.get("titulo"),
        "right_store": right_item.get("loja"),
        "right_url": right_item.get("url"),
        "right_title": right_item.get("titulo"),
    }


def _identity_key(tracker_module, record: dict) -> str:
    item = record.get("item") or {}
    spec = record.get("spec") or {}
    for field in ("ean", "mpn"):
        value = _normal_id(item.get(field))
        if value:
            return f"{field}:{value}"
    return str(tracker_module.configuration_signature(item, spec))


def evaluate_cross_store_dispersion(
    tracker_module,
    records: list[dict],
    *,
    settings: dict | None = None,
) -> dict[str, dict]:
    """Calcula a dispersão de preços entre lojas para o mesmo EAN/MPN sem conflitos técnicos."""
    cfg = settings or {}
    ambiguous = ambiguous_market_identifiers(tracker_module, records)
    grouped: dict[str, list[dict]] = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        item = record.get("item") or {}
        spec = record.get("spec")
        if isinstance(spec, dict):
            spec.pop("cross_store_context", None)
        if isinstance(item, dict):
            item.pop("cross_store_context", None)
        key = _market_key(item)
        if not key or key in ambiguous or item.get("preco") is None:
            continue
        grouped.setdefault(key, []).append(record)

    summary_by_key: dict[str, dict] = {}
    for key, members in grouped.items():
        store_prices: dict[str, float] = {}
        for member in members:
            item = member.get("item") or {}
            store = str(item.get("loja") or "").strip()
            if not store or item.get("preco") is None:
                continue
            price = float(item["preco"])
            if store not in store_prices or price < store_prices[store]:
                store_prices[store] = price

        if len(store_prices) < 2:
            for member in members:
                single_ctx = {
                    "available": False,
                    "identity": key,
                    "store_count": len(store_prices),
                    "competitiveness": "SINGLE_STORE",
                }
                if isinstance(member.get("spec"), dict):
                    member["spec"]["cross_store_context"] = single_ctx
                if isinstance(member.get("item"), dict):
                    member["item"]["cross_store_context"] = single_ctx
            continue

        best_store, best_price = min(store_prices.items(), key=lambda kv: (kv[1], kv[0]))
        worst_store, worst_price = max(store_prices.items(), key=lambda kv: (kv[1], kv[0]))
        peer_median = round(float(median(store_prices.values())), 2)
        spread_eur = round(worst_price - best_price, 2)
        spread_pct = round((spread_eur / best_price * 100.0) if best_price > 0 else 0.0, 2)
        tolerance = max(float(cfg.get("price_confirmation_tolerance_eur", 5.0)), best_price * 0.005)

        group_info = {
            "identity": key,
            "store_count": len(store_prices),
            "stores": sorted(store_prices.keys()),
            "best_store": best_store,
            "best_price": round(best_price, 2),
            "peer_median_price": peer_median,
            "worst_store": worst_store,
            "worst_price": round(worst_price, 2),
            "spread_eur": spread_eur,
            "spread_pct": spread_pct,
        }
        summary_by_key[key] = group_info

        for member in members:
            item = member.get("item") or {}
            spec = member.get("spec")
            offer_price = float(item.get("preco") or best_price)
            delta_eur = round(offer_price - best_price, 2)
            delta_pct = round((delta_eur / best_price * 100.0) if best_price > 0 else 0.0, 2)
            is_cheapest = bool(offer_price <= best_price + tolerance)
            if is_cheapest and spread_eur > tolerance:
                comp = "MARKET_LEADER"
            elif offer_price > peer_median + tolerance:
                comp = "UNCOMPETITIVE_VS_PEERS"
            else:
                comp = "MARKET_ALIGNED"

            ctx = {
                "available": True,
                **group_info,
                "delta_vs_best_eur": delta_eur,
                "delta_vs_best_pct": delta_pct,
                "is_cheapest_store": is_cheapest,
                "competitiveness": comp,
            }
            if isinstance(spec, dict):
                spec["cross_store_context"] = ctx
            if isinstance(item, dict):
                item["cross_store_context"] = ctx

    return summary_by_key


def _identity_summary(tracker_module, records: list[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = {}
    for record in records:
        grouped.setdefault(_identity_key(tracker_module, record), []).append(record)

    rows: list[dict] = []
    for key, members in grouped.items():
        offers = []
        store_prices: dict[str, float] = {}
        for member in members:
            item = member.get("item") or {}
            spec = member.get("spec") or {}
            store = item.get("loja")
            price = item.get("preco")
            if store and price is not None:
                p_val = float(price)
                if str(store) not in store_prices or p_val < store_prices[str(store)]:
                    store_prices[str(store)] = p_val
            offers.append({
                "store": store, "url": item.get("url"), "title": item.get("titulo"),
                "price": price, "ean": item.get("ean"), "mpn": item.get("mpn"),
                "cpu": spec.get("cpu_modelo"), "gpu": spec.get("gpu_modelo") or spec.get("gpu_tipo"),
                "ram_gb": spec.get("ram_gb"), "storage_tb": spec.get("armazenamento_tb"),
                "resolution": spec.get("ecra_res"), "refresh_hz": spec.get("ecra_hz"),
            })
        entry = {
            "identity": key,
            "stores": sorted({str(row.get("store")) for row in offers if row.get("store")}),
            "offers": offers,
        }
        if len(store_prices) >= 2:
            best_store, best_price = min(store_prices.items(), key=lambda kv: (kv[1], kv[0]))
            worst_price = max(store_prices.values())
            spread_eur = round(worst_price - best_price, 2)
            entry["best_store"] = best_store
            entry["best_price"] = round(best_price, 2)
            entry["peer_median_price"] = round(float(median(store_prices.values())), 2)
            entry["spread_eur"] = spread_eur
            entry["spread_pct"] = round((spread_eur / best_price * 100.0) if best_price > 0 else 0.0, 2)
        rows.append(entry)
    rows.sort(key=lambda row: (-len(row["stores"]), row["identity"]))
    return rows


def build_matching_state(tracker_module, records: list[dict], matching: dict, conflicts: list[dict]) -> dict:
    identities = _identity_summary(tracker_module, records)
    return {
        "schema_version": SCHEMA_VERSION,
        "tracker_version": VERSION,
        "generated_at": tracker_module.now_iso(),
        "source": "current_run_records",
        "records_considered": len(records),
        "identity_count": len(identities),
        "exact_pairs": int(matching.get("exact_pairs", 0)),
        "strong_pairs": int(matching.get("strong_pairs", 0)),
        "probable_pairs": int(matching.get("probable_pairs", 0)),
        "conflicting_pairs": int(matching.get("conflicting_pairs", 0)),
        "identities": identities,
        "cross_store_groups": list(matching.get("groups") or []),
        "probable_review": list(matching.get("probable_review") or []),
        "conflicts": conflicts,
    }


def _save(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def install(tracker_module) -> None:
    if getattr(tracker_module, "_MATCHING_GUARD_INSTALLED", False):
        return

    base_match = tracker_module.match_configurations
    base_build = tracker_module.build_cross_store_matches
    base_market_evidence = tracker_module.apply_exact_market_price_evidence
    base_main = tracker_module.main

    def match_configurations(left_item: dict, left_spec: dict, right_item: dict, right_spec: dict) -> dict:
        identifier_type, identifier = _same_strong_identifier(left_item, right_item)
        if identifier_type:
            conflicts = configuration_conflicts(tracker_module, left_spec, right_spec)
            if conflicts:
                result = {
                    "level": "NAO_FUNDIR",
                    "reason": "identificador forte contradiz configuração técnica",
                    "identifier_type": identifier_type,
                    "identifier": identifier,
                    "conflicting_fields": conflicts,
                }
                if _CAPTURE_ACTIVE:
                    _CAPTURED_CONFLICTS.append(_conflict_row(left_item, right_item, result))
                return result
        result = base_match(left_item, left_spec, right_item, right_spec)
        if _CAPTURE_ACTIVE and result.get("level") == "NAO_FUNDIR":
            _CAPTURED_CONFLICTS.append(_conflict_row(left_item, right_item, result))
        return result

    def apply_exact_market_price_evidence(records: list[dict], settings: dict) -> dict:
        ambiguous = ambiguous_market_identifiers(tracker_module, records)
        for record in records:
            spec = record.get("spec") or {}
            for field in MARKET_IDENTITY_FIELDS:
                spec.pop(field, None)

        if not ambiguous:
            summary = base_market_evidence(records, settings)
            os_summary = propagate_exact_os_evidence(tracker_module, records, ambiguous=ambiguous)
            evaluate_cross_store_dispersion(tracker_module, records, settings=settings)
            if isinstance(summary, dict):
                summary["os_propagated_offers"] = os_summary["propagated"]
                summary["os_conflict_offers"] = os_summary["conflicts"]
            return summary

        sentinel = object()
        backups: list[tuple[dict, object, object]] = []
        affected = 0
        for record in records:
            item = record.get("item") or {}
            spec = record.get("spec") or {}
            key = _market_key(item)
            if key not in ambiguous:
                continue
            backups.append((item, item.get("ean", sentinel), item.get("mpn", sentinel)))
            item["ean"] = None
            item["mpn"] = None
            spec["market_identity_conflict"] = True
            spec["market_identity_conflict_identifier"] = key
            spec["market_identity_conflict_fields"] = ambiguous[key]
            affected += 1

        try:
            summary = base_market_evidence(records, settings)
        finally:
            for item, ean, mpn in backups:
                if ean is sentinel:
                    item.pop("ean", None)
                else:
                    item["ean"] = ean
                if mpn is sentinel:
                    item.pop("mpn", None)
                else:
                    item["mpn"] = mpn

        os_summary = propagate_exact_os_evidence(tracker_module, records, ambiguous=ambiguous)
        evaluate_cross_store_dispersion(tracker_module, records, settings=settings)
        summary = dict(summary or {})
        summary["identity_conflicts"] = len(ambiguous)
        summary["identity_conflict_offers"] = affected
        summary["os_propagated_offers"] = os_summary["propagated"]
        summary["os_conflict_offers"] = os_summary["conflicts"]
        tracker_module.LOGGER.warning(
            "Identidade cross-store contraditória | ids=%d | ofertas=%d | evidência de mercado bloqueada",
            len(ambiguous), affected,
        )
        return summary

    def build_cross_store_matches(records: list[dict]) -> dict:
        global _CAPTURE_ACTIVE, _CAPTURED_RECORDS, _CAPTURED_MATCHING, _CAPTURED_CONFLICTS
        _CAPTURED_RECORDS = list(records)
        _CAPTURED_CONFLICTS = []
        _CAPTURE_ACTIVE = True
        try:
            result = base_build(records)
        finally:
            _CAPTURE_ACTIVE = False
        _CAPTURED_MATCHING = dict(result)
        return result

    def main():
        global _CAPTURED_RECORDS, _CAPTURED_MATCHING, _CAPTURED_CONFLICTS
        _CAPTURED_RECORDS = []
        _CAPTURED_MATCHING = {}
        _CAPTURED_CONFLICTS = []
        run = base_main()
        if _CAPTURED_MATCHING:
            state = build_matching_state(tracker_module, _CAPTURED_RECORDS, _CAPTURED_MATCHING, list(_CAPTURED_CONFLICTS))
            _save(MATCHING_STATE_PATH, state)
            if isinstance(run, dict):
                run["matching_state_records"] = state["records_considered"]
                run["matching_state_identities"] = state["identity_count"]
                run["matching_state_conflicts"] = len(state["conflicts"])
            tracker_module.LOGGER.info(
                "Matching state | registos=%d | identidades=%d | conflitos=%d | ficheiro=%s",
                state["records_considered"], state["identity_count"], len(state["conflicts"]), MATCHING_STATE_PATH.name,
            )
        return run

    tracker_module.match_configurations = match_configurations
    tracker_module.apply_exact_market_price_evidence = apply_exact_market_price_evidence
    tracker_module.build_cross_store_matches = build_cross_store_matches
    tracker_module.main = main
    tracker_module._MATCHING_GUARD_INSTALLED = True

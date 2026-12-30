from __future__ import annotations

import os

from bs4 import BeautifulSoup

from price_guard import page_price_evidence


_STRONG_IDENTITIES = {
    "STRONG_URL_EAN": "ean",
    "STRONG_URL_MPN": "mpn",
    "STRONG_URL_SKU": "sku",
}


def _close(left: float, right: float, settings: dict) -> bool:
    abs_tol = float(settings.get("price_confirmation_tolerance_eur", 5.0))
    pct_tol = float(settings.get("price_confirmation_tolerance_pct", 1.5)) / 100.0
    return abs(float(left) - float(right)) <= max(
        abs_tol,
        max(float(left), float(right)) * pct_tol,
    )


def _validate_row(row: dict, *, store: str, tracker_module, settings: dict) -> tuple[dict | None, str]:
    """Confirma identidade forte + preço diretamente na ficha do produto."""
    url = str(row.get("url") or "").strip()
    identity_status = str(row.get("identity_status") or "")
    identity_field = _STRONG_IDENTITIES.get(identity_status)
    expected_identity = str(row.get(identity_field) or "").strip() if identity_field else ""
    if not url or not identity_field or not expected_identity:
        return None, "identity_not_strong"
    if not tracker_module.budget_available(store) or not tracker_module.consume_request(store):
        return None, "request_budget_exhausted"

    profile = "chrome131"
    method = "search_index:live_validation"
    try:
        response = tracker_module.requests.get(
            url,
            timeout=max(2.0, float(settings.get("search_index_live_timeout_s", 7.0))),
            impersonate=profile,
            headers=tracker_module.headers(profile),
            allow_redirects=True,
        )
    except Exception:
        tracker_module.record_learning(store, profile, "request_error", method)
        return None, "request_error"

    code = int(getattr(response, "status_code", 0) or 0)
    if not 200 <= code < 300:
        tracker_module.record_learning(
            store,
            profile,
            "blocked" if code in {403, 429} else f"http_{code}" if code else "no_response",
            method,
        )
        return None, f"http_{code}" if code else "no_response"

    tracker_module.record_learning(store, profile, "success", method)
    soup = BeautifulSoup(getattr(response, "text", "") or "", "html.parser")
    try:
        identifiers = tracker_module.page_identifiers(soup) or {}
    except Exception:
        identifiers = {}
    structured = {}
    jl_fn = getattr(tracker_module, "jsonld_primary_product", None)
    if callable(jl_fn):
        try:
            structured = jl_fn(soup, url, str(row.get("title") or "")) or {}
        except Exception:
            structured = {}
    visible_id = str(identifiers.get(identity_field) or "").strip()
    structured_id = str(structured.get(identity_field) or "").strip()
    if identity_field == "mpn":
        visible_id = visible_id.upper()
        structured_id = structured_id.upper()
        expected_identity = expected_identity.upper()
    visible_matches = bool(visible_id and visible_id == expected_identity)
    structured_matches = bool(structured_id and structured_id == expected_identity)
    if not (visible_matches or structured_matches):
        return None, "identity_mismatch"

    evidence = page_price_evidence(soup, tracker_module.scraper, settings)
    if str(evidence.get("confidence") or "").upper() != "HIGH" or evidence.get("price") is None:
        return None, "price_not_high"

    live_price = float(evidence["price"])
    if structured_matches and structured.get("preco") is not None:
        try:
            if not _close(live_price, float(structured["preco"]), settings):
                return None, "structured_price_conflict"
        except (TypeError, ValueError):
            return None, "structured_price_conflict"

    hint = row.get("price_hint")
    if hint is not None:
        try:
            if not _close(live_price, float(hint), settings):
                return None, "index_hint_conflict"
        except (TypeError, ValueError):
            return None, "invalid_hint"

    title = str((structured.get("titulo") if structured_matches else None) or row.get("title") or "")[:260]
    candidate = {
        "loja": store,
        "titulo": title,
        "preco": live_price,
        "url": url,
        identity_field: expected_identity,
        "detail_source": "search_index_live_validation",
        "discovery_sources": ["search_index", "live_product_page"],
        "identity_source": "product_url+live_page",
        "identity_checked_at": tracker_module.now_iso() if hasattr(tracker_module, "now_iso") else None,
        "price_validation_sources": list(evidence.get("sources") or []),
        "price_page_confidence": "HIGH",
    }
    if structured_matches and structured.get("stock") is not None:
        candidate["stock"] = structured["stock"]
    for extra_field in ("ean", "mpn", "sku"):
        value = (
            (structured.get(extra_field) if structured_matches else None)
            or (identifiers.get(extra_field) if visible_matches else None)
        )
        if value and not candidate.get(extra_field):
            candidate[extra_field] = str(value).strip()
    return candidate, "validated"


def install(tracker_module) -> None:
    """Promove apenas search-index com identidade forte + ficha live HIGH confirmada."""
    if getattr(tracker_module, "_SEARCH_INDEX_LIVE_VALIDATION_GUARD_INSTALLED", False):
        return

    base_scan_store = tracker_module.scan_store

    def scan_store(cat: dict, config: dict, settings: dict):
        items, stat = base_scan_store(cat, config, settings)
        search = stat.get("search_index") if isinstance(stat, dict) else None
        watch = search.get("watchlist") if isinstance(search, dict) else None
        if not isinstance(watch, list) or not watch:
            return items, stat

        store = str(cat.get("loja") or "")
        if not store:
            return items, stat

        known = {str(item.get("url") or "") for item in items if isinstance(item, dict)}
        base_limit = max(0, int(settings.get("search_index_live_validation_limit", 3)))
        residential = os.getenv("LAPINTEL_RESIDENTIAL_ACCESS", "").strip().lower() in {"1", "true", "yes"}
        limit = max(12, base_limit) if residential else base_limit
        attempts = 0
        validated = 0
        outcomes: dict[str, int] = {}

        ordered = sorted(
            [row for row in watch if isinstance(row, dict)],
            key=lambda row: (
                str(row.get("identity_status") or "") not in _STRONG_IDENTITIES,
                not bool(row.get("consensus")),
                row.get("price_hint") is None,
                float(row.get("price_hint") or 99999),
            ),
        )
        for row in ordered:
            if attempts >= limit:
                break
            url = str(row.get("url") or "")
            if (
                not url
                or url in known
                or str(row.get("identity_status") or "") not in _STRONG_IDENTITIES
            ):
                continue
            attempts += 1
            candidate, outcome = _validate_row(
                row,
                store=store,
                tracker_module=tracker_module,
                settings=settings,
            )
            outcomes[outcome] = int(outcomes.get(outcome, 0)) + 1
            row["live_validation_status"] = outcome
            if not candidate:
                continue
            row["price_status"] = "LIVE_HIGH"
            row["live_price"] = candidate["preco"]
            row["price_validation_sources"] = candidate["price_validation_sources"]
            items.append(candidate)
            known.add(url)
            validated += 1

        search["live_validation"] = {
            "attempts": attempts,
            "validated": validated,
            "outcomes": outcomes,
        }
        stat["candidatos"] = len(items)
        if hasattr(tracker_module, "LOGGER"):
            tracker_module.LOGGER.info(
                "Search index live | %s | tentativas=%d | validados=%d | outcomes=%s",
                store,
                attempts,
                validated,
                outcomes,
            )
        return items, stat

    tracker_module.scan_store = scan_store
    tracker_module._SEARCH_INDEX_LIVE_VALIDATION_GUARD_INSTALLED = True

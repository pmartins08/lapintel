"""Explicit purchase constraints; never infer an OS or keyboard from a SKU."""
import re


def enrich_purchase_specs(spec, title, pairs, norm):
    os_evidence = [norm(title)]
    keyboard_evidence = [norm(title)]
    for key, label, value, *_ in pairs:
        if key == 'os':
            os_evidence.append(norm(value))
        if key == 'keyboard':
            keyboard_evidence.append(norm(value))
    missing = any(
        re.search(
            r'\b(?:sem\s+(?:sistema(?:\s+operativ[oa]|\s+operacional)?|s[ .]?o)|no[ -]?os|without[ -]?os|'
            r'no\s+operating\s+system|without\s+operating\s+system|sistema\s+operativ[oa]\s+nao\s+incluid[oa]|'
            r'freedos|free[ -]?dos|dos)\b|'
            r'(?:^|[\s|/])s/\s*(?:so|s\.?o\.?|sistema(?:\s+operativ[oa])?)(?:$|[\s|/])|'
            r'\b(?:nao\s+incluid[oa]|nenhum)\b',
            text,
        )
        for text in os_evidence
    )
    windows = any(
        re.search(
            r'\b(?:windows\s*(?:10|11)?|win\s*1[01](?:\s*(?:home|pro))?|w1[01](?:\s*(?:home|pro|h|p))?)\b',
            text,
        )
        for text in os_evidence
    )
    spec['os_status'] = 'conflict' if missing and windows else 'none' if missing else 'windows' if windows else 'unknown'
    # Explicit Spanish only: English/unknown/PT are not excluded.
    if any(re.search(r'\b(?:espanhol|espanol|spanish)\b', text) for text in keyboard_evidence):
        spec['keyboard_layout'] = 'es'
    return spec


def installation_cost(spec, settings):
    return max(0.0, float(settings.get('windows_installation_cost_eur', 110.0))) if spec.get('os_status') == 'none' else 0.0


def total_cost(price, installation):
    return round(float(price) + float(installation), 2)

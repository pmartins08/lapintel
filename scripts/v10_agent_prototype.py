#!/usr/bin/env python3
"""Protótipo da arquitetura LapIntel V10 baseada no Google Antigravity SDK.

Demonstra:
- Schemas estruturados (`LaptopSpecExtraction` e `DealDecision`) para extração
  técnica (TGP, brilho SDR, gamut, SO tri-state, layout) e decisão de compra;
- Orquestrador (`Coordinator Agent`) com subagentes (`spec_extractor` e
  `deal_auditor`) via `allowed_subagents` e `max_subagent_depth`;
- Execução híbrida: Cloud (`LocalAgentConfig`), On-Device gratuito via LiteRT
  (`LiteRTAgentConfig`) ou servidor local OpenAI-compatível (`LocalOpenAIAgentConfig`);
- Limites operacionais e de tokens (`BudgetConfig` + inspeção de `StopReason`);
- Triggers periódicos (`every`) e persistência de sessão (`save_dir`);
- Modo `--dry-run` seguro para validação e CI sem necessidade de pacotes externos.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Literal

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

try:
    import agent_contracts  # type: ignore[import-not-found]
    HAS_CANONICAL_CONTRACTS = True
except ImportError:
    agent_contracts = None  # type: ignore[assignment]
    HAS_CANONICAL_CONTRACTS = False

try:
    import historical_guard  # type: ignore[import-not-found]
    import matching_guard  # type: ignore[import-not-found]
except ImportError:
    historical_guard = None  # type: ignore[assignment]
    matching_guard = None  # type: ignore[assignment]

try:
    import tracker as _tracker_mod  # type: ignore[import-not-found]
except ImportError:
    _tracker_mod = None  # type: ignore[assignment]

try:
    import pydantic  # type: ignore[import-not-found]

    HAS_PYDANTIC = True
except ImportError:
    pydantic = None  # type: ignore[assignment]
    HAS_PYDANTIC = False

try:
    from google.antigravity import (  # type: ignore[import-not-found]
        Agent,
        LiteRTAgentConfig,
        LocalAgentConfig,
        LocalOpenAIAgentConfig,
        types,
    )
    from google.antigravity.triggers import (  # type: ignore[import-not-found]
        TriggerContext,
        every,
    )

    HAS_ANTIGRAVITY_SDK = True
except ImportError:
    Agent = None  # type: ignore[assignment]
    LiteRTAgentConfig = None  # type: ignore[assignment]
    LocalAgentConfig = None  # type: ignore[assignment]
    LocalOpenAIAgentConfig = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]
    TriggerContext = Any  # type: ignore[assignment,misc]
    every = None  # type: ignore[assignment]
    HAS_ANTIGRAVITY_SDK = False


# =============================================================================
# 1. Schemas Estruturados (Pydantic quando disponível; fallback dataclass no CI)
# =============================================================================

OSStatusType = Literal["included", "none_or_freedos", "unknown"]
TierType = Literal["Diamante", "Ouro", "Prata", "Bronze", "Sem Tier"]

if HAS_PYDANTIC:

    class LaptopSpecExtraction(pydantic.BaseModel):
        """Especificações técnicas extraídas e verificadas ao nível do SKU/MPN."""

        store: str
        sku_or_mpn: str
        ean: str | None = None
        brand: str
        model_name: str
        listed_price_eur: float
        promo_discount_eur: float = 0.0
        gpu_model: str
        gpu_tgp_watts: int | None = None
        display_nits: int | None = None
        color_gamut_srgb_pct: int | None = None
        ram_gb: int
        storage_gb: int
        battery_wh: float | None = None
        weight_kg: float | None = None
        os_status: OSStatusType = "unknown"
        keyboard_layout: str = "PT"
        is_new_condition: bool = True
        in_stock_confirmed: bool = False

    class DealDecision(pydantic.BaseModel):
        """Decisão final auditada para uma oportunidade LapIntel V10."""

        spec: LaptopSpecExtraction
        effective_price_eur: float
        os_install_surcharge_eur: float
        eligible: bool
        ineligibility_reason: str | None = None
        value_score: float
        tier: TierType
        should_notify_ntfy: bool
        audit_summary: str
        artificial_discount: bool = False
        promotion_authenticity: str = "UNVERIFIED_HISTORY"
        cross_store_best_store: str | None = None
        cross_store_best_price: float | None = None
        cross_store_competitiveness: str = "SINGLE_STORE"

else:

    @dataclass
    class LaptopSpecExtraction:  # type: ignore[no-redef]
        """Fallback de especificações técnicas quando Pydantic não está instalado."""

        store: str
        sku_or_mpn: str
        brand: str
        model_name: str
        listed_price_eur: float
        gpu_model: str
        ram_gb: int
        storage_gb: int
        ean: str | None = None
        promo_discount_eur: float = 0.0
        gpu_tgp_watts: int | None = None
        display_nits: int | None = None
        color_gamut_srgb_pct: int | None = None
        battery_wh: float | None = None
        weight_kg: float | None = None
        os_status: OSStatusType = "unknown"
        keyboard_layout: str = "PT"
        is_new_condition: bool = True
        in_stock_confirmed: bool = False

    @dataclass
    class DealDecision:  # type: ignore[no-redef]
        """Fallback da decisão final quando Pydantic não está instalado."""

        spec: LaptopSpecExtraction
        effective_price_eur: float
        os_install_surcharge_eur: float
        eligible: bool
        value_score: float
        tier: TierType
        should_notify_ntfy: bool
        audit_summary: str
        artificial_discount: bool = False
        promotion_authenticity: str = "UNVERIFIED_HISTORY"
        cross_store_best_store: str | None = None
        cross_store_best_price: float | None = None
        cross_store_competitiveness: str = "SINGLE_STORE"
        ineligibility_reason: str | None = None


# =============================================================================
# 2. Políticas e Ferramenta Determinística de Avaliação (Custom Tool V10)
# =============================================================================

PREFERRED_BUDGET_EUR = 1400.0
MAX_BUDGET_EUR = 1600.0
NO_OS_SURCHARGE_EUR = 110.0
ALLOWED_BRANDS = {"asus", "lenovo", "hp", "acer", "gigabyte"}


def evaluate_laptop_deal_v10(
    store: str,
    sku_or_mpn: str,
    brand: str,
    model_name: str,
    listed_price_eur: float,
    gpu_model: str,
    ram_gb: int,
    storage_gb: int,
    promo_discount_eur: float = 0.0,
    gpu_tgp_watts: int | None = None,
    display_nits: int | None = None,
    color_gamut_srgb_pct: int | None = None,
    battery_wh: float | None = None,
    weight_kg: float | None = None,
    os_status: str = "unknown",
    keyboard_layout: str = "PT",
    is_new_condition: bool = True,
    in_stock_confirmed: bool = False,
    historical_bonus_pts: float = 0.0,
    artificial_discount: bool = False,
    peer_best_store: str | None = None,
    peer_best_price_eur: float | None = None,
) -> str:
    """Calcula a elegibilidade, custo total e Value V9/V10 para um portátil.

    Aplica estritamente os guardrails do LapIntel PT:
    - Apenas artigos novos e com stock confirmado;
    - Exclusão de teclados espanhóis ('ES') e marcas fora da política;
    - Sobretaxa de +110 € quando Sem SO / FreeDOS explícito;
    - Orçamento máximo de 1.600 € (incluindo instalação de SO);
    - Tier Diamante >= 120.0 (único que ativa notificação NTFY).

    Args:
        store: Nome da loja portuguesa.
        sku_or_mpn: Referência exata do fabricante (MPN/SKU).
        brand: Marca do portátil.
        model_name: Designação comercial do modelo.
        listed_price_eur: Preço listado na loja em euros.
        gpu_model: Modelo da GPU dedicada ou integrada.
        ram_gb: Memória RAM em GB.
        storage_gb: Armazenamento SSD em GB.
        promo_discount_eur: Desconto promocional confirmado no carrinho.
        gpu_tgp_watts: TGP confirmado da GPU em Watts (opcional).
        display_nits: Brilho SDR confirmado em nits (opcional).
        color_gamut_srgb_pct: Cobertura sRGB em percentagem (opcional).
        battery_wh: Capacidade da bateria em Wh (opcional).
        weight_kg: Peso em kg (opcional).
        os_status: Estado do SO ('included', 'none_or_freedos' ou 'unknown').
        keyboard_layout: Idioma do teclado (ex.: 'PT', 'EN', 'ES').
        is_new_condition: True se artigo novo (não recondicionado/usado).
        in_stock_confirmed: True se disponibilidade imediata confirmada.
        historical_bonus_pts: Bónus histórico validado (0.0 a 5.0 pontos).
        artificial_discount: True quando o histórico deteta falso saldo / campanha artificial.
        peer_best_store: Melhor loja concorrente identificada para o mesmo modelo (opcional).
        peer_best_price_eur: Melhor preço de par concorrente para o mesmo modelo (opcional).
    """
    surcharge = NO_OS_SURCHARGE_EUR if os_status == "none_or_freedos" else 0.0
    net_price = round(max(0.0, listed_price_eur - promo_discount_eur), 2)
    effective_price = round(net_price + surcharge, 2)

    if artificial_discount:
        promotion_authenticity = "ARTIFICIAL_DISCOUNT"
    elif historical_bonus_pts > 0.0:
        promotion_authenticity = "GENUINE_DISCOUNT"
    else:
        promotion_authenticity = "UNVERIFIED_HISTORY"

    best_store_out = peer_best_store
    best_price_out = round(float(peer_best_price_eur), 2) if peer_best_price_eur is not None else None
    if best_store_out and best_price_out is not None:
        tolerance = max(5.0, best_price_out * 0.005)
        if net_price < best_price_out - tolerance:
            competitiveness = "MARKET_LEADER"
            best_store_out = store
            best_price_out = net_price
        elif net_price <= best_price_out + tolerance:
            competitiveness = "MARKET_LEADER" if best_store_out == store else "MARKET_ALIGNED"
        else:
            competitiveness = "UNCOMPETITIVE_VS_PEERS"
    else:
        competitiveness = "SINGLE_STORE"

    reasons: list[str] = []
    if not is_new_condition:
        reasons.append("Artigo usado, recondicionado ou de exposição excluído.")
    if not in_stock_confirmed:
        reasons.append("Sem stock confirmado (sem tier, ranking ou alerta).")
    if keyboard_layout.strip().upper() in {"ES", "ESP", "SPANISH", "ESPANHOL"}:
        reasons.append("Teclado espanhol explicitamente identificado excluído.")
    if brand.strip().lower() not in ALLOWED_BRANDS:
        reasons.append(f"Marca '{brand}' fora da política permitida.")
    if effective_price > MAX_BUDGET_EUR:
        reasons.append(
            f"Custo efetivo ({effective_price:.2f} €) excede o máximo de {MAX_BUDGET_EUR:.0f} €."
        )

    if reasons:
        payload = {
            "store": store,
            "sku_or_mpn": sku_or_mpn,
            "effective_price_eur": effective_price,
            "os_install_surcharge_eur": surcharge,
            "eligible": False,
            "ineligibility_reason": " ".join(reasons),
            "value_score": 0.0,
            "tier": "Sem Tier",
            "should_notify_ntfy": False,
            "artificial_discount": bool(artificial_discount),
            "promotion_authenticity": promotion_authenticity,
            "cross_store_best_store": best_store_out,
            "cross_store_best_price": best_price_out,
            "cross_store_competitiveness": competitiveness,
        }
        return json.dumps(payload, ensure_ascii=False)

    # Pontuação base técnica e gaming alinhada com os pesos V9/V10
    gpu_upper = gpu_model.upper()
    if "4070" in gpu_upper or "5070" in gpu_upper:
        gaming_score = 92.0
    elif "4060" in gpu_upper or "5060" in gpu_upper:
        gaming_score = 84.0
    elif "4050" in gpu_upper:
        gaming_score = 72.0
    else:
        gaming_score = 60.0

    if gpu_tgp_watts is not None:
        if gpu_tgp_watts >= 115:
            gaming_score += 8.0
        elif gpu_tgp_watts < 75:
            gaming_score -= 8.0

    base_value = 78.0
    if ram_gb >= 32:
        base_value += 10.0
    elif ram_gb >= 16:
        base_value += 5.0

    if storage_gb >= 1000:
        base_value += 6.0

    if display_nits is not None and display_nits >= 350:
        base_value += 5.0
    if color_gamut_srgb_pct is not None and color_gamut_srgb_pct >= 100:
        base_value += 5.0
    if battery_wh is not None and battery_wh >= 75:
        base_value += 3.0
    if weight_kg is not None and weight_kg <= 2.3:
        base_value += 3.0
    if os_status == "unknown":
        base_value -= 4.0

    # Progressão de preço face ao orçamento preferencial (1.400 €)
    price_delta = PREFERRED_BUDGET_EUR - effective_price
    price_adjustment = max(-15.0, min(18.0, price_delta / 25.0))
    base_value += price_adjustment

    clamped_history = 0.0 if artificial_discount else max(0.0, min(5.0, historical_bonus_pts))
    unified_value = round(
        min(150.0, (0.80 * base_value) + (0.30 * gaming_score) + clamped_history),
        2,
    )

    if unified_value >= 120.0:
        tier: TierType = "Diamante"
    elif unified_value >= 110.0:
        tier = "Ouro"
    elif unified_value >= 90.0:
        tier = "Prata"
    elif unified_value >= 70.0:
        tier = "Bronze"
    else:
        tier = "Sem Tier"

    os_note = (
        "SO incluído"
        if os_status == "included"
        else (
            f"Sem SO (+{NO_OS_SURCHARGE_EUR:.0f} € aplicados)"
            if os_status == "none_or_freedos"
            else "SO desconhecido (incerteza sinalizada)"
        )
    )
    summary_notes: list[str] = []
    if artificial_discount:
        summary_notes.append("Falso saldo detetado (bónus histórico bloqueado)")
    if best_store_out and best_price_out is not None:
        summary_notes.append(f"Concorrência: {competitiveness} vs {best_store_out} {best_price_out:.2f} €")
    notes_suffix = f" | {'; '.join(summary_notes)}" if summary_notes else ""
    summary = (
        f"[{tier}] {brand} {model_name} ({sku_or_mpn}) na {store}: "
        f"{effective_price:.2f} € ({os_note}) -> Value {unified_value:.2f}{notes_suffix}"
    )

    payload = {
        "store": store,
        "sku_or_mpn": sku_or_mpn,
        "effective_price_eur": effective_price,
        "os_install_surcharge_eur": surcharge,
        "eligible": True,
        "ineligibility_reason": None,
        "value_score": unified_value,
        "tier": tier,
        "should_notify_ntfy": tier == "Diamante",
        "audit_summary": summary,
        "artificial_discount": bool(artificial_discount),
        "promotion_authenticity": promotion_authenticity,
        "cross_store_best_store": best_store_out,
        "cross_store_best_price": best_price_out,
        "cross_store_competitiveness": competitiveness,
    }
    return json.dumps(payload, ensure_ascii=False)


# =============================================================================
# 3. Construtor da Arquitetura Multi-Agente (Google Antigravity SDK)
# =============================================================================

SYSTEM_INSTRUCTIONS_V10 = """És o Coordinator Agent do LapIntel V10 (Portugal).
O teu objetivo é analisar oportunidades de portáteis no mercado português sem
quebrar nenhum guardrail da política:
1. Delega no subagente 'spec_extractor' a normalização das especificações técnicas
   (TGP, brilho SDR, sRGB, SO tri-state, teclado e MPN/EAN).
2. Delega no subagente 'deal_auditor' ou invoca a ferramenta 'evaluate_laptop_deal_v10'
   para validar elegibilidade, sobretaxa de SO (+110 € se Sem SO/FreeDOS) e Value.
3. Responde estritamente de acordo com o schema estruturado DealDecision.
"""


async def periodic_market_scan_trigger(ctx: TriggerContext) -> None:
    """Trigger periódico (6h/6h) para varrimento autónomo de oportunidades Diamante."""
    await ctx.send(
        "Executa a verificação periódica de 6 horas dos catálogos configurados "
        "e reporta exclusivamente oportunidades Diamante (Value >= 120) em stock."
    )


def build_v10_agent_config(
    *,
    use_local_litert: bool = False,
    model_path: str | None = None,
    ollama_model: str | None = None,
    save_dir: str | None = None,
    conversation_id: str | None = None,
    enable_periodic_trigger: bool = False,
) -> Any:
    """Constrói a configuração do agente LapIntel V10 para Cloud, LiteRT ou Ollama."""
    if not HAS_ANTIGRAVITY_SDK:
        raise RuntimeError(
            "O pacote 'google-antigravity' não está instalado neste ambiente. "
            "Instala com `pip install google-antigravity` ou usa `--dry-run`."
        )

    spec_extractor = types.SubagentConfig(
        name="spec_extractor",
        description=(
            "Extrai especificações verificadas ao nível do SKU/MPN (TGP, brilho SDR, "
            "gamut, estado do Sistema Operativo e idioma do teclado)."
        ),
        capabilities=types.SubagentCapabilities(
            agent_behavior=types.AgentBehavior.AUTONOMOUS,
            enabled_tools=[types.BuiltinTools.VIEW_FILE],
        ),
    )

    deal_auditor = types.SubagentConfig(
        name="deal_auditor",
        description=(
            "Audita disponibilidade real, condição de artigo novo, descontos de "
            "carrinho e valida a pontuação Value/Diamante."
        ),
        capabilities=types.SubagentCapabilities(
            agent_behavior=types.AgentBehavior.AUTONOMOUS,
            enabled_tools=[types.BuiltinTools.VIEW_FILE],
        ),
    )

    budget_config = types.BudgetConfig(
        max_model_calls=12,
        max_tool_calls=24,
        max_input_tokens=80_000,
        max_output_tokens=16_000,
        max_total_tokens=96_000,
    )

    compaction_config = types.CompactionConfig(token_threshold=50_000)
    active_triggers = (
        [every(21600, periodic_market_scan_trigger)] if enable_periodic_trigger else []
    )

    if use_local_litert:
        resolved_path = os.path.expanduser(
            model_path or "~/.litert-lm/models/gemma4-26b/model.litertlm"
        )
        return LiteRTAgentConfig(
            model_path=resolved_path,
            system_instructions=SYSTEM_INSTRUCTIONS_V10,
            tools=[evaluate_laptop_deal_v10],
            budget_config=budget_config,
            response_schema=DealDecision if HAS_PYDANTIC else None,
            save_dir=save_dir,
            conversation_id=conversation_id,
            triggers=active_triggers,
        )

    if ollama_model:
        return LocalOpenAIAgentConfig(
            model=ollama_model,
            base_url="http://localhost:11434/v1",
            system_instructions=SYSTEM_INSTRUCTIONS_V10,
            tools=[evaluate_laptop_deal_v10],
            budget_config=budget_config,
            response_schema=DealDecision if HAS_PYDANTIC else None,
            save_dir=save_dir,
            conversation_id=conversation_id,
            triggers=active_triggers,
        ).lightweight()

    return LocalAgentConfig(
        system_instructions=SYSTEM_INSTRUCTIONS_V10,
        tools=[evaluate_laptop_deal_v10],
        subagents=[spec_extractor, deal_auditor],
        capabilities=types.CapabilitiesConfig(
            agent_behavior=types.AgentBehavior.AUTONOMOUS,
            enable_subagents=True,
            max_subagent_depth=2,
            allowed_subagents=["spec_extractor", "deal_auditor"],
        ),
        budget_config=budget_config,
        compaction_config=compaction_config,
        response_schema=DealDecision if HAS_PYDANTIC else None,
        save_dir=save_dir,
        conversation_id=conversation_id,
        triggers=active_triggers,
    )


# =============================================================================
# 4. Execução Live vs. Simulação Dry-Run (Compatível com CI V9)
# =============================================================================


def run_dry_run_demo() -> dict[str, Any]:
    """Executa uma simulação determinística completa da pipeline V10 sem rede/API."""
    sample_spec = LaptopSpecExtraction(
        store="Globaldata",
        sku_or_mpn="83DH003KPG",
        ean="0198153214501",
        brand="Lenovo",
        model_name="Legion Slim 5 16AHP9",
        listed_price_eur=1249.0,
        promo_discount_eur=50.0,
        gpu_model="RTX 4070",
        gpu_tgp_watts=140,
        display_nits=350,
        color_gamut_srgb_pct=100,
        ram_gb=32,
        storage_gb=1000,
        battery_wh=80.0,
        weight_kg=2.3,
        os_status="none_or_freedos",
        keyboard_layout="PT",
        is_new_condition=True,
        in_stock_confirmed=True,
    )

    eval_json = evaluate_laptop_deal_v10(
        store=sample_spec.store,
        sku_or_mpn=sample_spec.sku_or_mpn,
        brand=sample_spec.brand,
        model_name=sample_spec.model_name,
        listed_price_eur=sample_spec.listed_price_eur,
        promo_discount_eur=sample_spec.promo_discount_eur,
        gpu_model=sample_spec.gpu_model,
        gpu_tgp_watts=sample_spec.gpu_tgp_watts,
        display_nits=sample_spec.display_nits,
        color_gamut_srgb_pct=sample_spec.color_gamut_srgb_pct,
        ram_gb=sample_spec.ram_gb,
        storage_gb=sample_spec.storage_gb,
        battery_wh=sample_spec.battery_wh,
        weight_kg=sample_spec.weight_kg,
        os_status=sample_spec.os_status,
        keyboard_layout=sample_spec.keyboard_layout,
        is_new_condition=sample_spec.is_new_condition,
        in_stock_confirmed=sample_spec.in_stock_confirmed,
        historical_bonus_pts=4.0,
        artificial_discount=False,
        peer_best_store="PCDIGA",
        peer_best_price_eur=1259.0,
    )
    eval_data = json.loads(eval_json)

    decision = DealDecision(
        spec=sample_spec,
        effective_price_eur=eval_data["effective_price_eur"],
        os_install_surcharge_eur=eval_data["os_install_surcharge_eur"],
        eligible=eval_data["eligible"],
        ineligibility_reason=eval_data["ineligibility_reason"],
        value_score=eval_data["value_score"],
        tier=eval_data["tier"],
        should_notify_ntfy=eval_data["should_notify_ntfy"],
        audit_summary=eval_data["audit_summary"],
        artificial_discount=eval_data["artificial_discount"],
        promotion_authenticity=eval_data["promotion_authenticity"],
        cross_store_best_store=eval_data["cross_store_best_store"],
        cross_store_best_price=eval_data["cross_store_best_price"],
        cross_store_competitiveness=eval_data["cross_store_competitiveness"],
    )

    if HAS_PYDANTIC and hasattr(decision, "model_dump"):
        return decision.model_dump()  # type: ignore[no-any-return]
    return asdict(decision)  # type: ignore[arg-type]


def to_canonical_spec(spec: LaptopSpecExtraction | dict[str, Any]) -> Any:
    """Converte um spec do protótipo V10 para o contrato canónico LaptopSpecExtraction."""
    if not HAS_CANONICAL_CONTRACTS or agent_contracts is None:
        return spec
    data = (
        spec.model_dump()
        if HAS_PYDANTIC and hasattr(spec, "model_dump")
        else asdict(spec)
        if hasattr(spec, "__dataclass_fields__")
        else dict(spec)
    )

    os_raw = data.get("os_status")
    os_mapped = "none" if os_raw == "none_or_freedos" else "windows" if os_raw == "included" else "unknown"
    layout_raw = str(data.get("keyboard_layout") or "PT").lower()
    layout_mapped = "es" if "es" in layout_raw else "pt" if "pt" in layout_raw else "en" if "en" in layout_raw else "unknown"

    canonical_data = {
        "url": data.get("url") or f"https://example.test/{data.get('store', 'unknown')}/{data.get('sku_or_mpn', 'sku')}",
        "marca": data.get("brand"),
        "submarca": data.get("model_name"),
        "cpu_modelo": data.get("cpu_model") or data.get("cpu_modelo"),
        "gpu_modelo": data.get("gpu_model"),
        "gpu_tipo": "dedicada" if any(k in str(data.get("gpu_model") or "").lower() for k in ("rtx", "gtx", "radeon rx")) else "integrada",
        "tgp_w": data.get("gpu_tgp_watts"),
        "ram_gb": data.get("ram_gb"),
        "armazenamento_tb": (data.get("storage_gb") or 0) / 1000.0 if data.get("storage_gb") else None,
        "bateria_wh": data.get("battery_wh"),
        "peso_kg": data.get("weight_kg"),
        "ecra_brightness_nits": data.get("display_nits"),
        "ecra_srgb_percent": data.get("color_gamut_srgb_pct"),
        "os_status": os_mapped,
        "keyboard_layout": layout_mapped,
        "is_new_condition": bool(data.get("is_new_condition", True)),
        "ean": data.get("ean"),
        "mpn": data.get("sku_or_mpn"),
    }
    return agent_contracts.from_legacy_dict(canonical_data)


def to_canonical_decision(decision: DealDecision | dict[str, Any]) -> Any:
    """Converte o resultado auditado do V10 para o contrato canónico DealDecision."""
    if not HAS_CANONICAL_CONTRACTS or agent_contracts is None:
        return decision
    data = (
        decision.model_dump()
        if HAS_PYDANTIC and hasattr(decision, "model_dump")
        else asdict(decision)
        if hasattr(decision, "__dataclass_fields__")
        else dict(decision)
    )
    spec_data = data.get("spec") or {}
    if HAS_PYDANTIC and hasattr(spec_data, "model_dump"):
        spec_data = spec_data.model_dump()
    elif hasattr(spec_data, "__dataclass_fields__"):
        spec_data = asdict(spec_data)

    tier_raw = str(data.get("tier") or "SEM_TIER").upper().replace(" ", "_")
    tier_mapped = tier_raw if tier_raw in ("DIAMANTE", "OURO", "PRATA", "BRONZE", "SEM_TIER", "REJEITADO") else "SEM_TIER"

    canonical_data = {
        "url": spec_data.get("url") or f"https://example.test/{spec_data.get('store', 'unknown')}/{spec_data.get('sku_or_mpn', 'sku')}",
        "loja": str(spec_data.get("store") or "Unknown"),
        "titulo": f"{spec_data.get('brand', '')} {spec_data.get('model_name', '')}".strip() or "Portátil V10",
        "price": float(spec_data.get("listed_price_eur") or 0.0),
        "installation_cost_eur": float(data.get("os_install_surcharge_eur") or 0.0),
        "purchase_total_eur": float(data.get("effective_price_eur") or 0.0),
        "value_score": float(data.get("value_score") or 0.0),
        "tier": tier_mapped,
        "status": "ACEITE" if data.get("eligible") else "REJEITADO",
        "eligible": bool(data.get("eligible")),
        "rejection_reason": data.get("ineligibility_reason"),
        "should_notify_ntfy": bool(data.get("should_notify_ntfy")),
        "timestamp": None,
        "artificial_discount": bool(data.get("artificial_discount", False)),
        "promotion_authenticity": str(data.get("promotion_authenticity") or "UNVERIFIED_HISTORY"),
        "cross_store_best_store": data.get("cross_store_best_store"),
        "cross_store_best_price": (
            float(data["cross_store_best_price"])
            if data.get("cross_store_best_price") is not None
            else None
        ),
        "cross_store_competitiveness": str(
            data.get("cross_store_competitiveness") or "SINGLE_STORE"
        ),
    }
    if agent_contracts.HAS_PYDANTIC:
        return agent_contracts.DealDecision(**canonical_data)
    return agent_contracts.DealDecision(**canonical_data)


def audit_real_history_top_deals(
    top_n: int = 10,
    *,
    history_path: Path | str | None = None,
    price_history_path: Path | str | None = None,
    all_history: bool = False,
) -> dict[str, Any]:
    """Audita o Top N real de data/history.json preservando o Value V9 + Fase 3 e 4.1."""
    hist_file = Path(history_path) if history_path is not None else ROOT / "data" / "history.json"
    ph_file = (
        Path(price_history_path)
        if price_history_path is not None
        else ROOT / "data" / "price_history.json"
    )

    if not hist_file.exists():
        return {
            "mode": "audit-history",
            "snapshot_date": None,
            "scope": "all_history" if all_history else "latest_run",
            "total_evaluated": 0,
            "multi_store_groups": 0,
            "artificial_discounts_detected": 0,
            "genuine_discounts_detected": 0,
            "top_deals": [],
        }

    with hist_file.open(encoding="utf-8") as fh:
        history = json.load(fh)
    if ph_file.exists():
        with ph_file.open(encoding="utf-8") as fh:
            price_history = json.load(fh)
    else:
        price_history = {"schema_version": 1, "identities": {}}

    latest_entries = [
        entries[-1]
        for entries in (history.get("offers") or {}).values()
        if isinstance(entries, list) and entries
    ]
    latest_ts = max((str(row.get("timestamp") or "") for row in latest_entries), default="")
    latest_date = latest_ts[:10] if len(latest_ts) >= 10 else ""

    if all_history or not latest_date:
        scoped_entries = latest_entries
    else:
        scoped_entries = [
            row for row in latest_entries if str(row.get("timestamp") or "")[:10] == latest_date
        ]

    ph_date_str = str(price_history.get("updated_at") or "")[:10]
    try:
        today_ref = date.fromisoformat(ph_date_str) if len(ph_date_str) == 10 else (
            date.fromisoformat(latest_date) if len(latest_date) == 10 else datetime.now(timezone.utc).date()
        )
    except ValueError:
        today_ref = datetime.now(timezone.utc).date()

    records: list[dict[str, Any]] = []
    for entry in scoped_entries:
        price = entry.get("price")
        score = (
            entry.get("effective_value_score")
            if entry.get("effective_value_score") is not None
            else entry.get("value_score")
        )
        if price is None or score is None:
            continue
        avail = entry.get("offer_availability")
        if isinstance(avail, dict) and avail.get("eligible") is False:
            continue

        item = dict(entry)
        item["preco"] = float(price)
        if entry.get("promotion_applied"):
            item["promotion_price_live_confirmed"] = True
        spec = dict(entry.get("specs") or {})
        records.append(
            {
                "item": item,
                "spec": spec,
                "_entry": entry,
                "_score": float(score),
            }
        )

    artificial_count = 0
    genuine_count = 0
    for row in records:
        if historical_guard is not None:
            ctx = historical_guard.historical_context(
                price_history,
                row["item"],
                float(row["item"]["preco"]),
                today=today_ref,
            )
        else:
            ctx = {}
        row["_hist_ctx"] = ctx
        if ctx.get("artificial_discount"):
            artificial_count += 1
        if ctx.get("genuine_discount"):
            genuine_count += 1

    groups = (
        matching_guard.evaluate_cross_store_dispersion(_tracker_mod, records)
        if matching_guard is not None and records
        else {}
    )

    records.sort(
        key=lambda row: (
            -float(row["_score"]),
            float(row["item"].get("effective_price") or row["item"]["preco"]),
        )
    )

    limit = max(1, int(top_n))
    top_deals: list[dict[str, Any]] = []
    for rank, row in enumerate(records[:limit], start=1):
        entry = row["_entry"]
        spec = row["spec"]
        hist_ctx = row.get("_hist_ctx") or {}
        cross_ctx = spec.get("cross_store_context") or {}
        os_status = str(spec.get("os_status") or "unknown")
        install_cost = (
            float(entry["installation_cost_eur"])
            if entry.get("installation_cost_eur") is not None
            else (NO_OS_SURCHARGE_EUR if os_status == "none" else 0.0)
        )
        price_eur = float(entry["price"])
        purchase_total = float(
            entry["effective_price"]
            if entry.get("effective_price") is not None
            else round(price_eur + install_cost, 2)
        )
        raw_tier = (
            str(entry.get("effective_tier") or entry.get("tier") or "SEM_TIER")
            .upper()
            .replace(" ", "_")
        )
        tier_mapped = (
            raw_tier
            if raw_tier in ("DIAMANTE", "OURO", "PRATA", "BRONZE", "SEM_TIER", "REJEITADO")
            else "SEM_TIER"
        )
        val_score = round(float(row["_score"]), 2)
        eligible = tier_mapped != "REJEITADO"
        canonical_kwargs: dict[str, Any] = {
            "url": str(entry.get("url") or ""),
            "loja": str(entry.get("loja") or "Unknown"),
            "titulo": str(entry.get("titulo") or "Portátil"),
            "price": price_eur,
            "installation_cost_eur": install_cost,
            "purchase_total_eur": purchase_total,
            "value_score": val_score,
            "tier": tier_mapped,
            "status": "ACEITE" if eligible else "REJEITADO",
            "eligible": eligible,
            "rejection_reason": None,
            "should_notify_ntfy": bool(
                eligible and tier_mapped == "DIAMANTE" and val_score >= 120.0
            ),
            "timestamp": entry.get("timestamp"),
            "artificial_discount": bool(hist_ctx.get("artificial_discount", False)),
            "promotion_authenticity": str(
                hist_ctx.get("promotion_authenticity") or "UNVERIFIED_HISTORY"
            ),
            "cross_store_best_store": cross_ctx.get("best_store"),
            "cross_store_best_price": (
                float(cross_ctx["best_price"])
                if cross_ctx.get("best_price") is not None
                else None
            ),
            "cross_store_competitiveness": str(
                cross_ctx.get("competitiveness") or "SINGLE_STORE"
            ),
        }
        if HAS_CANONICAL_CONTRACTS and agent_contracts is not None:
            dec = agent_contracts.DealDecision(**canonical_kwargs)
            deal_dict = (
                dec.model_dump()
                if agent_contracts.HAS_PYDANTIC and hasattr(dec, "model_dump")
                else asdict(dec)
            )
        else:
            deal_dict = dict(canonical_kwargs)
        deal_dict.update(
            {
                "rank": rank,
                "os_status": os_status,
                "tgp_w": spec.get("tgp_w"),
                "ecra_brightness_nits": spec.get("ecra_brightness_nits"),
                "volatility_pct": hist_ctx.get("volatility_pct"),
                "cross_store_spread_eur": cross_ctx.get("spread_eur"),
            }
        )
        top_deals.append(deal_dict)

    return {
        "mode": "audit-history",
        "snapshot_date": latest_date or None,
        "scope": "all_history" if all_history else "latest_run",
        "total_evaluated": len(records),
        "multi_store_groups": len(groups),
        "artificial_discounts_detected": artificial_count,
        "genuine_discounts_detected": genuine_count,
        "top_deals": top_deals,
    }


def format_audit_table(report: dict[str, Any]) -> str:
    """Formata o relatório de auditoria em tabela legível para terminal."""
    lines = [
        (
            f"LapIntel V10 — Auditoria Real ({report.get('scope')}) | "
            f"Snapshot: {report.get('snapshot_date') or 'N/A'} | "
            f"Ofertas: {report.get('total_evaluated', 0)} | "
            f"Grupos multi-loja: {report.get('multi_store_groups', 0)} | "
            f"Falsos saldos: {report.get('artificial_discounts_detected', 0)} | "
            f"Descontos genuínos: {report.get('genuine_discounts_detected', 0)}"
        ),
        "-" * 136,
        (
            f"{'#':<3} {'Loja':<14} {'Tier':<9} {'Value':>6} "
            f"{'Preço':>8} {'Total':>8} {'SO':<8} "
            f"{'Promo':<20} {'Concorrência':<23} {'Modelo'}"
        ),
        "-" * 136,
    ]
    for deal in report.get("top_deals") or []:
        title = str(deal.get("titulo") or "")[:44]
        best_store = deal.get("cross_store_best_store")
        comp = str(deal.get("cross_store_competitiveness") or "SINGLE_STORE")
        comp_col = f"{comp[:13]} ({best_store[:7]})" if best_store else comp
        lines.append(
            f"{str(deal.get('rank', '-')):<3} "
            f"{str(deal.get('loja', ''))[:14]:<14} "
            f"{str(deal.get('tier', ''))[:9]:<9} "
            f"{float(deal.get('value_score') or 0.0):>6.2f} "
            f"{float(deal.get('price') or 0.0):>7.0f}€ "
            f"{float(deal.get('purchase_total_eur') or 0.0):>7.0f}€ "
            f"{str(deal.get('os_status') or '?')[:8]:<8} "
            f"{str(deal.get('promotion_authenticity') or '')[:20]:<20} "
            f"{comp_col[:23]:<23} "
            f"{title}"
        )
    return "\n".join(lines)


async def run_live_agent(args: argparse.Namespace) -> None:
    """Executa uma sessão real do agente LapIntel V10 com Google Antigravity SDK."""
    config = build_v10_agent_config(
        use_local_litert=args.local,
        model_path=args.model_path,
        ollama_model=args.ollama_model,
        save_dir=args.save_dir,
        conversation_id=args.conversation_id,
    )

    async with Agent(config=config) as agent:
        response = await agent.chat(args.prompt)

        structured = await response.structured_output()
        if structured is not None:
            print(json.dumps(structured, indent=2, ensure_ascii=False))
        else:
            print(await response.text())

        # Inspeção explícita de StopReason (alinhada com budget_limits do SDK)
        if response.stop_reason == types.StopReason.MAX_MODEL_CALLS_EXCEEDED:
            print("[ORÇAMENTO V10] Limite de chamadas ao modelo atingido.")
        elif response.stop_reason == types.StopReason.MAX_TOOL_CALLS_EXCEEDED:
            print("[ORÇAMENTO V10] Limite de invocações de ferramentas atingido.")
        elif response.stop_reason == types.StopReason.MAX_TOTAL_TOKENS_EXCEEDED:
            print("[ORÇAMENTO V10] Orçamento total de tokens da sessão atingido.")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Processa argumentos de linha de comandos do protótipo V10."""
    parser = argparse.ArgumentParser(
        description="Protótipo LapIntel V10 com Google Antigravity SDK."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Executa a demonstração determinística offline sem chamadas de API.",
    )
    parser.add_argument(
        "--audit-history",
        nargs="?",
        const=10,
        type=int,
        default=None,
        metavar="N",
        help="Audita o Top N de ofertas reais de data/history.json + price_history.json.",
    )
    parser.add_argument(
        "--all-history",
        action="store_true",
        help="Inclui todo o histórico acumulado em --audit-history (em vez de apenas a última run).",
    )
    parser.add_argument(
        "--table",
        action="store_true",
        help="Mostra tabela legível no terminal ao executar --audit-history.",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Usa LiteRTAgentConfig (execução local gratuita on-device com Gemma 4).",
    )
    parser.add_argument(
        "--model-path",
        type=str,
        default=None,
        help="Caminho absoluto para o ficheiro .litertlm (usado com --local).",
    )
    parser.add_argument(
        "--ollama-model",
        type=str,
        default=None,
        help="Usa LocalOpenAIAgentConfig com um modelo Ollama local (ex.: gemma4:26b).",
    )
    parser.add_argument(
        "--save-dir",
        type=str,
        default=None,
        help="Diretório para persistência de sessões do agente.",
    )
    parser.add_argument(
        "--conversation-id",
        type=str,
        default=None,
        help="ID da conversa a retomar a partir de --save-dir.",
    )
    parser.add_argument(
        "--prompt",
        type=str,
        default=(
            "Analisa o portátil Lenovo Legion Slim 5 16AHP9 (MPN 83DH003KPG) na "
            "Globaldata por 1249€ com 50€ de desconto direto no carrinho, RTX 4070 "
            "140W, 32GB RAM, 1TB SSD, ecrã 350 nits 100% sRGB, sem SO, teclado PT "
            "e em stock confirmado."
        ),
        help="Prompt de entrada para análise pelo Coordinator Agent V10.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada CLI do protótipo LapIntel V10."""
    args = parse_args(argv)
    if args.audit_history is not None:
        report = audit_real_history_top_deals(
            top_n=max(1, args.audit_history),
            all_history=args.all_history,
        )
        if args.table:
            print(format_audit_table(report))
        else:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.dry_run or not HAS_ANTIGRAVITY_SDK:
        result = run_dry_run_demo()
        print(
            json.dumps(
                {
                    "mode": "dry-run",
                    "sdk_installed": HAS_ANTIGRAVITY_SDK,
                    "pydantic_installed": HAS_PYDANTIC,
                    "decision": result,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    asyncio.run(run_live_agent(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

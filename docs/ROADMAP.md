# Roadmap — Evolução Híbrida (V9 → V10)

**9.1.0 · Direção estratégica D — Evolução Híbrida (`2026-12-31`).**

O LapIntel PT evolui numa sequência disciplinada: primeiro uma ferramenta pessoal em que se pode confiar, depois um projeto open-source credível e reproduzível, e só mais tarde a base para uma eventual plataforma independente (sem desenvolvimento comercial prematuro).

## Fase 0 (`9.0.1`, PR `#68`) — CONCLUÍDA
- Hardening de segurança nos workflows (execução exclusiva em `ubuntu-latest`, actions SHA-pinned, `permissions` mínimas, remoção de runner pessoal auto-alojado e CI em `push`).
- Integridade de dados: exclusão de não-portáteis, correção da confusão `GDDR*/VRAM → RAM`, limpeza histórica via `src/history_integrity_guard.py`, stock limitado ao contentor do produto e propagação exata de SO por `EAN`/`MPN`.
- **Diamond Alert Trust Gate** e padrão **outbox NTFY pós-persistência** (`runner.py flush-alerts`).

## Fase 1 (`9.1.0`, PR `#69`) — CONCLUÍDA
- Cobertura ponderada interna $C_w$ (denominador `32`) e deteção automática de degradação silenciosa (`TIER1_CONSECUTIVE_ZERO`, etc.).
- Auditoria reproduzível `scripts/golden_sample_audit.py` (Top 30 + 10 aleatórias com seed fixa).
- Mitigação de oscilação no `Novo Atalho` (`history_fallback` com confirmação live obrigatória).
- Validada em `3` runs consecutivas verdes em `main` (`#608`–`#610`, `10/15` lojas ativas, $C_w = 62,5\%$, `0` não-portáteis, `5/5` Diamantes legados retidos pelo Trust Gate, `541` testes OK e `8/8` pilares íntegros).

## Fase 2 (`9.2.0`) — PRÓXIMA
1. **2.1 — Documentação e versionamento:** alinhar README, OPERATIONS, STORE_ACCESS, ROADMAP, CHANGELOG, EVOLUCAO_LAPINTEL e política SemVer em `version.py` (`9.1.0`).
2. **2.2 — Auditoria técnica dos Blocos 2–4:** discovery/acesso/disponibilidade, scoring/preços/matching/histórico, promoções/fontes oficiais/scripts/workflows.
3. **2.3 — Histórico e persistência:** compactação segura e política de retenção de `data/history.json` (`24,8 MB` atual, sem reescrita destrutiva do histórico Git).
4. **2.4 — Observabilidade e *Golden Sample* estratificada:** estratificação determinística por loja, tier e confiança de preço, e diagnóstico claro de falhas de acesso vs. sem stock vs. sem elegíveis.

## Fase 3 (`V10`) — FUTURA (após consolidação V9)
- Desacoplamento arquitetural entre recolha, normalização, avaliação, persistência e notificação.
- Avaliação e integração de feeds oficiais autorizados (Awin / TradeTracker PT) para cobertura sustentável sem contornar restrições.
- Preparação gradual para configuração independente por utilizador e camada opcional de agentes IA estritamente consultivos (o motor V9 determinístico permanece a autoridade final).

*Nenhuma alteração a thresholds, scoring ou serviços pagos é realizada sem justificação factual e aprovação explícita.*

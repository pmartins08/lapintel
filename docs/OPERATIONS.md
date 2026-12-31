# Operação do LapIntel PT — V9.1.0

## Execução automática

O workflow principal está em `.github/workflows/tracker.yml`:

- corre exclusivamente em **`ubuntu-latest`** (sem runners pessoais auto-alojados);
- actions de terceiros fixadas por **SHA completo de 40 caracteres** (`actions/checkout`, `actions/setup-python`);
- `permissions: contents: read` ao nível do workflow e `contents: write` apenas no job `scrape`;
- `push` relevante para `main` (ignorando `data/**`, `README.md`, `CHANGELOG.md`, `docs/**` e `.gitignore`) → executa;
- `schedule` → a cada 6 horas (`0 */6 * * *`);
- `workflow_dispatch` → execução manual.

A execução usa Python 3.11, `PYTHONPATH=src` e valida sintaxe, configuração e testes antes de contactar lojas. Também executa `src/history_integrity_guard.py` antes e depois do scraping.

## Entry point

O comando de produção continua simples:

```bash
python runner.py
```

`runner.py` adiciona `src/` ao path e instala as camadas auxiliares antes de chamar o motor em `tracker.py`.

## Budgets de produção

Os limites correntes em `.github/workflows/tracker.yml` e `config/config.json` são fusíveis de segurança:

- `RUN_MAX_MINUTES=12` (timeout do workflow: `15` minutos);
- `RUN_MAX_REQUESTS=800`;
- `RUN_MAX_REQUESTS_PER_STORE=95`;
- `RUN_MAX_DETAIL_FETCHES=360`;
- `max_evaluated_per_run=650`;
- `detail_fetch_workers=8`;
- `max_price_refreshes_per_run=180` (com `price_refresh_reserved_slots=120`).

Não são metas de consumo; o sistema deve gastar menos quando cache e aprendizagem o permitem.

## NTFY, Diamond Alert Trust Gate e Outbox pós-persistência

O secret `NTFY_TOPIC` é obrigatório no workflow de produção.

Apenas oportunidades **DIAMANTE (Value ≥120)** são enviadas. Antes de enfileirar qualquer alerta DIAMANTE (individual, promocional, alteração de preço ou *cross-store*), o **Diamond Alert Trust Gate** (`tracker.diamond_alert_trust_check`) exige:

- confiança de preço **`HIGH`** (página ou mercado sem conflito);
- sistema operativo confirmado (`os_status` em `{"windows", "none"}`, nunca `unknown` ou `conflict`);
- qualidade da ficha **`≥ MEDIA`** (`qualidade_dados != "BAIXA"`).

No workflow, os alertas seguem o padrão **outbox pós-persistência**:

1. durante a run, `NTFY_OUTBOX_PATH=${{ runner.temp }}/ntfy-outbox.json` retém os alertas validados sem persistir `NTFY_TOPIC` em disco;
2. `scripts/validate_decision_run.py` valida a coerência V9 da run;
3. a auditoria inline verifica que nenhuma alteração de `alert_state` tem tier efetivo diferente de `DIAMANTE` e que `heartbeat_sent` é falso;
4. o estado é persistido e enviado via `git push` para `main`;
5. apenas se todos os passos anteriores tiverem sucesso, `python runner.py flush-alerts --outbox "${RUNNER_TEMP}/ntfy-outbox.json"` entrega os alertas NTFY (retendo em disco e devolvendo código `1` se restarem envios pendentes).

`heartbeat_ntfy=false`: heartbeat principal desligado. Falhas ficam nos logs e no estado do GitHub Actions.

## Observabilidade e auditoria Golden Sample

Cada run grava em `data/history.json["learning"]["runs"]`:

- `quality_metrics`: cobertura ponderada interna **$C_w$** (`weighted_numerator / weighted_denominator`, denominador `32`), contagem `stores_with_accepted` e `degradation_warnings` (incluindo `LOW_ACTIVE_STORES`, `LOW_TOTAL_ACCEPTED` e `TIER1_CONSECUTIVE_ZERO`);
- `diamond_held_by_trust_gate`: contagem deduplicada de ofertas retidas pelo Trust Gate (individual e/ou *cross-store*);
- `os_propagated_offers`: ofertas que receberam `os_status` por propagação unânime `EAN`/`MPN`.

Para auditar o histórico de forma determinística (Top 30 por Value efetivo + 10 ofertas aleatórias com seed fixa):

```bash
PYTHONPATH=src python scripts/golden_sample_audit.py
```

## Feeds Awin

`AWIN_DATAFEED_API_KEY` é opcional. Quando existe e a conta tem acesso aos feeds autorizados, `src/awin_feed_guard.py` pode complementar a descoberta de lojas configuradas. Sem o secret, a integração é um no-op.

## Estado persistente

### `data/history.json`

Ofertas recentes, specs, tiers, estado de alertas e métricas de runs (incluindo `quality_metrics`).

### `data/access_learning.json`

Aprendizagem por loja/método/perfil: tentativas, sucessos, bloqueios, erros e rendimento de descoberta.

### `data/price_history.json`

Histórico diário compacto a 90 dias por EAN/MPN ou URL local quando falta identidade forte.

### `data/matching_state.json`

Estado derivado do matching cross-store da última execução.

### `data/state_epoch.json`

Geração do estado persistente. A versão pública (`version.py`) pode avançar em SemVer sem alterar o epoch; o epoch só muda quando é necessária uma migração/limpeza real do estado.

Os ficheiros de `data/` são estado operacional e não devem ser editados manualmente.

## Persistência concorrente

No fim de uma run bem-sucedida:

1. o estado produzido é copiado para `${RUNNER_TEMP}`;
2. o workflow atualiza a referência de `main` (`git fetch` + `git reset --hard origin/main`);
3. faz merge do estado atual com a run (`python runner.py merge-state`);
4. faz merge do histórico diário com `src/historical_guard.py`;
5. reexecuta `src/history_integrity_guard.py` sobre `data/history.json` e `data/price_history.json`;
6. tenta `push` até três vezes em caso de corrida com outro commit.

Isto reduz perda de aprendizagem quando há execuções ou commits próximos.

## Diagnóstico rápido

### Loja com 0 candidatos

Verificar por esta ordem:

1. `stores.<loja>.bloqueada` na última run;
2. `fontes_descoberta`;
3. `sitemap_urls` e rendimento de sitemap;
4. `access_learning.json` por método/perfil;
5. `product_path_hints` e rotas complementares na configuração;
6. feeds/catálogos públicos autorizados disponíveis;
7. eventual mudança de HTML/rota pública da loja.

### Muitos produtos em quarentena ou DIAMANTE retido

Verificar `price_status`, `price_confidence`, `os_status`, `qualidade_dados`, sinais da ficha, conflitos catálogo/ficha, clusters exatos por EAN/MPN e `diamond_alert_hold_reason` (no `scripts/golden_sample_audit.py`).

### Mudança de preço sem alerta

Confirmar:

- se a oferta foi reencontrada na run;
- se a alteração material chegou à avaliação;
- o `value_score` e tier recalculados;
- `alerta_min_tier` e os critérios do Trust Gate (se `DIAMANTE`);
- o último preço guardado em `alert_state`;
- stock atual.

### Heartbeat ausente

É o comportamento esperado nesta fase. Consultar a última run no GitHub Actions para verificar operação e erros.

## CI

`.github/workflows/ci.yml` corre em `push` para `main` (ignorando `data/**` e docs), em `pull_request` para `main` e por `workflow_dispatch`, com `permissions: contents: read` e actions fixadas por SHA-40.

Valida:

- `runner.py`, `tracker.py`, `scraper.py`, `version.py`, `src/`, `tests/` e `scripts/` com `compileall`;
- `config/config.json` com `json.tool`;
- toda a suite `unittest` em `tests/`;
- integridade histórica via `src/history_integrity_guard.py`;
- auditoria de histórico e distribuição de Value via `scripts/history_audit.py`;
- limiar `DIAMANTE` no histórico via `scripts/tier_threshold_audit.py`;
- os 8 pilares inegociáveis via `scripts/system_guardian_audit.py -v`.

Os testes são parte permanente do projeto; artefactos de smoke/release temporários não devem permanecer no repositório depois de cumprirem a função.

## Política de mudança

Uma alteração só deve ser integrada depois de:

1. passar testes e `system_guardian_audit.py` na branch/PR;
2. rever o diff (incluindo revisão CodeRabbit nos PRs de código/docs);
3. passar CI;
4. atualizar documentação quando a arquitetura ou operação muda;
5. comparar a primeira run real com a anterior quando existe impacto operacional.

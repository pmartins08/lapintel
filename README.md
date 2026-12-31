# LapIntel PT

**Inteligência de mercado para escolher um portátil em Portugal.**

[![CI](https://github.com/pmartins08/lapintel/actions/workflows/ci.yml/badge.svg)](https://github.com/pmartins08/lapintel/actions/workflows/ci.yml)
[![Monitorização](https://github.com/pmartins08/lapintel/actions/workflows/tracker.yml/badge.svg)](https://github.com/pmartins08/lapintel/actions/workflows/tracker.yml)

Descobre ofertas, confirma preço e disponibilidade, identifica configurações entre lojas e calcula um Value determinístico adaptado a universidade, engenharia e gaming.

**9.1.0 · Evolução Híbrida (Fase 0 e Fase 1 concluídas)**

O projeto segue uma evolução híbrida e disciplinada: manter uma ferramenta pessoal fiável, consolidar um repositório open-source seguro e reproduzível, e preparar gradualmente a arquitetura para uma eventual plataforma independente (sem construir prematuramente um produto comercial ou multiutilizador).

A monitorização corre em **GitHub Actions (`ubuntu-latest`) a cada seis horas**, com actions fixadas por SHA completo, permissões mínimas e notificações **apenas Diamante** filtradas pelo **Diamond Alert Trust Gate** e enviadas via **outbox pós-persistência** (`NTFY_OUTBOX_PATH` + `runner.py flush-alerts`). Heartbeats e avisos extraordinários no NTFY estão desligados; falhas e degradações ficam visíveis no GitHub Actions e em `quality_metrics`. A arquitetura futura LapIntel V10 com Google Antigravity SDK encontra-se documentada em `docs/FUTURE_V10_ROADMAP.md` e prototipada em `scripts/v10_agent_prototype.py`.

## Como decide

1. **Descobrir** — categorias, catálogos públicos, sitemaps e feeds autorizados opcionais.
2. **Confirmar** — identidade EAN/MPN, preço live, condição nova e disponibilidade elegível (stock limitado ao contentor do produto).
3. **Avaliar** — produtividade, gaming, longevidade, portabilidade e custo total.
4. **Comparar** — Value unificado, campanhas confirmadas, propagação exata de SO (`EAN`/`MPN`) e histórico verificável.
5. **Validar e Notificar** — oportunidades Diamante passam pelo **Diamond Alert Trust Gate** (preço `HIGH`, SO confirmado `windows`/`none`, ficha `≥ MEDIA` quando esses metadados existem). No **workflow de produção**, são gravadas em outbox (`NTFY_OUTBOX_PATH`) e enviadas via `runner.py flush-alerts` apenas após validação e persistência em `main`; em execução local (`python runner.py`) com `NTFY_TOPIC` definido e sem `NTFY_OUTBOX_PATH`, os alertas elegíveis podem ser enviados diretamente durante a execução.

| Política | Regra atual |
|---|---|
| Orçamento | 1.400 € preferencial; 1.600 € máximo, incluindo instalação quando aplicável |
| Sem SO / FreeDOS explícito | +110 € no custo usado pelo Value e no limite de compra |
| SO desconhecido / conflito | Não presumir Windows nem custo zero confirmado; retém alerta Diamante no Trust Gate |
| Teclado | PT não obrigatório; espanhol explicitamente identificado é excluído |
| Disponibilidade | Sem stock ou por confirmar: sem tier, ranking ou alerta |
| Marcas | ASUS, Lenovo, HP, Acer e Gigabyte; incluindo submarcas reconhecidas |
| Condição | Apenas novos; exclui usados, recondicionados, outlet, open-box e exposição |

O Value unifica o anterior Opportunity Rank: **0,80 × Value base + 0,30 × Gaming + histórico**, limitado a 150. O preço melhora progressivamente abaixo do orçamento preferencial, com contribuição limitada. O antigo bónus duplicado por preço baixo está desligado. O histórico só pode contribuir quando há pelo menos três dias observados; o bónus máximo é cinco pontos.

TGP, brilho SDR, gamut, painel, área útil, bateria e peso fazem parte da avaliação técnica. Dados desconhecidos não são substituídos por especificações de outra variante. Estas pontuações são utilidade de decisão, não previsões de FPS ou autonomia.

| Tier | Value mínimo | NTFY |
|---|---:|:---:|
| Bronze | 70 | — |
| Prata | 90 | — |
| Ouro | 110 | — |
| **Diamante** | **120, inclusive** | **Sim (com Trust Gate)** |

## Cobertura, observabilidade e limites

Quinze lojas configuradas: **PCDiga, PcComponentes, Globaldata, Rádio Popular, Darty, UPTECHBOX, CHIP7, FNAC, Worten, You Get, Tek4life, Auchan, MEO, Clickfiel e Novo Atalho**.

Configuração não equivale a cobertura integral. Nas Runs `#608`–`#610` (`2026-12-31`, `ubuntu-latest`), **10/15 lojas** produziram ofertas aceites, atingindo cobertura ponderada interna **$C_w = 62,5\%$ (`20/32`)** — uma métrica interna de presença ponderada nas lojas monitorizadas, **não** uma estimativa de quota do mercado português. **PCDiga, PcComponentes, CHIP7, Worten e You Get** estiveram bloqueadas em IPs Azure datacenter (`3` avisos esperados `TIER1_CONSECUTIVE_ZERO` em `PCDiga`, `PcComponentes` e `Worten`). A ASUS eStore tem adaptador, mas não é anunciada como fonte live ativa. Snippets de pesquisa servem apenas para descoberta: nunca bastam para preço, Value ou alertas.

Cada execução grava `quality_metrics` (`C_w` e avisos de degradação silenciosa), `diamond_held_by_trust_gate` e `os_propagated_offers`. A auditoria reproduzível do Top 30 + 10 aleatórias corre via `scripts/golden_sample_audit.py`.

No **workflow de produção**, por execução: até **800 requests (`95`/loja), 360 fichas de detalhe, 650 avaliações e 12 minutos internos** (`RUN_MAX_MINUTES=12`, `15 minutos` de timeout do workflow, `8` workers, até `180` refreshes de preço live). Em execução local de `python runner.py` sem `RUN_MAX_MINUTES` definido, o valor por defeito é de **8 minutos** (`tracker.py`). Não há garantia de observar todos os produtos ou todas as campanhas. Consultar o [acesso às lojas](docs/STORE_ACCESS.md).

## Executar e validar

Python 3.11; o workflow usa o secret `NTFY_TOPIC`. `AWIN_DATAFEED_API_KEY` é opcional.

```bash
python -m pip install -r requirements.txt
PYTHONPATH=src python -m compileall -q runner.py tracker.py scraper.py version.py src tests scripts
PYTHONPATH=src python -m json.tool config/config.json > /dev/null
PYTHONPATH=src python -m unittest discover -s tests -p 'test_*.py' -v
PYTHONPATH=src python scripts/system_guardian_audit.py -v
PYTHONPATH=src python scripts/golden_sample_audit.py
python runner.py
```

`runner.py` compõe o pipeline; `scraper.py` extrai e pontua; `tracker.py` orquestra. `src/` contém validações e integrações, `config/` a política, `scripts/` auditorias, `tests/` regressões e `data/` o estado persistente. Executar o runner com NTFY configurado pode enviar oportunidades elegíveis.

## Documentação

- [Operação e CI](docs/OPERATIONS.md) · [Acesso às lojas](docs/STORE_ACCESS.md)
- [Arquitetura](docs/ARCHITECTURE.md) · [Cérebro técnico](docs/TECHNICAL_CONTEXT.md)
- [Roadmap](docs/ROADMAP.md) · [Changelog](CHANGELOG.md) · [Evolução do projeto](docs/EVOLUCAO_LAPINTEL.md)
- [Fecho V9.0.0](docs/CLOSEOUT.md) · [História](docs/PROJECT_STORY.md) · [Estado beta histórico](docs/V9_BETA_STATUS.md)

## Créditos

**Pedro Martins** — ideia, requisitos, decisões de produto, validação e desenvolvimento.

**ChatGPT (OpenAI)** — co-desenvolvimento técnico assistido: arquitetura, implementação, testes, análise e documentação.

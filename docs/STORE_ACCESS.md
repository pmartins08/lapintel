# Acesso às lojas

## Estado verificado (V9.1.0 — `2026-12-31`, Runs `#608`–`#610`)

Base: `9.1.0` (após merges do [PR `#68`](https://github.com/pmartins08/lapintel/pull/68) e [PR `#69`](https://github.com/pmartins08/lapintel/pull/69)) em execução **100% `ubuntu-latest`** no GitHub Actions (`LAPINTEL_RESIDENTIAL_ACCESS=0`).

### Produção GitHub Actions (`ubuntu-latest`)

| Run | Evento | Duração (tracker) | Cand. / Aval. / Aceites | Lojas aceites | $C_w$ (interna) | `Novo Atalho` | `os_prop` | Alertas |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `#608` | `push` (`f4cfd59`) | `560,16 s` | `421 / 421 / 200` | `10/15` | `62,5%` (`20/32`) | `42 / 42 / 12` | `11` | `0` |
| `#609` | `schedule` | `689,09 s` | `416 / 416 / 197` | `10/15` | `62,5%` (`20/32`) | `42 / 42 / 12` | `10` | `0` |
| `#610` | `schedule` | `734,47 s` | `382 / 382 / 167` | `10/15` | `62,5%` (`20/32`) | `42 / 42 / 12` | `8` | `0` |

- **Lojas com ofertas aceites (`10/15`):** `Auchan`, `Clickfiel`, `Darty`, `FNAC`, `Globaldata`, `MEO`, `Novo Atalho`, `Radio Popular`, `Tek4life` e `UPTECHBOX`.
- **Nota sobre $C_w = 62,5\%$ (`20/32`):** representa a presença ponderada interna de ofertas aceites entre as `15` lojas monitorizadas (`6` Tier-1 × `3` + `5` Tier-2 × `2` + `4` Tier-3 × `1` = `32`), e **não** uma estimativa de quota do mercado português.
- **`Novo Atalho` estabilizada:** recebeu `history_fallback` no `PR #69` (com confirmação live obrigatória via `coverage_guard.py`), mantendo `42` candidatos / `42` avaliados / `12` aceites nas 3 runs `#608`–`#610`.
- **Lojas bloqueadas em Azure datacenter (`5/15`):** `CHIP7`, `PCDiga`, `PcComponentes`, `Worten` e `You Get`. O detetor de degradação sinaliza `3` avisos esperados `TIER1_CONSECUTIVE_ZERO` (`PCDiga`, `PcComponentes` e `Worten`).
- **Auditoria *Golden Sample* (`scripts/golden_sample_audit.py` pós-Run `#610`):** `610` configurações únicas / `1.004` URLs mais recentes, `0` não-portáteis nas últimas entradas por URL (`entries[-1]`) e no Top 30, `0` suspeitas `RAM == VRAM` e `5/5` ofertas `DIAMANTE` legadas retidas pelo Trust Gate.

### Política de execução e segurança (pós-PR `#68`)
- **Sem runners pessoais auto-alojados:** o mecanismo de runner residencial pessoal anterior foi removido no `PR #68` por segurança de repositório público (evitar execução de código não confiável ou exposição de recursos locais). O workflow corre exclusivamente em `ubuntu-latest` com actions fixadas por SHA-40 e `permissions` mínimas.
- **Conformidade:** o LapIntel não utiliza IP residencial, proxies, cookies de terceiros ou solvers de CAPTCHA para contornar restrições explícitas de acesso automatizado.
- **Caminhos futuros para melhorar cobertura sem violar restrições:** avaliação de **feeds oficiais autorizados** (**Awin** para `Worten`, `Globaldata`, `PcComponentes`, `Darty`, `Auchan`; **TradeTracker PT** para `You Get`), verificando previamente cobertura real, frescura de stock, SKUs, condições de adesão e eventuais depósitos ou custos.

## Estado anterior (Run `#584` — `2026-12-23`)

Base: `9.0.0` estável + Fase 4.7 (`1da13c2`).
Lojas ativas com ofertas aceites em produção no **GitHub Actions (`ubuntu-latest`)** (**`10/10` lojas acessíveis a partir de IP Azure**, novo recorde **`442` avaliados / `210` aceites** no resumo da run em **`656,23 s` tracker / `11m 32s` workflow**; recorde de avaliados em *warm cache*: **`451`** em `2026-12-21`):
- `Darty` (`34` aceites), `Tek4life` (`29`), `FNAC` (`27`), `Globaldata` (`25`), `UPTECHBOX` (`25` — já deduplicada), `Auchan` (`19`), `Clickfiel` (`16`), `Novo Atalho` (`16`), `MEO` (`10`), `Radio Popular` (`9`).

### Polimento fino de capacidade e priorização (Fase 4.7)

- **Pré-filtro conservador de `8GB RAM` explícito no título (`tracker._title_explicitly_low_ram`):** evita gastar pedidos HTTP de ficha em portáteis que já declaram inequivocamente `<= 8 GB` de RAM no título (sem nunca confundir VRAM de GPU dedicada, ex.: `RTX 5060 8GB`).
- **Reserva garantida e execução prioritária de `price_refreshes` (`tracker._allocate_detail_slots`):** reserva até `120` slots para confirmação de preço live e submete `price_fetch` antes de `to_fetch`, evitando que timeouts em fichas novas bloqueiem as confirmações de preço (`price_refreshes` subiu de `89` para **`180/180`**; `live_price_confirmation_required` caiu de `14 → 2` na `Novo Atalho` e de `19 → 11` na `UPTECHBOX`).
- **Capacidade afinada:** `max_detail_fetches_per_run: 360`, `max_price_refreshes_per_run: 180`, `price_refresh_reserved_slots: 120`, `detail_fetch_workers: 8`, `RUN_MAX_DETAIL_FETCHES: 360`, `RUN_MAX_MINUTES: 12` (mantendo `494` testes unitários e os 8 Pilares do System Guardian 100% íntegros).

Lojas com bloqueio WAF/Cloudflare ao IP de datacenter do **GitHub Actions**:
- `PCDiga`, `PcComponentes`, `CHIP7`, `Worten` e `You Get`.
- **Contraste empírico em IP residencial PT (full-run local isolada, mesmo código `3bec9a2`):** **`13/15` lojas com ofertas aceites** (`483` descobertos, `381` avaliados, `173` aceites em `738,43 s`), incluindo `PcComponentes` (`13`), `You Get` (`9`) e `PCDiga` (`3` via fallback SSR Next.js `self.__next_f.push`).

O suporte a feeds de afiliados Awin permanece implementado e opt-in (`AWIN_DATAFEED_API_KEY`), com IDs preparados para `Darty (120908)`, `PcComponentes (20983)`, `Worten (99897)`, `Globaldata (28815)` e `Auchan (30759)`.

### Recuperação de lojas e capacidade (Fase 4.6)

1. **Recuperação da `Clickfiel`**: URL atualizado para `/categorias/computadores/portateis/portateis` com paginação `?pagina={page}` (6 páginas, excluindo `/portateis-recondicionados`), novos `product_path_hints`, e seletor `div.price.new` em `src/price_guard.py` (elevando a confiança de preço na ficha para `HIGH`).
2. **Deduplicação Shopify (`UPTECHBOX` / `Tek4life` / `Darty`)**: `scraper.canonical_product_url()` converte `/collections/<x>/products/<slug>` em `/products/<slug>` na descoberta, merge e `promotion_engine_v3.py`, eliminando duplicados do Top 5 e poupando vagas de detalhe.
3. **Resiliência de perfis HTTP**: `tracker.profile_order()` devolve até 3 perfis já testados quando não existem perfis novos; `catalog_guard._single_public_fetch()` tenta o 2.º perfil em caso de `BLOCK_OUTCOMES` ou erro de rede; adicionados `extra_catalog_json_urls` para coleções gaming (`Tek4life`, `UPTECHBOX`, `Darty`).
4. **Fallback SSR Next.js (`scraper.py`)**: extração conservadora de `self.__next_f.push` (`PCDiga`), ativada apenas quando JSON-LD, cartões e âncoras devolvem `0` itens, recuperando título completo, `ean`, `mpn`, `price` e `stock`.
5. **Paginação e tetos operacionais (`< 15 min`)**: `max_evaluated_per_run: 650`, `max_detail_fetches_per_run: 280`, `max_requests_per_run: 800`, `max_requests_per_store: 95`, `max_price_refreshes_per_run: 140`, `max_identity_refreshes_per_run: 24`, `detail_fetch_workers: 10`, `RUN_MAX_MINUTES: 12`, mantendo intactos todos os 8 Pilares do System Guardian.
6. **Fallback `search_index`**: `PcComponentes` passa a usar `["brave", "duckduckgo"]` e `You Get` recebe fallback `["duckduckgo", "brave"]` (sempre `INDEX_ONLY`, nunca entra sem validação live forte).

## Darty

O catálogo público da coleção é agora consultado primeiro, com no máximo
3 páginas de 250 produtos. O limite técnico do código é 4 páginas. URLs
repetidas são deduplicadas; páginas repetidas interrompem a paginação.

A decisão de evitar HTML/sitemap conta apenas produtos elegíveis, com preço
finito dentro do orçamento e sem indicação explícita de falta de stock.
Se a fonte falhar ou ficar abaixo do mínimo, regressa a descoberta anterior.
Um erro numa página posterior preserva os candidatos válidos já recolhidos.

O catálogo continua a produzir `catalog_json_seed`: a ficha e os guards
existentes confirmam specs e preços antes da avaliação. A alteração não cria
prova HIGH, não inventa scores e não modifica regras de alerta.

`catalog_json_exhausted=false` significa que o catálogo não foi percorrido
até ao fim. É cobertura limitada pela configuração, não cobertura completa.

## Diagnóstico reproduzível

No GitHub, executar manualmente o workflow **Diagnosticar acesso às lojas**.
Na máquina onde se pretende correr o coletor:

```bash
python -m pip install -r requirements.txt
python scripts/store_access_probe.py --stores Darty Worten CHIP7 PcComponentes PCDiga --output /tmp/store-access.json
```

O comando importa o runtime real, lê a aprendizagem e faz pedidos públicos
limitados. Não chama o motor de notificações nem escreve em `data/`.
Os hashes dos ficheiros de estado são comparados antes/depois.

`--full-run` faz uma execução completa numa cópia temporária, com NTFY e Awin
desativados; preserva o estado do checkout. O artefacto é o resumo da run.
Os diagnósticos não devem ser executados em loop para tentar vencer bloqueios.

## Ler o resultado

`run.access_health` distingue descoberta atual, apenas histórico, bloqueio e
resposta sem produtos. Mostra HTTP da categoria, estado do feed, contagens e
se o orçamento de pedidos foi atingido. CI verde prova testes, não cobertura.

## Lojas que continuam bloqueadas

- Worten e PcComponentes: configurar `AWIN_DATAFEED_API_KEY` em GitHub Actions
  apenas depois de obter acesso aos respetivos feeds. Ver `AWIN_FEEDS.md`.
- CHIP7: não há um advertiser/endpoint de feed autorizado verificado nesta
  integração. É necessário um feed fornecido pela loja ou demonstrar acesso
  normal no ambiente onde o coletor ficará instalado.
- Um coletor noutro ambiente só deve ser proposto depois de o mesmo diagnóstico
  provar que categoria e fichas funcionam aí. Não presumir que resolve 403.
- Não usar cookies de terceiros, proxies, solver de CAPTCHA ou APIs privadas.

Nenhuma destas dependências foi declarada resolvida pela alteração.


## Auditoria das ofertas antigas

A auditoria #34657917070 encontrou as 41 ofertas Darty aceites na run #198:
40 já tinham `stock=false`, confirmado pelo catálogo; apenas 1 tinha stock.
As 750 entradas consultadas resultaram em 463 URLs elegíveis distintas,
402 sem stock e 61 com stock (incluindo preços fora do orçamento).
A queda da contagem bruta não representava a perda de 22 ofertas disponíveis.

O catálogo também conserva preços base quando a ficha tem uma promoção.
Os seeds passam a obter o preço da evidência atual da ficha, conservando
a indicação original em `specs.catalog_price_hint`. Não há promoção de
confiança MEDIUM para HIGH. Preços suspeitos continuam a exigir a confirmação
forte definida no Price Guard, e conflitos reais continuam em quarentena.

Nas runs seguintes, a mesma URL pode reutilizar o preço confirmado da ficha
durante o TTL já configurado (24h), desde que o preço indicativo do catálogo
não tenha mudado. Quando muda ou expira, a Coverage Guard exige refresh live.
Sem refresh, o candidato cached fica em quarentena.

A quota máxima de refresh de preços sobe de 12 para 48 para permitir renovar
os portáteis ativos da Darty; mantém os limites globais de 90 detalhes,
300 pedidos e 60 pedidos por loja. A quota é um máximo, não uma meta.

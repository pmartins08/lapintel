# Acesso às lojas

## Estado verificado (Fase 4.8 — `2026-12-23`)

Base: `9.0.0` estável + Fase 4.8 (`a928e10` → Run `#586` em fallback automático `ubuntu-latest`).

### Produção GitHub Actions (`ubuntu-latest`, Run `#586` — `2026-12-23`)
- **Workflow híbrido validado (`choose-runner` → fallback automático `ubuntu-latest`):** `completed / success` em **`10m 10s` workflow (`541,54 s` tracker — `-17,5%` mais rápida que a `#584`)**, **`selectolax==1.0.2`** instalado em Linux Python 3.11 e **`501/501` testes** verdes.
- **`394` descobertos · `394` avaliados · `205` aceites (`100%` avaliados; `7` OURO)** em `9/15` lojas na janela (`UPTECHBOX 39`, `Darty 34`, `Tek4life 30`, `FNAC 27`, `Auchan 23`, `Globaldata 18`, `Clickfiel 16`, `MEO 10`, `Radio Popular 8`; `Novo Atalho` com oscilação transitória na Azure após ter feito `16` aceites na `#584`).
- **Limpeza de estado comprovada:** `data/access_learning.json` caiu de **`1.206,0 KB` → `828,0 KB` (`-31,3%`, `auto_keys_left: 0`)**; `data/history.json` baixou de **`26.238,2 KB` → `25.465,9 KB`** logo na primeira run.

### Modo Residencial (`LAPINTEL_RESIDENTIAL_ACCESS=1`, benchmark local isolado)
- **Novo recorde histórico absoluto:** **`556` descobertos · `427` avaliados · `220` aceites em `744,52 s` (`12m 24s` < `15 min`)**, `validate_decision_run.py` com exit `0`, **`14/15` lojas com candidatos (`15/15` sem bloqueio WAF)**.
- **`CHIP7` desbloqueada** via sitemap oficial (`11` cand. / `11` eval. / `2` aceites, matching cross-store real); **`PCDiga` expandida** para `21` cand. / `16` eval. / `5` aceites após correção de `<li><strong>` em `scraper.pairs()`, fallback `<link rel="canonical">` em `tracker.jsonld_primary_product()` e remoção de `™`/`®`/`℠` em `scraper.norm()`.
- **`PcComponentes` (`72` cand.) e `You Get` (`16` cand.):** descobertas em IP residencial, mas os primeiros `22`/`5` itens avaliados foram `ram_8gb` e o teto de `360` detail fetches esgotou antes dos restantes. **`Worten`:** `search_index` devolveu `0` URLs nesta tentativa (candidata a afinação fina futura).

### Arquitetura Híbrida e Caminhos Futuros `0 €` para Regresso à Cloud
- **Agora:** `.github/workflows/tracker.yml` suporta `runner_mode` (`auto` / `self-hosted` / `cloud`) com job `choose-runner` (`ubuntu-latest`, `3 s`). Se existir um runner `self-hosted` online e livre (verificado via `RUNNER_CHECK_TOKEN`, opcional e só de leitura), corre em modo residencial (`LAPINTEL_RESIDENTIAL_ACCESS=1`); caso contrário, cai automaticamente e sem erro para `ubuntu-latest`.
- **Futuro a `0 €/mês` (100% cloud):**
  1. **Oracle Cloud Always Free** (VM Linux gratuita 24/7 com o mesmo `self-hosted` runner, testada com `scripts/store_access_probe.py`);
  2. **Datafeeds oficiais gratuitos** (**TradeTracker PT** `0 €` para `You Get`, **Awin** custo líquido `0 €` para `PcComponentes`, `Worten`, `Globaldata` e `Auchan`);
  3. **Outras clouds free-tier** (Fly.io / Render / Koyeb) validadas previamente via `store_access_probe.py`, mantendo sempre o fallback `ubuntu-latest`.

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

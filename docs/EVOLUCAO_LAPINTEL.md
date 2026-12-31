# Evolução do Rastreador de Portáteis (LapIntel PT) — V1 → V8.8.4 → V9 → V10

> De um script simples para vigiar o preço de um único ASUS TUF a um motor auditável de inteligência de mercado de portáteis em Portugal, preparado para a próxima geração multi-agente.

---

## V1 — A ideia inicial: um portátil, várias lojas

No início, o sistema não tentava decidir qual era o melhor portátil do mercado. Essa escolha já tinha sido feita à mão: o alvo era um **ASUS TUF** específico.

```text
[ASUS TUF escolhido manualmente]
        │
        ▼
  Procurar em várias lojas
        │
        ▼
  Extrair preços ──► Comparar ──► Notificar
```

Parecia um problema pequeno, mas expôs logo todos os desafios que moldariam o projeto inteiro: HTML inconsistente entre lojas, preços carregados apenas via JavaScript, promoções com valores antigos misturados, sistemas anti-bot, produtos com nomes quase iguais e fichas técnicas incompletas.

---

## V2 → V4 — Aprender a observar o mercado

- **V2 — A extração passa a ser o problema principal:** o mesmo preço podia surgir no HTML visível, em meta tags, em JSON estruturado (`JSON-LD`) ou apenas depois de JavaScript.
- **V3 — Experiência fora do GitHub (Apify):** o projeto passou temporariamente pelo Apify para testar infraestrutura dedicada a scraping e automação de browser.
- **V4 — Primeira prova de conceito real:** o sistema conseguiu extrair o preço do ASUS TUF em praticamente todas as lojas pretendidas (com a Worten a manter-se como a exceção mais resistente). Provado o conceito, o projeto regressou ao GitHub.

---

## V5 — A pergunta que mudou o projeto

A grande viragem não foi técnica — foi conceptual:

> *"Se já conseguimos comparar este portátil entre lojas, porque temos de ser nós a escolher manualmente todos os modelos que o sistema analisa?"*

```text
ANTES (V1–V4):  Nós escolhemos ──► Sistema compara
AGORA (V5+):    Sistema descobre ──► Sistema analisa ──► Sistema escolhe
```

Aqui o projeto deixou de ser um simples rastreador de preços e começou a tornar-se um **motor de descoberta e decisão**.

---

## V6 — Nasce o cérebro

Para escolher autonomamente, o sistema precisava de traduzir *"o que é um bom portátil para este utilizador"* em critérios objetivos. Nasceu o cérebro de quatro dimensões:

- **FEUP** — produtividade, engenharia, programação e utilização universitária;
- **Gaming** — desempenho gráfico e adequação a jogos;
- **Longevidade** — margem de RAM, CPU e GPU para vários anos de uso;
- **Portabilidade** — peso, autonomia e adequação ao transporte diário.

CPU, GPU, RAM, SSD, VRAM e ecrã deixaram de ser texto solto e passaram a variáveis estruturadas de decisão. Na mesma fase, o workflow ganhou velocidade ao remover dependências pesadas como Playwright/Chromium.

---

## V7 — Qualidade não chega: nasce o Value

Um portátil excelente a 3.000 € não é automaticamente uma boa compra. A V7 introduziu o **Value Score**, cruzando capacidade técnica, perfil de utilização e preço real, e organizou o mercado em patamares claros:

```text
Bronze  ──►  Prata  ──►  Ouro  ──►  Diamante
```

---

## V8.0 → V8.7 — De script isolado a sistema modular

A linha V8 transformou anos de aprendizagem incremental numa arquitetura em camadas, onde cada problema fica contido num módulo responsável:

```text
Mercado ──► Descoberta ──► Extração ──► Identidade ──► Validação ──► Cérebro ──► Value ──► Decisão ──► ntfy
```

- **V8.1 → V8.4 — Acesso adaptativo e budgets formais:** o crawler passou a aprender quais métodos e perfis (`curl_cffi`) funcionavam melhor em cada loja e impôs limites estritos de pedidos, tempo, páginas e fichas. Regra de ouro: **nenhuma loja pode comprometer a execução inteira**.
- **V8.5 — Paginação, cache útil e histórico:** as especificações relativamente imutáveis passaram a ser reutilizadas por cache, mantendo o preço com tratamento mais volátil.
- **V8.6 → V8.7 — Matching cross-store e identidade progressiva:** o sistema começou a reconhecer quando duas URLs de lojas diferentes apontam para a mesma configuração, usando EAN/GTIN, MPN, SKU e hardware (`EXATO · FORTE · PROVÁVEL · NÃO FUNDIR`), enriquecendo a identidade progressivamente ao longo das execuções.

---

## V8.8 → V8.8.4 — Aprender a desconfiar dos próprios dados

Um erro marcante moldou toda a segurança do projeto: um portátil próximo de **4.999 €** foi lido como **499 €**. O cérebro cumpriu o seu papel e classificou-o como uma oportunidade extraordinária — o problema estava **antes** do cérebro.

- **V8.8 — Price Guard:** o preço deixou de ser um número cego e passou a exigir evidência independente (JSON-LD, metadata, preço visível). Sem confirmação suficiente, a oferta entra em **quarentena** (`PRICE_UNCONFIRMED` / `PRICE_CONFLICT`) e nunca gera um falso Diamante.
- **V8.8.2 — Market Guard (desacordo de mercado):** se várias lojas concordam num preço próximo de 1.500 € para o mesmo EAN/MPN exato e uma loja isolada anuncia 499 € sem prova forte, o sistema coloca-a em quarentena.
- **V8.8.3 — Brain Guard:** camada de regressões testadas para corrigir lacunas técnicas comprovadas — como a longevidade de capacidades intermédias de RAM (24 GB) — sem reescrever arbitrariamente o cérebro base.
- **V8.8.4 — Verified Market Outlier:** o sistema aprendeu o inverso do problema anterior — **um preço muito abaixo do mercado pode ser uma promoção real**. Quando a própria ficha comprova o preço com evidência `HIGH`, o desconto sobrevive ao desacordo de mercado. Nesta versão entrou também a **Darty** e o heartbeat redundante no workflow.

---

## V8.8.5 → V8.8.9 — Promo Intelligence, GPU/iGPU, Cobertura Resiliente e Fecho da Era V8

As últimas revisões da linha V8 levaram o motor à maturidade operacional e consolidaram a identidade **LapIntel PT — Laptop Market Intelligence Engine**:

- **V8.8.5 — Promo Intelligence e histórico de 90 dias:** campanhas deixaram de ser páginas isoladas e passaram a alterar o preço efetivo e o Value; o histórico ganhou uma janela diária compacta de 90 dias por EAN/MPN.
- **V8.8.6 — Confiança GPU e eficiência:** Ouro e Diamante passaram a exigir GPU confirmada por modelo e classe conhecida; rotas promocionais passaram a ser medidas pelo rendimento.
- **V8.8.7 — iGPU Intelligence:** gráficos integrados modernos (como **Intel Arc 140V/130V** e **AMD Radeon 780M/860M/880M/890M**) deixaram de cair todos no fallback genérico e ganharam classes próprias e conservadoras.
- **V8.8.8 — Coverage Guard e `state_epoch`:** proteção de rotas improdutivas em cooldown, recuperação controlada de leads e introdução de época de estado (`8.8.8-refresh-1`) para merges seguros sem perder aprendizagem.
- **V8.8.9 — Reorganização e fecho do ciclo V8:** módulos auxiliares organizados em `src/`, fallback de catálogo JSON público da **Darty**, suporte opcional a feeds Awin e influência contínua do Gaming no tier (`Value > 120 ⇒ DIAMANTE`).
  - **Marco validado V8.8.9:** **325 testes**, **9 lojas** (6/9 úteis), **356 candidatos**, 300 avaliados e **230 aceites** em 341,6 s — com destaque para a campanha paginada da Rádio Popular (*50 € por cada 250 €*), que trouxe 3 Diamantes à tona (Lenovo Legion 5 `123,6` e dois ASUS TUF A16 `123,3` e `121,9`).

---

## V9.0.0-beta.1 → V9.0.0-beta.12 — Decision Truth, Expansão a 15 Lojas e Compra Concluída

Entre setembro e outubro de 2026, a linha V9 beta refinou o rigor económico e técnico até concretizar o objetivo que deu origem ao projeto:

- **V9.0.0-beta.1 → beta.9 (Decision Truth e identidade forte):**
  - Unificação da verdade de decisão em histórico, resumos e auditoria E2E.
  - Deteção de promoções live na ficha, alertas de quedas materiais de preço, GTIN canónico e discovery por índice de pesquisa (`INDEX_ONLY` nunca entra no cérebro sem confirmação live `HIGH`).
- **V9.0.0-beta.10 (Expansão 9 → 15 lojas e abertura de marcas):**
  - Orçamento ajustado para **1.400 € preferencial / 1.600 € máximo** e limiar **Diamante ≥ 120**.
  - Adição de 6 novas fontes (**You Get, Tek4life, Auchan, MEO, Clickfiel e Novo Atalho**), passando de 9 para **15 lojas configuradas**, e inclusão de **Acer** e **Gigabyte** nas marcas elegíveis.
- **V9.0.0-beta.11 (Disponibilidade obrigatória e contexto técnico no cérebro):**
  - Ofertas sem stock confirmado ou com entrega por provar passaram a ser barradas **antes** do cálculo de Value (sem tier nem alerta).
  - **TGP** (com curva limitada e não linear) e qualidade real do ecrã (**brilho SDR em nits, gamut sRGB/DCI-P3/NTSC, tipo de painel e área útil**) passaram a pontuar dentro do cérebro.
- **V9.0.0-beta.12 (Compra concluída e manutenção silenciosa):**
  - O objetivo real cumpriu-se com a compra do **ASUS TUF A16 adquirido na Worten**.
  - Consolidação da **fórmula unificada do Value** (`0,80 × BaseValue + 0,20 × (Gaming × 1,5) + BonusHistorico`, teto 150), custo mandatório de **+110 € para equipamentos Sem SO / FreeDOS** (incluído no teto de 1.600 €), exclusão estrita de **teclados espanhóis (`ES`)** e **artigos usados/recondicionados/exposição**, histórico 30/60/90 dias e passagem a **manutenção silenciosa** (NTFY exclusivo para **Diamante ≥ 120** em stock, heartbeat desligado).

---

## V9.0.0 Estável & Nova Fase de Evolução (Novembro–Dezembro 2026 — Fases 1 a 4.5)

A partir da baseline `beta.12`, iniciou-se uma nova etapa focada em qualidade de dados, eliminação de falsas rejeições, inteligência económica de mercado, performance e preparação arquitetural para a V10.

```text
[V9.0.0-beta.12]
      │
      ▼
 Fase 1: Sync 6h/24h + Refreshes 12→48 + Lenovo/HP ──► V9.0.0 Estável (+45,7% aceites)
      │
      ▼
 System Guardian: 8 Pilares Inegociáveis + Auditoria obrigatória no CI
      │
      ▼
 Fase 2: Profundidade 9 Lojas + Recuperação Darty (0→28 aceites) + SO PT + Contratos V9↔V10
      │
      ▼
 Fase 3: Deteção de Falsos Saldos (ARTIFICIAL_DISCOUNT) + Volatilidade (Run #514: 194 aceites)
      │
      ▼
 Fase 4.1 & 4.2: Dispersão Cross-Store + fast_html + Reutilização DOM (360→120 parses) + V10 SDK
      │
      ▼
 Fase 4.3 (Opção B): Enriquecimento Técnico de SKU — TGP (9,1%→27,3%), Ecrã e HP/Lenovo (476 testes)
      │
      ▼
 Fase 4.4 (Caminho 1): Disponibilidade Clickfiel (JSON-LD defensivo) & Refreshes Justos RP/Auchan (479 testes)
      │
      ▼
 Fase 4.5 (Caminho 2): Ponte Real V9↔V10 (--audit-history) & Otimização de Promoções (482 testes)
```

### Fase 1 & Promoção a V9.0.0 Estável
- **Desacoplamento temporal 6h vs. 24h (`src/availability_guard.py`):** sincronização entre o TTL curto de disponibilidade (**6 horas**) e a cache de hardware (**24 horas**), forçando refresh live quando o stock expira em lojas sem texto explícito na listagem (`Auchan`, `Clickfiel`, `Rádio Popular`, `Darty`).
- **Refreshes e enriquecimento oficial:** quota de refreshes de preço live alargada de **12 → 48** por execução; reabertura gradual de fichas antigas sem `os_status`; ativação oficial de **Lenovo PSREF** e **HP Support** (`8/run`, `4/marca`).
- **Promoção a `9.0.0` Estável:** validada em produção com uma subida de **94 → 137 ofertas aceites (+45,7%)**, reativando candidatos em Novo Atalho, Rádio Popular, Tek4life e UPTECHBOX.

### System Guardian — Os 8 Pilares Inegociáveis
- Instituição do **Agente 4 — Salvaguardador do Sistema** (`docs/SYSTEM_GUARDIAN_BASELINE.md` e `scripts/system_guardian_audit.py`), integrado como barreira obrigatória no CI (`.github/workflows/ci.yml`).
- Protege automaticamente com protocolo de veto os 8 pilares fundamentais: foco exclusivo em portáteis, fórmula unificada do Value, penalização de +110 € sem SO, exclusão de teclados `ES` e usados/exposição, orçamento 1.400 €/1.600 €, alertas NTFY apenas Diamante ≥ 120 em stock, sincronização 6h/24h e integridade total da suite de testes.

### Profundidade nas 9 Lojas Ativas & Recuperação da Darty (Fase 2)
- **Profundidade controlada nas 9 lojas ativas:** expansão de limites por loja (`max_requests_per_store` 60 → 65, novas rotas gaming e limites de catálogo JSON) mantendo o teto global seguro, acompanhada por **isolamento de variantes em cache por EAN/MPN** para impedir mistura de configurações na mesma URL.
- **Recuperação da Darty:** endurecimento das expressões regulares de entrega ao domicílio em `availability_guard.py`, distinguindo inequivocamente entre *entrega ao domicílio confirmada*, *apenas recolha em loja* e *esgotado*. Na **Run #514**, a Darty passou de **0 para 28 ofertas aceites**, com **0 rejeições por disponibilidade**.
- **SO em lojas portuguesas & Contratos V9 ↔ V10:** reconhecimento de abreviaturas PT (`s/ so`, `s/ s.o.`, `nao incluido`, `w10`/`w11`) em `src/purchase_policy.py` e formalização dos contratos canónicos de interface (`DiscoveryCandidate`, `LaptopSpecExtraction`, `DealDecision`) em `src/agent_contracts.py`, já ligados ao enriquecimento oficial (Lenovo PSREF / HP Support) e ao protótipo V10.

### Fase 3 — Deteção de Falsos Saldos e Volatilidade de Preços
- Implementação de `evaluate_promotion_authenticity` e cálculo de `volatility_pct` / `delta_vs_median_pct` em `src/historical_guard.py`.
- O motor distingue agora **descontos genuínos (`GENUINE_DISCOUNT`)** de **falsos saldos (`ARTIFICIAL_DISCOUNT`)** — campanhas que sobem artificialmente o preço antes de "baixar" de volta à mediana habitual — e **bloqueia o bónus histórico** sempre que a promoção é inflacionada.
- **Validação em produção (Run #514):** **374 candidatos descobertos**, **300 avaliados**, **194 ofertas aceites** e **549 identidades** com série temporal em `data/price_history.json` (com 889 ofertas distintas preservadas no histórico local).

### Fase 4.1 & 4.2 — Dispersão Cross-Store, Otimização de Parsing e Ponte V10 SDK *(concluído localmente)*
- **Comparador de dispersão cross-store (`src/matching_guard.py`):** para o mesmo EAN/MPN sem conflitos técnicos, calcula `best_store`, `best_price`, mediana dos pares e spread (`€` e `%`), classificando cada oferta como `MARKET_LEADER`, `MARKET_ALIGNED`, `UNCOMPETITIVE_VS_PEERS` ou `SINGLE_STORE` (identificados **114 grupos multi-loja** nos dados locais).
- **Otimização de parsing HTML/JSON e reutilização de DOM:**
  - Criação de `src/fast_html.py` (com suporte a `selectolax` opcional e fallback transparente para `BeautifulSoup`) e pré-filtros de challenges/JSON em `tracker.py`.
  - Partilha do DOM já parseado (`response._parsed_soup`) entre `tracker.enrich()`, `availability_guard.py` e `product_promotion_guard.py`, reduzindo os parses completos de HTML de **360 → 120** por ciclo e acelerando `tracker.classify()` em **6,5x**.
- **Ponte completa com o V10 SDK:** integração dos sinais da Fase 3 (falsos saldos) e Fase 4 (competitividade cross-store) na tool `evaluate_laptop_deal_v10` e em `DealDecision` do protótipo `scripts/v10_agent_prototype.py`.

### Fase 4.3 / Opção B — Enriquecimento Técnico de SKU: TGP, Ecrã e SO *(concluído localmente — 476 testes)*
- **Propagação cross-store conservadora por EAN exato (`src/spec_truth_guard.py`, Escolha 2):** partilha automática entre lojas apenas de especificações físicas imutáveis do mesmo SKU (**TGP, brilho em nits, gama sRGB/NTSC/DCI-P3 e tipo de painel**), mantendo o **Sistema Operativo isolado por loja** para evitar assumir Windows onde uma loja vende FreeDOS.
  - *Impacto validado em simulação sobre as 193 ofertas reais do último snapshot:* `25` grupos aproveitados (`58` campos preenchidos sem nenhum pedido HTTP extra); **TGP em GPU dedicada subiu de `3/33` (`9,1%`) para `9/33` (`27,3%`)**, **brilho subiu de `70` para `93` (`48,2%`)** e **painéis de `97` para `119` (`61,7%`)**, mantendo **0 alterações indevidas de `os_status`**.
- **Ativação inteligente de fontes oficiais (`src/manufacturer_source_guard.py` e `hp.py`):** a falta de TGP em GPU dedicada ou a ausência de brilho/sRGB/SO passa a acionar consultas ao **Lenovo PSREF** e ao **HP Support** (transferindo também `sRGB` e `os_status` oficial quando desconhecido na loja). O conector HP reconhece agora códigos HP Portugal diretamente no título (`34/37` portáteis HP resolvidos nos dados locais).
- **Expansão dos extratores de fichas (`scraper.py`, `technical_context_guard.py`, `purchase_policy.py`):** suporte para etiquetas de gama de cores (`Gama de cores`, `Color gamut`, `sRGB`), variações de potência gráfica (`MGP`, `Max TGP`), `nit` singular e abreviaturas de sistema operativo (`W11H`, `Win11Pro`, `No Operating System`).

### Fase 4.4 / Caminho 1 — Desbloqueio de Disponibilidade em `Clickfiel`, `Rádio Popular` e `Auchan` *(concluído localmente — 479 testes)*
- **Proteção contra falsos positivos de stock (`scraper.py`):** expressões como *"brevemente disponível"*, *"disponível brevemente"*, *"notificação de stock"* e *"alerta de stock"* passaram a marcar explicitamente sem stock (`SNO`), impedindo que fichas esgotadas fossem confundidas por conterem a palavra *"disponível"*.
- **Uso defensivo de `stock` do JSON-LD (`tracker.py`):** `tracker.enrich()` cruza agora `structured.get("stock")` com `scraper.stock(text)` — rejeitando sempre (`False`) se qualquer uma das fontes acusar esgotado e aproveitando `schema.org/InStock` quando o texto da loja não usa os marcadores habituais.
  - *Validação ao vivo sobre ficha real da Clickfiel:* `HTTP 200`, `stock=True`, preço `1464.9 €`, `availability={'status': 'AVAILABLE', 'eligible': True, 'source': 'live_stock'}` (preservando intacto o controlo estrito de entrega ao domicílio da Darty).
- **Repartição equilibrada (*round-robin*) dos 48 *price refreshes* (`tracker.py`):** `_select_balanced_price_refreshes()` distribui por rondas entre lojas as mesmas 48 vagas globais, garantindo vagas reais de renovação de disponibilidade (6h) para `Rádio Popular` e `Auchan` sem aumentar o teto de pedidos HTTP.

### Fase 4.5 / Caminho 2 (Opção A) — Ponte Real V9 ↔ V10 (`--audit-history`) e Otimização de Promoções *(concluído localmente — 482 testes)*
- **Auditoria real do mercado no protótipo V10 (`scripts/v10_agent_prototype.py`):** adição de `audit_real_history_top_deals()` e das flags `--audit-history [N]`, `--all-history` e `--table`. Audita o snapshot mais recente de `data/history.json` + `data/price_history.json` preservando o Value/Tier oficial do cérebro V9 e enriquecendo cada oferta com falsos saldos/volatilidade (Fase 3) e melhor concorrente cross-store (Fase 4.1) no contrato canónico `agent_contracts.DealDecision`.
- **Otimização de leitura de promoções (`src/promotion_value_guard.py`):** interrupção imediata de `_product_context()` acima de `18.000` caracteres (evitando serializar `<body>`/`<html>` desnecessariamente) e pré-filtro `_PROMO_TEXT_HINTS` em `parse_promotion_text()` para saltar expressões regulares quando não há indicadores promocionais.
- **Robustez temporal em testes (`tests/test_historical_guard.py`):** atualização do teste de idempotência de `merge_price_history` para usar data relativa ao dia atual em vez de data fixa sujeita a expirar a janela de 90 dias.

### Fase 4.6 — Recuperação de Lojas, Deduplicação Shopify, SSR Next.js e Novo Recorde (< 15 min)
- **Recuperação real da `Clickfiel` (`config/config.json` + `src/price_guard.py`):** URL atualizado para `/categorias/computadores/portateis/portateis` com paginação `?pagina={page}` (6 páginas, excluindo `/portateis-recondicionados`) e seletor `div.price.new` que eleva a confiança de preço na ficha para `HIGH` (`['jsonld', 'visible']`).
- **Canonicalização Shopify (`scraper.py`, `tracker.py`, `src/promotion_engine_v3.py`):** URLs `/collections/<x>/products/<slug>` passam a ser canonicalizados para `/products/<slug>`, eliminando duplicados da `UPTECHBOX` no Top 5 e libertando vagas de detalhe.
- **Resiliência HTTP e coleções gaming (`tracker.py`, `src/catalog_guard.py`, `src/sitemap_strategy_epoch_guard.py`, `src/awin_feed_guard.py`):** `profile_order()` mantém 3 perfis testados quando não há perfis novos; `catalog_guard._single_public_fetch()` tenta o 2.º perfil em bloqueio; suporte a `extra_catalog_json_urls` (`Tek4life`, `UPTECHBOX`, `Darty`); fallback `duckduckgo` ativado em `PcComponentes` e `You Get`; IDs Awin preparados atualizados com `Globaldata (28815)` e `Auchan (30759)`.
- **Fallback SSR Next.js (`scraper.py`):** extrator conservador para `self.__next_f.push` (`PCDiga`), ativado apenas quando JSON-LD, cartões e âncoras devolvem `0` itens, recuperando título completo, `ean`, `mpn`, `price` e `stock`.
- **Expansão de paginação e capacidade (`< 15 min`):** rotas expandidas em `Auchan`, `Globaldata`, `FNAC` e `MEO`, `detail_fetch_workers: 10`, `max_evaluated_per_run: 650`, `max_detail_fetches_per_run: 280`, `max_requests_per_run: 800`, `max_price_refreshes_per_run: 140`, `RUN_MAX_MINUTES: 12` (preservando os 8 Pilares do **System Guardian** intactos).
- **Novo recorde comprovado:**
  - **GitHub Actions Run `#572` (`ubuntu-latest`, `2026-12-20`):** `completed / success` em **`12m 56s` (`776 s` workflow / `737,5 s` tracker)**, **`383` avaliados** (recorde anterior: `300`, **`+27,7%`**), **`160` aceites** no resumo da run (`158` entradas únicas persistidas em `data/history.json`; recorde anterior: `138` com duplicados), **`10/10` lojas acessíveis na cloud ativas em simultâneo** (`FNAC 30`, `Globaldata 30`, `Novo Atalho 18`, `Auchan 17`, `Tek4life 15`, `Clickfiel 14`, `MEO 12`, `Radio Popular 10`, `UPTECHBOX 9`, `Darty 5`), `17` grupos multi-loja, `16` falsos saldos detetados e `12` descontos genuínos.
  - **Full-run local isolada (IP residencial PT, sem NTFY):** **`483` descobertos, `381` avaliados, `173` aceites em `738,43 s` (`12m 18s`)**, com **`13/15` lojas ativas** (incluindo `PcComponentes 13`, `You Get 9` e `PCDiga 3` via SSR Next.js).

### Fase 4.7 — Polimento Fino V9: Pré-Filtro Conservador `8GB` e Reserva de `price_refreshes` (`1da13c2`)
- **Salto seguro de ficha em `<= 8 GB RAM` explícito no título (`tracker._title_explicitly_low_ram`):** evita desperdiçar pedidos HTTP de detalhe em portáteis que já declaram `4GB`/`8GB` de RAM no título (protegido contra falsos positivos de VRAM em GPUs dedicadas como `RTX 5060 8GB`), mantendo a avaliação e rejeição `ram_8gb` intactas.
- **Reserva garantida e fila prioritária para `price_refreshes` (`tracker._allocate_detail_slots`):** reserva até `120` slots para confirmação de preço live e submete `price_fetch` antes de `to_fetch`, eliminando bloqueios por prazo/timeouts em fichas novas.
- **Capacidade afinada:** `max_detail_fetches_per_run: 360`, `max_price_refreshes_per_run: 180`, `price_refresh_reserved_slots: 120`, `detail_fetch_workers: 8`, `RUN_MAX_DETAIL_FETCHES: 360` e **`494` testes unitários** (`tests/test_detail_slot_allocation.py`).
- **Novo recorde absoluto em produção — GitHub Actions Run `#584` (`2026-12-23`):** **`completed / success` em `656,23 s` tracker (`11m 32s` workflow — `40 s` mais rápida que a `#583`)**, **`442` avaliados** (`451` no recorde de *warm cache* de `2026-12-21`), **`210` aceites** (`+52,2%` vs. `138` antigos; `+23,5%` vs. `170` da `#583`), **`305/360` detalhes**, **`180/180` price refreshes** (`Darty 34`, `Tek4life 29`, `FNAC 27`, `Globaldata 25`, `UPTECHBOX 25`, `Auchan 19`, `Clickfiel 16`, `Novo Atalho 16`, `MEO 10`, `Radio Popular 9`), **`27` grupos multi-loja**, **`27` falsos saldos detetados** e **`30` descontos genuínos**.

### Fase 4.8 — Limpeza Code Review, Correções PCDiga/GPU (`RTX™`), Modo Residencial e Workflow Híbrido (`a928e10`)
- **Limpeza cirúrgica e thread-safety:** agregação/poda automática de chaves dinâmicas órfãs `auto_*` em `data/access_learning.json` (`1.206,0 KB` → **`828,0 KB`**, `-31,3%`, `auto_keys_left: 0`); sanitização de chaves privadas (`_purchase_item`) e truncagem de `evidencias` (`240` chars) antes de persistir em `data/history.json`; lock + reset por run em `src/manufacturer_source_guard.py`; `selectolax==1.0.2` adicionado a `requirements.txt`; remoção das campanhas expiradas de *Regresso às Aulas 2026* em `config/config.json` (mantendo `50_por_250_set_2026` exigida por testes); limpeza de `8` imports mortos e alinhamento de `tracker.py` com `version.py`.
- **Correções transversais descobertas ao vivo na `PCDiga`:** `scraper.pairs()` passou a ler `<li><strong>Label:</strong> Value</li>`; `tracker.jsonld_primary_product()` passou a usar `<link rel="canonical">` quando o JSON-LD `@type: Product` omite `url`; e `scraper.norm()` passou a remover `™`, `®` e `℠` antes de `NFKD` (antes, `RTX™ 5060` virava `rtxtm 5060` e falhava a deteção de GPU).
- **Modo residencial adaptativo (`LAPINTEL_RESIDENTIAL_ACCESS=1`) e workflow híbrido (`.github/workflows/tracker.yml`):** ativação do sitemap oficial em `CHIP7` e `PCDiga` + `4` queries `search_index` na `Worten` sem alterar o modo cloud; `access_mode()` em modo `normal` sob IP residencial; job `choose-runner` com fallback automático para `ubuntu-latest` (`shell: bash`, `${RUNNER_TEMP}`, `git config` local) e **`501/501` testes unitários** (`tests/test_residential_access_and_cleanup.py`).
- **Resultados verificados:**
  - **Benchmark local isolado (IP residencial PT, sem NTFY):** **novo recorde histórico absoluto** — **`556` descobertos · `427` avaliados · `220` aceites em `744,52 s` (`12m 24s` < `15 min`)**, **`14/15` lojas com candidatos (`15/15` sem bloqueio)**, `CHIP7` desbloqueada (`11/11/2`), `PCDiga` expandida (`21/16/5`), `PcComponentes` (`72` cand.) e `You Get` (`16` cand.) à espera de reserva de *detail slots* e `Worten` com `0` URLs via `search_index` nesta tentativa.
  - **GitHub Actions Run `#586` (`ubuntu-latest`, fallback automático):** **`completed / success` em `10m 10s` workflow (`541,54 s` tracker — `-17,5%` mais rápida que a `#584`)**, **`394` descobertos / `394` avaliados / `205` aceites (`7` OURO)** em `9/15` lojas (`UPTECHBOX 39`, `Darty 34`, `Tek4life 30`, `FNAC 27`, `Auchan 23`, `Globaldata 18`, `Clickfiel 16`, `MEO 10`, `Radio Popular 8`), `selectolax==1.0.2` validado em Linux Python 3.11 e `data/history.json` reduzido para `25.465,9 KB`.
- *Nota posterior:* no `PR #68`, o mecanismo de runner pessoal auto-alojado (`choose-runner` / `self-hosted`) foi removido do repositório público por segurança.

### Fases 0 e 1 — Segurança, Trust Gate e Observabilidade (`9.0.1` e `9.1.0`, Dezembro 2026)
- **Fase 0 (`9.0.1`, PR `#68`, merge `11fdfaa`):** consolidação do `PR #67` + `5666c82`; execução 100% em `ubuntu-latest` com actions fixadas por SHA-40 e `permissions` mínimas; eliminação de não-portáteis e confusão `GDDR*/VRAM → RAM` (`non_laptop_hist: 61 → 0`, `ram_vram_equal: 11 → 0`); deteção de stock limitada ao contentor do produto; **Diamond Alert Trust Gate**; padrão **outbox NTFY pós-persistência** (`runner.py flush-alerts`).
- **Fase 1 (`9.1.0`, PR `#69`, merge `f4cfd59`):** cobertura ponderada interna **$C_w$** (denominador `32`) e deteção automática de degradação silenciosa (`TIER1_CONSECUTIVE_ZERO`); auditoria reproduzível `scripts/golden_sample_audit.py`; `history_fallback` com confirmação live no `Novo Atalho`; propagação union-find de SO por `EAN`/`MPN` sem conflitos transitivos nem pontes ambíguas; contagem deduplicada de retenções Trust Gate.
- **Resultados verificados em produção (`#608`–`#610`, `2026-12-31`):** `3/3` runs consecutivas verdes em `main` (`560s`–`734s`, `200 / 197 / 167` aceites, **`10/15` lojas ativas**, **$C_w = 62,5\%$ (`20/32`)**), `0` não-portáteis no histórico e no Top 30, `5/5` ofertas `DIAMANTE` legadas retidas pelo Trust Gate, **`541` testes unitários** e **`8/8` pilares** do System Guardian.

---

## V9 — O que já foi alcançado vs. o que falta

A **V9.1.0** está em operação contínua sob a direção **Opção D — Evolução Híbrida**, mantendo total transparência sobre os limites reais do mercado:

### O que já foi alcançado na V9.1.0
- **Motor económico e confiança reforçada:** fórmula unificada do Value, penalização real de +110 € sem SO, TGP e ecrã no cérebro, veto a teclados `ES` e usados/recondicionados, **Diamond Alert Trust Gate** e **outbox NTFY pós-persistência**.
- **Operação segura, resiliente e auditável:** **`541+` testes unitários**, **System Guardian** (`8/8` pilares), workflows 100% `ubuntu-latest` com SHA-40 e `permissions` mínimas, cobertura ponderada **$C_w = 62,5\%$ (`20/32`)** em `10/15` lojas (`#608`–`#610`), `scripts/golden_sample_audit.py` e `access_learning.json` em `527,3 KB`.

### O que ainda falta resolver
1. **As 5 lojas bloqueadas por Cloudflare/WAF no GitHub Actions:** **PCDiga, PcComponentes, CHIP7, Worten e You Get** continuam bloqueadas no IP Azure da cloud. A política mantém-se firme: sem bypass de CAPTCHA nem anti-bot nem uso de IP residencial para contornar restrições; a cobertura sustentável na cloud depende de feeds oficiais autorizados (como **Awin** / **TradeTracker PT**) devidamente avaliados.
2. **Dívida técnica da Fase 2 (`V9.2`):** auditoria técnica dos Blocos 2–4, compactação segura de `data/history.json` (`24,8 MB`, sem reescrita destrutiva do Git) e evolução da `golden_sample_audit.py` para estratificação completa por loja, tier e confiança de preço.

---

## V10 — Estado atual do protótipo e caminho para a frente

A **V10 (Autonomous Market Intelligence Engine)** deixou de ser apenas uma ideia abstrata e já tem fundações concretas no repositório:

### O que já existe hoje
- **Arquitetura especificada (`docs/FUTURE_V10_ROADMAP.md`):** desenho de orquestração hierárquica multi-agente (`Coordinator Agent` → `store_catalog_scout`, `spec_extractor`, `deal_auditor`, sob fiscalização do `System Guardian`) com `BudgetConfig` nativo para controlo estrito de chamadas e tokens.
- **Contratos canónicos (`src/agent_contracts.py`):** schemas tipados (`DiscoveryCandidate`, `LaptopSpecExtraction`, `DealDecision`) com adaptadores bidirecionais V9 ↔ V10 que preservam intactas todas as regras matemáticas da V9.
- **Protótipo executável (`scripts/v10_agent_prototype.py`):** já funcional com o **Google Antigravity SDK** (e modo `--dry-run` offline coberto por testes unitários), integrando falsos saldos e competitividade cross-store e suportando execução híbrida: **Gemini Cloud**, **LiteRT on-device gratuito** (ex.: Gemma 4 em GPU/NPU) ou servidor local compatível OpenAI (**Ollama / LM Studio**).

### O que falta para a V10 completa
1. **Execução live multi-agente em modo consultivo (*shadow mode*):** ligar os subagentes à interpretação de campanhas e deteção de anomalias mantendo o motor V9 determinístico como autoridade final sobre Value, tiers, stock e alertas.
2. **Migração opcional de ficheiros JSON para Base de Dados:** substituir `history.json` e `price_history.json` apenas quando justificado por concorrência, retenção longa ou consultas (ex.: PostgreSQL via Supabase).
3. **Dashboard visual final:** interface leve para explorar histórico, dispersão cross-store, alertas de falsos saldos e decomposição do Value.

---

## Toda a evolução numa linha

```text
V1 (1 ASUS TUF)
  → V2–V4 (extração multi-fonte & Apify)
    → V5 (descoberta autónoma)
      → V6 (cérebro 4D)
        → V7 (Value & tiers)
          → V8.0–V8.7 (arquitetura modular, budgets, cache & matching)
            → V8.8–V8.8.4 (Price Guard, Market Guard, Brain Guard & Verified Outlier)
              → V8.8.5–V8.8.9 (Promo 90d, iGPU Intelligence, src/ & 325 testes)
                → V9 beta.1–beta.12 (15 lojas, TGP/ecrã, +110 € SO & compra do ASUS TUF A16)
                  → V9.0.0–V9.1.0 (System Guardian, hardening SHA-40/ubuntu-latest, Trust Gate, Outbox, C_w=62,5% & Golden Sample → 541+ testes)
                    → V9.2 (consolidação técnica & compactação history.json) → V10 (desacoplamento, BD & IA consultiva)
```

---

## De onde partimos e onde queremos chegar

```text
  [V1]      Vigiar o preço de 1 ASUS TUF escolhido à mão
   │
  [V5–V7]   Descobrir sozinho, avaliar em 4 dimensões e calcular Value
   │
  [V8.8]    Desconfiar dos dados: evidência multi-sinal, quarentena e mercado
   │
  [V9 beta] Expandir para 15 lojas, provar stock, incluir SO/TGP/ecrã e comprar o portátil
   │
  [V9.0–9.1] Segurança e verdade verificável:
            • System Guardian (8 pilares no CI) e 541+ testes
            • Hardening CI/workflows (ubuntu-latest, SHA-40, permissions mínimas)
            • Diamond Alert Trust Gate + outbox NTFY pós-persistência
            • 0 não-portáteis no histórico/Top 30, RAM≠VRAM e stock scoped
            • Cobertura ponderada C_w=62,5% (10/15 lojas nas Runs #608–#610) e Golden Sample
   │
  [V9.2→V10] Compactação segura, auditoria Blocos 2–4, desacoplamento,
            feeds oficiais, eventual BD dedicada e IA estritamente consultiva
```

---

## Em uma frase

O **LapIntel PT** começou por perguntar *"onde está mais barato este ASUS TUF?"*, evoluiu até descobrir, validar e apoiar uma compra real em Portugal com rigor económico, **`541+` testes** e **`8/8` pilares íntegros**, alcançou na **V9.1.0** segurança reforçada em `ubuntu-latest`, **Diamond Alert Trust Gate**, **outbox NTFY**, **`10/15` lojas ativas ($C_w = 62,5\%$)** e **`0` não-portáteis** nas Runs `#608`–`#610`, e avança agora para a consolidação estrutural da **Fase 2 (`V9.2`)**.

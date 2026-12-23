# Contabilidade de tokens e cache (REAL_EXECUTION_CLAUDE, exploratório)

**Correção importante (D-CRH1).** A versão anterior deste relatório trazia custo B/A = 0,44 nos pares longos. Estava errado: com `--resume`, o `modelUsage.costUSD` é **acumulado por sessão**, e o driver somou o valor de cada turno. Os **tokens** não foram afetados (vêm das chamadas do transcript, e batem com o `modelUsage` final de cada sessão). Todo custo abaixo usa incrementos por sessão. Foi achado pela revisão independente e conferido nos dados (P10 A: `cacheRead` acumulado 170k → 401k → 697k → … → 1,18 M, contra 160–300k por turno).

## Definições
- Campos brutos por chamada (`usage` do transcript): `input_tokens` (fresh), `cache_read_input_tokens`, `cache_creation_input_tokens`, `output_tokens`. Nunca somados em silêncio.
- **Contexto ativo (F1, DERIVED)** = `input + cache_read + cache_creation`. Não é definição oficial: foi validada porque, em toda sequência de chamadas consecutivas, o `cache_read` da chamada k+1 cobre ≥ 90 % do contexto ativo da k (100 % dos casos).
- **Tokens do provedor** = Σ (fresh + cache_read + cache_creation + output). Soma sem pesos, dominada pelo `cache_read` (≈ 95 %), que é o item mais barato. Por isso ela superestima a diferença em relação ao custo.
- Custo = `costUSD` com `costBasis: list` (**preço de tabela** informado pelo Claude Code). A conta usa assinatura; não é cobrança verificada.
- Não há tokenizador do Claude local: o conteúdo de retrabalho é ESTIMADO (caracteres ÷ 4).

## Estratos
Os 12 pares se dividem pelo que o B fez:
- **TRATADOS (3):** P09, P11, P12. O B trocou de sessão uma vez.
- **A/A (9):** P01–P08 e P10. O B nunca trocou de sessão e se comportou como o A. Só mostram o ruído entre execuções.

| Estrato (n) | Total do provedor B/A (razão dos totais; média geométrica; faixa por par) | `cache_read` B/A | `cache_creation` B/A | `fresh_input` B/A | `output` B/A | **Custo de tabela B/A** (totais; geom.; faixa) |
|---|---|---:|---:|---:|---:|---|
| Tratados (3) | **0,56**; 0,57; 0,42–0,74 | 0,53 | 1,06 | ≈ 1,0 | ≈ 1,0 | **0,90**; 0,90; 0,75–1,03 |
| A/A (9) | 0,92; 0,93; 0,75–1,12 | 0,92 | 0,88 | ≈ 1,0 | ≈ 1,0 | 0,93; 0,92; 0,74–1,06 |
| Todos (12) | 0,74; 0,82; 0,42–1,12 | 0,73 | 0,97 | 0,98 | 0,99 | 0,91; 0,92; 0,74–1,06 |

Totais (12 pares): A 17,70 M tokens e US$ 6,58; B 13,09 M tokens e US$ 6,01 (tabela completa por par em `PAIR_TABLES.md`).

## Leitura
1. **Tokens:** nos 3 pares tratados o B usou 42–74 % dos tokens do A. A redução está toda no `cache_read`, isto é, o contexto grande relido a cada chamada. Com 3 pares, o intervalo é só descritivo.
2. **Custo:** nos tratados, 0,90 (0,75–1,03). O ruído dos pares A/A tem média 0,93 e DP 0,10. **A economia de custo não é distinguível do ruído.** Um dos 3 tratados (P12) até custou 3 % a mais no B. O motivo provável é que o custo é dominado por `cache_creation` (escrita de cache, mais cara) e `output`, e nenhum dos dois caiu: o `cache_creation` até subiu 6 %.
3. **fresh_input é irrelevante** em Claude Code (2 a 4 tokens por chamada). O conteúdo novo entra como `cache_creation`.
4. **Sobrecusto MORSM:** 0 token do provedor (sem LLM auxiliar). Latência do driver: 1,6 s no total dos 12 braços B; cada handoff levou ≈ 0,2 s e 1.675–3.207 caracteres. O handoff já está contado no uso do próprio B. Economia líquida = bruta.
5. **Ordem e cache de 1 h do servidor:** os pares de maior economia em tokens (P09 e P11) rodaram A→B; um efeito do cache entre braços **não é verificável** com este material.

## Defeitos de contabilidade
- **D-CRH1:** custo acumulado somado a cada turno (descrito acima). O runtime congelado continua com o defeito, que só afeta os campos `cost_usd_list` e o teto de custo (conservador). A análise corrige. A correção no runtime fica para a versão 1.0.1.
- **D-CRH2:** `final.diff` usa `git diff` e omitia os arquivos novos (os documentos). Corrigido por `preserve_deliverables.py` (57 arquivos copiados com SHA-256 para `untracked/` de cada braço).
- O gasto total declarado no log da campanha (US$ 36,8) estava inflado pelo D-CRH1. O custo real a preço de tabela dos 24 braços do PILOT é de **US$ 12,6**, com 30,8 M tokens do provedor.

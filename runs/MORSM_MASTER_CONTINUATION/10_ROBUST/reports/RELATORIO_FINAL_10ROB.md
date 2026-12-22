# MORSM-AI — Passo 10-ROBUST: relatório final

- Data (UTC): 2026-12-21.
- Freeze: `43964246b13cd8374ad04e47e9897577fe1592855fc859b5571794e1d1d945a8` (46 arquivos).
- Protocolo pré-registrado: `planning/10ROBUST/docs/PROTOCOL_10ROB.md`.
- Estado: **`10ROBUST_PASS`**, com ressalvas da revisão adversarial (CONFIRMED_WITH_CAVEAT).

## 1. Objetivo e hipóteses

**Objetivo.** Verificar se os controles saídos do 08B.2 (P11) e do 09-MIX (MX_b20_AX_N, MX_b40_E_RN) mantêm qualidade e economia sob ruído de contexto mensurável, em famílias novas.

**Hipóteses**, por candidato contra o M0, com α = 0,01 (Bonferroni sobre 5 candidatos), LCB99 por bootstrap de famílias:
- H1: atende R1–R4 ao mesmo tempo;
- H0: viola pelo menos um.

## 2. Desenho

**Unidade e corpus.**
- Unidade experimental: família. DEV com 40 famílias inéditas RD*, 3 tamanhos (SMALL, MEDIUM, LARGE) e 8 arquétipos de 5 famílias cada.
- Ruído z:
  - Z0: limpo, seed s1;
  - Z1: bloco de log irrelevante de +25 % no início;
  - Z2: o mesmo bloco no fim;
  - Z3: limpo, seed s2.
- Verificações de contaminação: o bloco não contém resposta nem fato necessário. Fração real de ruído: 0,243.

**Braços.**
- Com chamadas: M0, M1, P11, MX_b20_AX_N e MX_b40_E_RN.
- Sem chamadas: P11G, derivado do P11 com M0 para os tipos git_diff/mixed. É uma hipótese pós-hoc vinda do 08B.2 (E4).

**Modelo.** qwen2.5-coder:7b Q4_K_M, digest dae161e2…, num_ctx 24 576, saída de até 128 tokens, integralmente na GPU (conferido a cada 25 chamadas).

## 3. Execução

| Fase | Planejado | Concluído | Interrompido | Rejeitado | Tokens | Horas | Gate |
|---|---|---|---|---|---|---|---|
| PILOT | 160 | 160 | 0 | 0 | 749 691 | 0,06 | PASS |
| DEV | 2 400 | 2 400 | 0 | 0 | 12 875 884 | 1,45 | PASS 11/11 |

O gate DEV verifica:
- cobertura;
- IDs únicos;
- ausência de abandono;
- metrologia T_in;
- L0;
- recovery contabilizado;
- ordem igual ao plano;
- nenhuma família consecutiva;
- todos os braços por caso;
- soma de tokens;
- ausência de truncamento.

Arquivo: `audit/DEV_10ROB_GATE.json`.

## 4. Resultados (DEV, 40 famílias)

| Braço | E(Q) | LCB99 E(Q) | Δ vs M0 | pior LCB99 Δ_Z | Economia | LCB99 econ. | CVaR10 perda | Pior arquétipo (Δ) | R1–R4 |
|---|---|---|---|---|---|---|---|---|---|
| M0 | 0,852 | 0,738 | — | — | 0 | — | 0,854 | — | referência |
| M1 | 0,846 | 0,731 | −0,006 | −0,092 (Z0) | 0,047 | 0,032 | 0,896 | documentation (−0,033) | falha R2, R3 |
| P11 | 0,854 | 0,740 | +0,002 | −0,025 | 0,534 | 0,422 | 0,896 | — (0) | **PASS** |
| P11G | 0,854 | 0,740 | +0,002 | −0,033 (Z1) | 0,375 | 0,244 | 0,854 | — (0) | **PASS** |
| MX_b20_AX_N | 0,810 | 0,673 | −0,042 | −0,125 (Z0) | 0,778 | 0,758 | 1,000 | json_tool (−0,25) | falha R2, R4 |
| MX_b40_E_RN | 0,846 | 0,731 | −0,006 | −0,075 (Z0/Z1) | 0,632 | 0,577 | 0,938 | documentation (−0,067) | falha R2 |

Leitura das colunas:
- Economia é a média, sobre as famílias, de 1 − ΣT(braço)/ΣT(M0) dentro de cada família (analysis_10rob.py:77). Errata de 2026-12-21: a primeira versão deste relatório dizia "razão de somas globais".
- O CVaR10 da perda é a média dos 10 % piores de 1 − q por célula família × z.

**Efeito do ruído (Z − Z0, IC95 por família; `analysis/NOISE_MODEL_10ROB.csv`).**
- Todos os efeitos ficam entre −0,033 e +0,033, e os ICs incluem ou tocam o zero.
- Z3 (outra seed) é ligeiramente negativo em todos os braços, inclusive o M0 (−0,025).

**Pareto e desejabilidade.**
- A enumeração exata dá os 6 braços não dominados.
- Maior desejabilidade: MX_b20_AX_N (0,597), que reprova nos gates.
- ε-restrito por economia entre os aprovados: P11 > P11G.

**Campeão pela regra pré-registrada** (menor CVaR10; empate a 0,01 → maior economia): **P11G**, com 0,854 contra 0,896 do P11. A política está congelada em `analysis/ROBUST_POLICY_10ROB.json`.

## 5. Análise estatística (analise_estatistica)

- Comando: `grupos --dados analysis/STATS_INPUT_Q_10ROB.csv --valor q --grupo arm --bloco family_id`.
- Veredito: **SEM PROBLEMAS DETECTADOS**, 0 ERRO, 0 AVISO, exit 0.
- Friedman com blocos de família: estatística 3,905, p = 0,563, η² = 0,003.
- INFO de multiplicidade: 15 pares. Não foi feito pós-teste par a par: a decisão do passo vem dos gates de não inferioridade R1–R4, com Bonferroni.
- O Friedman é teste de superioridade. A ausência de significância não prova equivalência.
- Relatório: `analise_estatistica/q.md`.

## 6. Revisão adversarial: CONFIRMED_WITH_CAVEAT

Resumo em `ADVERSARIAL_REVIEW_10ROB.md`.

**Pontos MAJOR:**
1. O campeão é decidido por ~2 casos binários de 480. A cauda do CVaR tem n efetivo de ~5 famílias e não tem IC.
2. O P11G é pós-hoc. O dano em git_diff que o motivou não replicou (Δ = 0 no 10ROB).
3. O ruído é benigno: não altera o tipo detectado (0 %) nem o OOD.
4. R1 e R4 discriminam pouco. json_tool (0,47) e logs (0,58) ficam abaixo de 0,65 até no M0.

**Decisão.**
- O estado PASS segue a regra.
- P11 e P11G são reportados como **empatados em qualidade**. Diferem só em 6 casos de git_diff, com saldo 0.
- O P11G é o campeão formal, rotulado "variante pós-hoc exploratória, fallback como garantia de segurança, não como ganho medido".
- O P11 fica como política alternativa declarada no Static, com 0,16 a mais de economia.
- Nenhum critério foi mudado depois dos dados.

## 7. Comparação com passos anteriores (descritiva)

| Passo | P11 Δ vs M0 | P11 economia |
|---|---|---|
| 08B.2 CONF | −0,025 | 0,525 |
| 10ROB DEV (com ruído) | +0,002 | 0,534 |

- Os corpora e as famílias são distintos e não foram concatenados.
- As misturas do 09-MIX, viáveis no DEV do 09-MIX, não passaram a não inferioridade sob o critério mais rígido (α = 0,01) em famílias novas.

## 8. Decisões tomadas sem orientação humana

1. P11 mantido como alternativa declarada (não substitui o campeão formal).
2. Sem pós-teste par a par (a decisão é por gate).

## 9. Pendências e recomendação

**Pendências:**
- ruído que perturbe o roteamento (formato, truncamento, deslocamento de distribuição);
- IC para o CVaR;
- melhorar os arquétipos json_tool e logs.

**Recomendação ao avaliador humano: PASS COM RESSALVAS.** Promoção a produção: NÃO AUTORIZADA.

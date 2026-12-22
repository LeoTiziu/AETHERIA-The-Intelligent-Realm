# Relatório final — Passo 09-MIX (DOE de mistura–processo, exploratório)

- Data (UTC): 2026-12-21.
- Protocolo: `planning/09MIX/docs/PROTOCOL_09MIX.md`, com freeze d8fc3a47…, e a Emenda 1 (`PROTOCOL_09MIX_AMENDMENT_1.md`), registrada às 16:49Z, depois do PILOT e antes do DEV.
- Estado pela regra pré-registrada: **09MIX_COMPLETE_REGION_FOUND**, com a flag `COMPOSITION_MATTERS = TRUE`. A seção 6 traz a leitura científica restritiva.

## 1. Desenho e execução

**Compositor.** `mixture.py` v2.0.0, com três componentes reais:
- A: âncoras estruturais do L1;
- R: relevância, com BM25 mais bônus de identificador;
- N: vizinhança, com D ≤ 20.

Não há redistribuição do orçamento não gasto, e a composição realizada é registrada. A v1.0.0, de 4 componentes, foi descartada offline antes da coleta, porque o componente identificadores fechava cerca de 8 % do orçamento.

**Desenho.** Simplex-centróide aumentado com 10 pontos × β ∈ {0,20; 0,40}, mais M0, M1 e R15B05 (âncora do 08B), num total de 23 braços por caso. Cada caso usa a mesma seed em todos os braços, em ordem aleatória sem família consecutiva.

**Comparação de desenhos (§32, Emenda E1.1).** Na composição nominal, a D-eficiência do desenho adotado é 89 % da do D-ótimo, e o critério I fica 9 % acima do I-ótimo. Na composição realizada média, o I sobe para 0,594 e o G para 1,41.

**Corpus novo.** PILOT com 8 casos e 8 famílias; DEV com 96 casos e 32 famílias, 4 por arquétipo × 3 tamanhos. Não há sobreposição com corpora anteriores (Jaccard máximo 0,11).

| Fase | Chamadas | Tokens | Horas | Gate |
|---|---|---|---|---|
| PILOT | 184 | 476 165 | 0,05 | PASS 11/11 (projeção para o DEV dentro dos tetos) |
| DEV | 2 208 | 6 537 436 | 0,74 | PASS 11/11 |
| **Total** | **2 392** (teto 3 000) | **7 013 601** (teto 20 M) | 0,80 | |

## 2. Resultados por braço (DEV, unidade família, n = 32; LCB95 por bootstrap de famílias)

O M0 tem q = 0,802 (LCB 0,708) e T̄ = 7 969 tokens por chamada.

| Braço | Composição realizada A/R/N | q | Δ vs M0 | LCB Δ | economia | LCB econ. | Triagem A2 |
|---|---|---|---|---|---|---|---|
| MX_b20_AX_N | 0,22/0,13/0,65 | 0,823 | +0,021 | −0,031 | 0,782 | 0,762 | viável |
| MX_b40_E_RN | 0/0,33/0,67 | 0,823 | +0,021 | −0,031 | 0,629 | 0,585 | viável |
| MX_b40_AX_R | 0,33/0,40/0,28 | 0,812 | +0,010 | −0,031 | 0,629 | 0,580 | viável |
| MX_b40_AX_N | 0,26/0,12/0,62 | 0,802 | 0,000 | −0,042 | 0,615 | 0,576 | viável |
| MX_b20_C | 0,40/0,25/0,35 | 0,792 | −0,010 | −0,094 | 0,743 | 0,721 | não |
| R15B05 (âncora 08B) | — | 0,750 | −0,052 | −0,146 | 0,756 | 0,741 | não |
| M1 | — | 0,802 | 0,000 | −0,031 | 0,069 | 0,041 | não |
| MX_b20_V_A (só estrutural) | 1/0/0 | 0,438 | −0,365 | −0,510 | 0,734 | 0,717 | não |
| MX_b20_V_N (só vizinhança) | 0/0/1 | 0,448 | −0,354 | −0,479 | 0,795 | 0,781 | não |

A tabela completa está em `analysis/ARM_SUMMARY_09MIX.csv`.

**Multiplicidade.** O t pareado unilateral de não inferioridade com Holm nos 20 braços **não é significativo** (p ajustado 0,38–0,54 nos quatro braços viáveis). A triagem por LCB não controla a multiplicidade.

## 3. Modelos (A3)

| Modelo | log-loss CV | Brier CV |
|---|---|---|
| LIN (Scheffé) | 0,632 | 0,219 |
| QUAD | 0,625 | 0,215 |
| SC (special cubic) | 0,626 | 0,215 |
| QUAD_NOM | 0,611 | 0,208 |
| ET (com tier e arquétipo) | **0,512** | **0,163** |

- A constante de prevalência dá log-loss de cerca de 0,617, segundo a recomputação da revisão adversarial. **Os modelos de Scheffé não têm habilidade preditiva fora da amostra.**
- O ET vence porque usa tier e arquétipo, e isso não mostra estrutura de mistura.
- Razão de verossimilhança, dentro da amostra e sem agrupamento: LIN contra QUAD p = 4,7·10⁻⁹ (6 gl); QUAD contra SC p = 0,80.
- Para log T, o QUAD (OLS, CV agrupado) tem R² de 0,17 no nível do caso.
- A5 (ótimo de modelo) **não foi calculado**. O modelo escolhido foi o ET, e o script pré-registrado só otimiza os logísticos. Isso é uma limitação declarada.

**Analisador obrigatório (A4)**, sobre as 20 células, com `--uso triagem`:
- O quadrático pré-registrado deu ERRO de posto deficiente, porque z tem só 2 níveis e z² não é estimável. **Correção:** quadrático sem z².
- q: APTO COM RESSALVAS (código 0); R² 0,859, R² ajustado 0,757, **R² de predição 0,619**; avisos de VIF, ausência de réplicas e um resíduo alto.
- log T: APTO COM RESSALVAS (código 0); R² 0,983, R² de predição 0,928.

## 4. Pareto (Emenda E1.3)

- Em 2 objetivos (q, T): MX_b20_V_N e MX_b20_AX_N.
- Em 4 objetivos: além desses, MX_b40_AX_R, MX_b40_E_RN, MX_b40_E_AR e M0.

O Pareto é descritivo. O DP entre famílias é redundante com q, e o "pior arquétipo" tem 12 casos.

## 5. Heterogeneidade

- **git_diff:** as misturas com R e N mantêm q = 0,83, igual ao M0. A âncora R15B05 cai para 0,58, o que é coerente com o dano do 08B.2 (E2).
- **json_tool e logs:** q de cerca de 0,42 no M0, com efeito piso, e nenhum candidato mostra vantagem.
- **Demais arquétipos:** q de 0,83 a 1,00 no M0, com efeito teto.

## 6. Leitura científica (após a revisão adversarial, CONFIRMED_WITH_CAVEAT)

1. **Há uma região viável na triagem, mas não há superioridade.**
   - O melhor braço tem 5 ganhos e 3 perdas de casos contra o M0.
   - Sob o nulo, o máximo de Δ entre os 20 braços chega a 0,175 no percentil 95.
   - No split-half por família, o braço escolhido rende −0,011 na outra metade.
   - Os braços viáveis são **candidatos**, a validar em famílias novas no 10-ROBUST.
2. **"Vizinhança dominante" é uma leitura errada.**
   - Quando R = 0, o compositor exclui as sementes de relevância da vizinhança. Por isso V_N e E_AN falham, e isso é efeito do código.
   - O padrão real é uma **sinergia R×N**: poucas linhas relevantes mais a janela de contexto ao redor delas. O coeficiente RN no QUAD é positivo e grande.
3. **`COMPOSITION_MATTERS = TRUE` pela regra pré-registrada, mas a evidência é fraca.**
   - A flag vem só da razão de verossimilhança, que é feita dentro da amostra e ignora o agrupamento (os 96 casos se repetem em 20 braços). O protocolo chamava essa razão de "descritiva" e mesmo assim a usou na regra.
   - O critério por CV é falso.
   - O teste mede curvatura, isto é, interação entre componentes, e não "composição contra tamanho".
4. **A composição realizada é endógena.** O fechamento depende do caso e do arquétipo (0,55–0,93). Só a composição nominal sustenta uma leitura causal.
5. **A economia de 63–78 % é relativa ao M0** (cerca de 8 k tokens de contexto completo, sintético). Em git_diff, a mistura R×N evita o dano da âncora 08B, mas isso é uma observação com 12 casos.

## 7. Decisão e encaminhamento

- **09-MIX → 10-ROBUST.** A máquina de estados segue, porque não houve erro de integridade.
- **Desafiantes** exploratórios para validar em famílias novas, sob ruído:
  - **MX_b20_AX_N:** alta economia.
  - **MX_b40_E_RN:** alta qualidade, testa a sinergia R×N em β 0,40.
  - Descartados: MX_b40_AX_R, quase igual ao E_RN, e MX_b40_AX_N, dominado.
- **Nenhuma política promovida.**

## 8. Errata e desvios

- **D1:** a escolha do desenho foi feita pelo nome antes da comparação do §32. A comparação a posteriori mostrou perda pequena (Emenda E1.1).
- **D2:** os fatores de processo do protocolo mestre foram mapeados assim: r → β; b absorvido em R e N; k não usado (Emenda E1.2).
- **D3:** no A4, z² foi removido por ser inestimável. A mudança constava só no relatório do analisador e fica registrada aqui.
- **D4:** o A5 não foi calculado porque o modelo escolhido foi o ET.
- **D5:** o E1.1 avaliou o G na composição nominal (0,93). Na realizada, que é a que entra no modelo, o G é 1,41.
- **D6:** o t sobre deltas por família, com 25 de 32 iguais a zero, é pouco adequado. Um teste exato (sinal ou permutação) fica recomendado para o 10-ROBUST.

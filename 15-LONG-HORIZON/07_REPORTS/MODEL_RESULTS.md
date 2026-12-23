# Modelos: RSM (SIMULATED), ExtraTrees e baselines (REAL_EXECUTION), Adaptive (shadow)

## 1. RSM simulada para o orçamento do Static
- **Status:** SIMULATED. A resposta de qualidade é o oráculo `evidence_available` (a evidência está no prompt), não o acerto do LLM. Os tokens são contagens lógicas exatas. As sessões vêm do pool PILOT. O script e os dados estão em `03_LONG_CONTEXT_OPTIMIZER/`.
- **Desenho:** face-centrado 3 fatores (X1 hot 4.000–12.000, X2 recuperação 0–3.000, X3 warm 0–1.500), 15 pontos × 3 blocos de 8 sessões, 45 corridas no total. CCD clássico, D-ótimo e I-ótimo não foram usados: a simulação é barata e a região não tem restrição que os justifique.

Resultado do analisador obrigatório (`analise_estatistica.py`, `--uso otimizacao`):

| Resposta | Veredito | R² de predição (LOO) | Falta de ajuste | Código de saída |
|---|---|---:|---|---:|
| tokens por chamada (quadrático) | APTO COM RESSALVAS (1 aviso: resíduo 2,67) | 0,998 | F(5,30) = 1,26; p = 0,308 | 0 |
| tokens por chamada, com 3 pontos externos de confirmação | APTO COM RESSALVAS; externos dentro do PI95 | — | — | 0 |
| disponibilidade (quadrático) | **INAPTO**: ERRO FALTA_AJUSTE, F(5,30) = 27,82, p < 0,001; avisos: heterocedasticidade, Box–Cox λ = 2 | 0,919 | ERRO | 1 |
| logit(disponibilidade) (quadrático) | **INAPTO**: ERRO FALTA_AJUSTE, F(5,30) = 3,41, p = 0,015 | 0,914 (reduzido 0,922) | ERRO | 1 |

- **Justificativa registrada** (`justificar`, anexada aos dois JSON): a falta de ajuste vem do **platô** de X3. Com 750 ou 1.500 tokens de warm a resposta é idêntica, porque os resumos de todos os arquivos já cabem em 750, e um quadrático não representa esse platô. O erro puro é mínimo, o que torna o teste muito sensível.
- **Desvio da regra pré-registrada:** o ponto do Static **não** saiu do modelo de disponibilidade. Foi escolhido empiricamente entre os pontos ensaiados (disponibilidade observada ≥ 0,95 com menor custo): **hot 4.000, recuperação 1.500, warm 750** (ponto CCFm00). O modelo de tokens só confirma o custo.
- **Confirmação** com 3 blocos novos (sessões não usadas no ajuste): disponibilidade 0,973; 0,973; 0,965 (critério ≥ 0,95 cumprido), com ≈ 4,9k tokens por chamada. Na mesma rodada: A_WINDOW 0,44–0,48 com ≈ 5,1k; A_FULL 1,0 de evidência *enviada* com ≈ 20k (a simulação não modela o truncamento do runtime).
- O ponto ótimo está na **fronteira inferior** de X1 (hot = 4.000), ou seja, há risco de que um HOT ainda menor seja mais eficiente. Na exploração de misturas, o ponto (0, ½, ½) teve disponibilidade 0,965 com 1,7k tokens. Ele fica fora da região pré-registrada e não foi adotado (`MIXTURE_DOE_SPEC.md`).

## 2. Benchmark preditivo de falha por chamada (exploratório; não alimenta o Static)
- Alvo: falha = 1 − acerto. Features: só as observáveis em tempo de execução, sem gabarito e sem `evidence_available`.
- Validação: GroupKFold(5) por sessão, PILOT + DEV, 13 sessões.
- Detalhe do PILOT: o `context_churn` dessas linhas foi deslocado uma posição (D-LH1).

| Conjunto | n | Dummy | Logística | RandomForest | **ExtraTrees** | HistGB |
|---|---:|---:|---:|---:|---:|---:|
| todos os braços (AUC) | 1.151 | 0,500 | 0,733 | 0,748 | **0,766** | 0,747 |
| só B_STATIC (AUC) | 384 | 0,500 | 0,704 | 0,690 | **0,709** | 0,692 |

- Analisador (`grupos`, bloco = fold): sem ERRO nem AVISO. Friedman p = 0,009 (todos os braços) e p = 0,031 (B_STATIC). A significância vem do Dummy: com 5 folds, o Wilcoxon pareado não consegue separar ExtraTrees de logística, RF ou HGB (p mínimo possível de 0,0625).
- Importância por permutação (ExtraTrees, todos os braços): o sinal está no **braço** (A_WINDOW 0,077) e no **tipo de pergunta** (FACT 0,030). As features de estado da sessão ficam em ≈ 0.
- **Conclusão:** ExtraTrees é numericamente o melhor, mas sem margem demonstrável sobre a logística. O estado da sessão, como foi medido aqui, quase não prevê a falha.

## 3. Adaptive (shadow)
- ShadowPolicy: ExtraTrees(300, leaf = 5) treinado com 96 estados do PILOT, que pontua P(falha | estado) e registraria QUALITY se P > 0,5. **Nunca aplicado.**
- No DEV: `would_mode = quality` em 0 de 288 chamadas; **AUC 0,466** contra a falha real, ou seja, sem sinal.
- Promotion gate: não há desafiante com desempenho medido (o shadow não altera prompts, então não existe contrafactual). Decisão: **NÃO PROMOVIDO / INSUFFICIENT_DATA**. Para avaliar, seria preciso rodar o modo escolhido pelo desafiante como braço próprio, em sessões novas.

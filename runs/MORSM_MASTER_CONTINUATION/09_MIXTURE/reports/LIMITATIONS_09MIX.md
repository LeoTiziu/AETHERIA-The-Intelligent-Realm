# Limitações — 09-MIX

1. **Escopo e desenho**
   - Exploratório (DEV) com 32 famílias e 1 réplica por caso.
   - Corpus sintético, um único LLM (qwen2.5-coder:7b) e um único prompt (D1).
2. **Inferência**
   - Há 20 braços de mistura. A triagem por LCB não controla a multiplicidade, e com Holm nada é significativo.
   - A composição realizada é endógena ao caso, porque o fechamento depende da disponibilidade de linhas relevantes.
   - Efeitos de teto e de piso: q do M0 entre 0,83 e 1,00 em 6 arquétipos e cerca de 0,42 em json_tool e logs.
3. **Modelagem**
   - Os modelos de Scheffé ficam abaixo da constante de prevalência em log-loss de CV.
   - O ótimo de modelo (A5) não foi calculado.
   - O β tem só 2 níveis, então não há curvatura no processo.
4. **Construção do compositor**
   - A vizinhança sem R exclui as sementes, o que é um artefato.
   - Não há redistribuição do orçamento não gasto.
5. **Protocolo**
   - O mapeamento r/b/k diverge do protocolo mestre (declarado na Emenda E1.2).
   - O arquivo `decisions/MORSM_MASTER_CONTINUATION.md` recebeu registros depois do freeze do 08B.2. Hoje o SHA dele não confere com o manifesto do 08B.2 (o SHA da época era 663f7dea…). O bloco literal não mudou.

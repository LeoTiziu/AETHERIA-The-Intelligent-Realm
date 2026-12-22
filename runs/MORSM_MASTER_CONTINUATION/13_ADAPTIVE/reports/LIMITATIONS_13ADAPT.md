# 13-ADAPTIVE — Limitações
1. A "produção" é simulada com os logs do 10-ROBUST, e não com tráfego real. Os rótulos vêm dos gabaritos ocultos, o que não existe em produção.
2. O replay só avalia ações observadas no log (cobertura de 0,951). Ações novas do challenger não são avaliáveis sem coleta nova. Por isso o replay é conservador e pouco sensível: Friedman p = 1.
3. O challenger usa o mesmo estimador e os mesmos hiperparâmetros. Não houve busca de modelo, de propósito, para evitar seleção por oráculo.
4. O gate de calibração (≤ 0,05) é uma escolha de projeto do §67. Com 24 famílias, o erro de calibração tem incerteza que não foi estimada.
5. Lote B com 24 famílias e LCB por bootstrap de famílias: baixa potência para diferenças pequenas.
6. Um único ciclo. Não há avaliação prequencial em fluxo contínuo.

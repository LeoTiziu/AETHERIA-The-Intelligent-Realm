# Resumo executivo do 08B.1-S
Especialistas por arquétipo e Mixture-of-Experts (hard e soft, com e sem guarda OOD) não superam o Extra Trees global com guarda Mahalanobis (P11):
- dentro do domínio, pioram levemente a predição e a economia;
- fora do domínio, os especialistas sem guarda colapsam (−7 a −8 p.p.).

Com 7 famílias por especialista, a promoção de especialistas puros fica vetada. O P11 é mantido e congelado para o 08B.2. 0 chamadas ao LLM.

Achado lateral: o modelo global sem variáveis de tipo generaliza melhor a arquétipos novos (log-loss LOAO 0,505 contra 0,545).

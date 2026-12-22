# 13-ADAPTIVE — Resumo executivo
- O ciclo adaptativo completo rodou offline, com 0 chamadas ao LLM.
- Drift detectado nas condições com ruído (features e calibração). Sem drift no limpo.
- O challenger_v2 foi reajustado com 16 famílias novas. Passou em qualidade, não inferioridade, economia, OOD, pior domínio e robustez. **Falhou na calibração** (0,064 > 0,05) e foi **REJEITADO**.
- O champion_v1 (P11 congelada) segue CHAMPION.
- Rollback testado com sucesso em registro separado. Nenhum evento foi apagado.
- Domínio OOD novo: suporte insuficiente (10 de 50).

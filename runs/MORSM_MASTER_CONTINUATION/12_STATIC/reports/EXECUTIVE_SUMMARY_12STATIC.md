# 12-STATIC — Resumo executivo
- O MORSM-AI-Static-1.0.0 está congelado (config SHA c16519e7…). Política padrão P11G, P11 como alternativa, sem reajuste.
- Ele **reproduz exatamente** as decisões e os prompts do 10-ROBUST: 480/480 casos em ação, OOD, fallback, SHA do prompt e T_in.
- 5/5 testes; verificação de integridade ok.
- Interfaces: CLI, JSON, HTTP local (127.0.0.1) e painel. Nenhuma chamada a LLM nem rede externa.

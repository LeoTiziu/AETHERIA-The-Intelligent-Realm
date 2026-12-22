# MORSM-AI 13-ADAPTIVE — relato para revisor externo
Ciclo adaptativo offline em logs simulados (10-ROBUST): drift detectado sob ruído. O challenger (mesmo estimador, mais 534 linhas novas de 16 famílias) foi validado por replay em 24 famílias disjuntas. Passou em qualidade, não inferioridade e economia (LCB 0,420). Falhou na calibração (0,064 > 0,05) e foi rejeitado. O champion foi mantido e o rollback testado.

Perguntas:
1. O replay limitado a ações observadas é aceitável como validação offline, ou é preciso coleta nova das ações inéditas?
2. O limiar de calibração de 0,05 é adequado para 24 famílias?

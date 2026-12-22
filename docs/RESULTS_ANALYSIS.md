# Análise dos resultados finais e decisão de produtização (2026-12-22)

## 1. O que se esperava

Critérios fixados antes dos dados, nos protocolos do mestre e do upgrade:

| Critério | Valor |
|---|---|
| Qualidade | Q_min ≥ 0,65 |
| Não inferioridade frente ao prompt sem compressão (M0) | δ = 0,05 |
| Economia | ≥ 0,20 |
| Pior arquétipo | Δ > −0,10 |

Também se esperava um Adaptive que nunca promovesse sem passar nos gates e um Static exatamente reproduzível.

## 2. O que se obteve

| Evidência | Tipo | P11 (champion) | P11G (fallback em git_diff/mixed) |
|---|---|---|---|
| 08B.2-CONF, 256 famílias | **confirmatório** | p̄ 0,792; Δ −0,025; economia 0,528 → PASS | não testada |
| 10-ROBUST, 40 famílias, 4 ruídos | DEV | PASS R1–R4; economia 0,534 | PASS R1–R4; economia 0,375 |
| 11-CROSS, llama3.1:8b | DEV | UNIVERSAL | UNIVERSAL |
| 14-CONF, 128 famílias novas | **confirmatório** | q 0,802; Δ −0,013 (LCB −0,026); economia 0,521 (LCB 0,477); pior −0,062 → passa C1–C4 | q 0,816; Δ +0,001 (LCB −0,008); economia 0,373 (LCB 0,320); pior −0,052 → `14CONF_P11G_CONFIRMED` |
| 12-STATIC e upgrade | engenharia | equivalência 480/480 (10-ROB) e 768/768 × 3 políticas (14-CONF) | idem |
| 13-ADAPTIVE e upgrade | engenharia | challengers v2 e v3 rejeitados no gate de calibração (G7); nenhuma promoção | — |

## 3. Veredito: **dentro do esperado, com ressalvas**

**Confirmado:**
- **P11:** não inferior ao M0, com cerca de 52 % menos tokens de entrada, em dois experimentos confirmatórios independentes. Isso supera com folga a meta de 20 %.
- **P11G:** não inferior e mais segura em git_diff e mixed, com cerca de 37 % de economia, num confirmatório.
- **Static:** determinístico e auditável.
- **Adaptive:** seguro, como desenhado (rejeita em vez de promover).

**Ressalvas que limitam o produto:**
1. O corpus é sintético e há um modelo principal (qwen2.5-coder:7b Q4_K_M) com o prompt D1. Não há validação em tráfego real.
2. A economia reportada é contrafactual (M0 renderizado, sem segunda chamada). Em produção ela precisa ser medida.
3. json_tool e logs ficam abaixo de 0,65 de acerto até no M0. O limite está no modelo, não na compressão.
4. O gate de calibração do Adaptive reprova até o próprio champion em famílias novas.
5. A P11G troca 14,8 pp de economia por +1,4 pp de qualidade. A escolha é de risco × custo e fica com o usuário.

**Decisão:** como os critérios pré-registrados foram atendidos, o motor foi empacotado como produto local, o AETHERIA. Os limites viraram regras do produto:
- a economia é sempre rotulada como contrafactual;
- os modelos expõem seus números confirmados e o escopo;
- o modo SHADOW é o padrão;
- não há promoção automática.

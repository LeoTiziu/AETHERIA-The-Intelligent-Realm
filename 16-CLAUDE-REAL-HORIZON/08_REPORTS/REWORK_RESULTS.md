# Retrabalho (REAL_EXECUTION_CLAUDE; classificação automática)

Eventos detectados nos transcripts (tokens ESTIMADOS por caracteres ÷ 4): releitura de arquivo sem mudança, releitura depois da troca de sessão, comando repetido com a mesma saída sem edição no intervalo, repetição de uma ferramenta que já havia falhado.

| Estrato | A: eventos (tokens est.) | B: eventos (tokens est.) |
|---|---:|---:|
| Curtos (8 pares) | 1 (28) | 2 (59) |
| Longos (4 pares) | 0 (0) | 0 (0) |

- **Sem sinal:** 1 contra 2 eventos, em dezenas de milhares de tokens, não sustenta nem refuta H6 (o B reduz retrabalho).
- **Custo da troca de sessão:** nenhuma releitura depois das 3 trocas (`reread_after_rollover` = 0). O handoff trouxe o necessário (arquivos modificados, estado do git, testes), e o Claude não precisou reabrir o que já tinha lido, ou o reabriu com conteúdo diferente.
- **Limitação:** a detecção é por hash do resultado e exige conteúdo idêntico; a amostra manual prevista no §25 (validar a classificação) **não foi feita**. H6 fica NÃO TESTADA.

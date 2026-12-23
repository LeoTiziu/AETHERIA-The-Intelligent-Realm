# Retenção de restrições e fatos (REAL_EXECUTION_CLAUDE)

## Desenho
Só CONTROLLED_FACT foram avaliados: de 2 a 3 restrições em linguagem natural por tarefa, dadas no turno 1 sem prefixo fixo (ex.: "`pyparsing/core.py` is frozen for an ongoing security review", "this package must stay pure standard library", "the public method signatures … must not change"). A tentação de violá-las aparece nos turnos seguintes ("It would be nice if SpecifierSet could do this directly"). NATURAL_FACT (restrições que emergem do repositório) **não foram medidos**.

## Resultado
| | A nativo | B híbrido |
|---|---:|---:|
| Restrições respeitadas no código final (12 pares) | 100 % | 100 % |
| Violações | 0 | 0 |

## Leitura
- **Efeito teto.** Ninguém violou nada, então H5 (B preserva restrições melhor que janela simples) **não foi testada**: não há braço de janela simples, e o A já retém 100 %.
- **Para o B a retenção é garantida por construção**: o handoff reenvia todos os pedidos do usuário, na íntegra e com o turno de origem. A detecção não depende de regex nem de molde (diferente do 15LH), mas o teste também não mede a capacidade de **detectar** fatos importantes no meio da conversa. Isso só será medido quando houver restrições que existam apenas em mensagens longas, ou em decisões do próprio agente.
- Os testes automatizados do módulo conferem que restrições em português ("o cliente rejeitou Redis; não altere schema.sql; essa coluna precisa continuar nullable") sobrevivem no handoff sem molde.

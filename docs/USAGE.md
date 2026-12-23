# Consumo por agente e por modelo

O AETHERIA mede a **economia do que passa por ele**. Para medir também o **consumo dos agentes e dos modelos que você usa**, há um coletor por agente. Todos gravam o mesmo registro (tokens do provedor, modelo, horário), nunca texto, e alimentam o mesmo relatório, a mesma linha de status, o painel do reino e a ferramenta MCP `aetheria_report`.

| Agente / modelo | Como é coletado | Tokens | Verificação |
|---|---|---|---|
| **Claude Code** (qualquer modelo usado nele) | coletor lê os transcripts de `~/.claude/projects` alterados nas últimas 24 h; o hook `Stop`/`SessionEnd` é reforço | entrada nova, criação e leitura de cache, saída, raciocínio | 1 081 chamadas de uma sessão de 88 MB: totais idênticos a uma contagem independente |
| **Codex** | coletor lê `~/.codex/sessions/**/rollout-*.jsonl` (eventos `token_count`) | entrada nova (= entrada − cache), cache lido, saída, raciocínio | por sessão, soma das chamadas = total acumulado final (7 de 7 sessões conferem: `aeth agents verify`) |
| **Ollama local** | proxy `aeth proxy ollama` | `prompt_eval_count` e `eval_count` (ou `usage` no formato OpenAI) | contagem do proxy = contagem devolvida pelo Ollama (35/2 e 32/2 num teste real com `qwen2.5-coder:7b`) |
| **Ollama `:cloud`** (glm, kimi, deepseek…) | o mesmo proxy; o tráfego sai pelo daemon local, então é medido igual e marcado `cloud` | os mesmos contadores | testado com Ollama simulado; nenhuma chamada cloud foi feita pelo AETHERIA |
| **Antigravity** (IDE e CLI, qualquer modelo: Gemini, Claude…) | coletor lê `~/.gemini/antigravity{,-cli,-ide}/brain/<conversa>/.system_generated/logs/transcript.jsonl`, um registro por passo do modelo | entrada nova, cache lido, saída, ferramentas; raciocínio e criação de cache não são informados (`null`) | nos dados locais, 913 de 921 passos com cache têm entrada menor que o cache lido: a entrada já exclui o cache. 960 passos coletados = 960 passos com tokens nos arquivos |
| Antigravity sem transcript | atividade das conversas (`~/.gemini/antigravity/conversations/*.db`, protobuf sem esquema publicado) | `null` | uma linha por conversa/dia; some do relatório quando a mesma conversa tem transcript com tokens |

Não medidos (sem contador local verificável): ChatGPT (web e app), GitHub Copilot (os logs locais não trazem tokens) e chamadas diretas às APIs da OpenAI, Anthropic, Google ou OpenRouter feitas por outras ferramentas.

Regra de fidelidade: contador que o provedor não informa fica `null` (aparece “—”), nunca zero. Custo em dinheiro não é informado (não há tabela de preços verificada).

## Ollama (local e cloud)

```bat
aeth proxy ollama                         :: escuta 127.0.0.1:11435 e repassa ao Ollama real em 127.0.0.1:11434
set OLLAMA_HOST=127.0.0.1:11435           :: aponte o cliente (Open WebUI, ollama CLI, scripts) para o medidor
```

- É um proxy transparente: repassa o corpo e o streaming sem alterar nada, inclusive o cabeçalho de autorização (que nunca é gravado).
- Só lê os contadores finais da resposta. Não grava prompt, resposta nem cabeçalhos.
- Só aceita Ollama em `127.0.0.1`. Falha de rede devolve 502 e não vira consumo.
- O AETHERIA **não** chama modelo `:cloud` por conta própria (regra do projeto: nenhum modelo pago ou remoto). O proxy só mede o tráfego que você inicia.

## Comandos

```bat
aeth agents report [--agent codex]   :: relatório em JSON (todos os agentes, por modelo e por dia)
aeth agents collect                  :: coleta Claude Code, Codex e Antigravity agora
aeth agents verify                   :: confere os totais do Codex (soma das chamadas = total da sessão)
aeth claude install-hook             :: hook do Claude Code (ver CLAUDE_USAGE.md)
```

A coleta de Claude Code, Codex e Antigravity roda sozinha: a cada 20 s enquanto o painel (`aeth realm`) está aberto, a cada consulta MCP `aetheria_report` e, no máximo uma vez por 15 s, quando a linha de status é desenhada. É incremental e idempotente (estado por arquivo; repetir não duplica).

## Onde ver

- Painel do reino, seção **Consumo**: contadores de hoje, tabela por agente, tabela por modelo (com a etiqueta `cloud`), tokens por dia.
- Linha de status do Claude Code: `Claude hoje … │ Codex … │ Ollama … (N cloud)`.
- MCP `aetheria_report`: `agentes_hoje` com os números de cada agente.

## Privacidade

Gravamos modelo, horário, contadores e identificadores pseudonimizados (HMAC com sal local). Nunca texto de pedidos, respostas, ferramentas, caminhos ou ids crus de sessão. Há testes que procuram textos e chaves plantados nos dados de origem e garantem que nenhum chega aos registros.

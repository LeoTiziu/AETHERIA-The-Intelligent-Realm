# Adaptadores do MORSM-AI Static (§56)

O núcleo não depende de fornecedor. Todo adaptador fala o **contrato JSON** abaixo, pela CLI (`python -m morsm_ai.static json`), pela API REST local (`POST http://127.0.0.1:8765/decide`) ou pela API Python (`MorsmStatic().decide(...)`).

## Contrato

A requisição traz o contexto, a pergunta e, opcionalmente, a política:

```json
{"context": "<texto longo: logs, código, diff, JSON, documentação, conversa>",
 "question": "<pergunta>",
 "policy": "opcional: P11 | P11G | M0 | M1 | MX_b20_AX_N | MX_b40_E_RN"}
```

A resposta devolve a decisão e o prompt pronto para o LLM:

```json
{"version": "...", "policy": "...", "action": "P01|...|M0|M1|MX_...", "kind": "log|...",
 "ood_score": 1.23, "ood": false, "fallback": null, "p_pred": 0.93,
 "T_in_baseline": 8123, "T_in": 1890, "saving_pct": 76.7,
 "system": "<prompt de sistema>", "user": "<mensagem do usuário com o contexto comprimido>",
 "prompt_sha256": "...", "tokenizer": "Qwen/Qwen2.5-Coder-1.5B-Instruct@2e1fd397ee46", "latency_s": 0.8}
```

- O cliente envia `system` e `user` ao LLM de sua escolha. O Static **não chama** nenhum LLM nem a rede.
- Tokens são contados no tokenizador declarado. Em outro modelo, a economia real deve ser medida com o tokenizador desse modelo (11-CROSS-LLM).

## Adaptadores

| Cliente | Como usar |
|---|---|
| **Skill / Claude Code** | Um passo de pré-processamento chama `python -m morsm_ai.static json` com o contexto e usa `system` e `user` da resposta. É possível um hook de ferramenta, sem amarrar o núcleo. |
| **Codex** | O mesmo comando, num script de pré-prompt do agente. |
| **Genérico** | Qualquer cliente HTTP local em `POST /decide`. A saúde responde em `GET /health`. |

## Garantias do modo Static (§57)

- `NO_AUTOMATIC_RETRAINING`
- `NO_POLICY_MUTATION`
- `NO_THRESHOLD_MUTATION`
- `verify` confere o SHA-256 de cada arquivo do núcleo contra o `STATIC_CONFIG.json` congelado.
- Qualquer alteração impede a inicialização: o `verify` é obrigatório no construtor.

## Limites de escopo

O Static foi validado em contextos sintéticos de 8 arquétipos, com qwen2.5-coder:7b e llama3.1:8b locais. Em produção real, use o modo **shadow**: registre as decisões e a qualidade observada com `observe` antes de confiar na economia.

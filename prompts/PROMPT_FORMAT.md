# Formato do prompt (congelado, idêntico ao validado)

O AETHERIA devolve sempre duas mensagens. Elas vêm do motor congelado (`morsm_ai/context/policy.py` e `policy2.py`).

**system**

```
You are a helpful assistant.
```

**user**

```
Context:
<<<
{contexto entregue: completo (M0), sem perdas (M1) ou comprimido estruturalmente (trim)}
>>>

Recovered excerpts from the original context (verbatim; L = line numbers of the original):
<<<
{trechos recuperados por relevância à pergunta — só quando a ação comprime}
>>>

Question: {pergunta}
Answer with exactly one line in the form: ANSWER: <value>
```

## Observações

- O bloco "Recovered excerpts" é o recovery (BM25 sobre a pergunta mais bônus de identificador). Os tokens dele já entram em `usage.input_tokens_logical`.
- `context_view` traz o contexto entregue sem o envelope, para integrações. Usá-lo com outro formato de prompt **não foi validado**.
- Os tokens são contados pelo template de chat do tokenizador Qwen2.5-Coder (revisão 2e1fd397). Essa é uma contagem lógica, exata para o qwen. Para outros modelos, use `usage.provider_*` do `/v1/chat`.

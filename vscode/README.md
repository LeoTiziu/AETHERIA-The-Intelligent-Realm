# AETHERIA · guardiões (VS Code e Antigravity IDE)

Barra lateral com MERLYN, FORGE e AELYN em pixel art (os mesmos sprites do painel do reino), animados ao vivo:

- **MERLYN** conjura quando o AETHERIA decide um pedido novo;
- **FORGE** martela quando a economia de tokens cresce (e avisa "FORGE forjou -X tokens");
- **AELYN** dispara uma flecha quando o consumo dos agentes muda;
- passar o mouse ou clicar num guardião também faz a ação; de tempos em tempos um deles age sozinho.

Abaixo: a economia de hoje (contrafactual: contexto completo × enviado), com barra e detalhe por origem, e o consumo de hoje por agente (Claude Code, Codex, Antigravity) com tokens informados pelo provedor. A barra de status mostra o resumo e abre a barra lateral.

## Dados e privacidade

Lê só a API local do painel do reino (`aeth realm`, padrão `http://127.0.0.1:8520`); qualquer endereço que não seja de loopback é ignorado. Não grava nada, não envia nada a outro servidor. Respeita `prefers-reduced-motion`.

## Instalar

```bat
python scripts\build_vsix.py
code --install-extension dist\aetheria-guardioes-0.1.0.vsix
"%LOCALAPPDATA%\Programs\Antigravity IDE\bin\antigravity-ide.cmd" --install-extension dist\aetheria-guardioes-0.1.0.vsix
```

Configurações: `aetheria.apiUrl` (loopback) e `aetheria.intervaloSegundos` (padrão 5).

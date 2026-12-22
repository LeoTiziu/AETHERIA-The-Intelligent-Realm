# Aetheria Realm — o painel interativo

```bat
cd MORSM_AI_LOCAL\AETHERIA
aeth.cmd realm          :: http://127.0.0.1:8520   (Ctrl+C para sair)
```

O painel é um mundo mágico interativo, todo local:
- HTML, CSS e JavaScript próprios, sem bibliotecas, fontes ou serviços externos;
- só leitura e só 127.0.0.1;
- os dados vêm da API do próprio servidor: telemetria ao vivo, warehouse de resultados e catálogo de modelos.

## O que tem

| Seção | O que faz |
|---|---|
| Herói | cena em **pixel art** desenhada em canvas de 320 px de largura e escalada sem suavização: céu em faixas com tramado, estrelas que cintilam, lua, nuvens, três cordilheiras em parallax, castelo com janelas acesas, pinheiros, flores e vaga-lumes. Título em fonte bitmap 5×7 própria e contadores com contagem progressiva |
| Palco | os três guardiões como sprites animados pixel a pixel: parados (respiração e piscada) e com uma **ação própria** ao passar o mouse, e também de tempos em tempos: MERLYN conjura faíscas com o cajado, FORGE martela e solta fagulhas, AELYN dispara uma flecha |
| Guardiões | cartões com o sprite de cada um sobre um pedestal; ao passar o mouse o guardião faz a sua ação, e o clique abre o grimório |
| Grimórios | janela com bordas chanfradas e a fala do personagem digitada. **Dá para trocar de guardião sem fechar**: botões com os três sprites no topo, setas ◀ ▶ e teclas ← →. Abas com gráficos SVG e dicas ao passar o mouse; a aba aberta se atualiza sozinha |
| Mapa do reino | seis regiões clicáveis ligadas por fluxos de Aether animados; cada região mostra uma métrica real e abre o guardião correspondente |
| Ao vivo | terminal com o feed de cada uso real (agente, modelo, ação, tokens antes → depois, economia) e um placar por agente; atualiza a cada 5 s |
| Modelos | cartões de merlyn-1, aelyn-1, forge-1 e passthrough com troca de estudo (14-CONF, 08B.2, 10-ROBUST, 11-CROSS) |
| Labs | linha do tempo dos estudos, com os confirmatórios destacados |

**Abas de cada grimório:**

| Guardião | Abas |
|---|---|
| MERLYN | decisões (distribuição das 11 ações), qualidade × economia (dispersão por estudo), Adaptive (estado, ciclos e gates) |
| FORGE | economia (contexto completo × enviado por origem e modelo), por agente (ao vivo), a forja (mecanismos e velocidade) |
| AELYN | fronteiras (taxa fora do domínio e fallbacks), arquétipos (mapa de calor de Δ por estudo), gates G1–G12, segurança (auditoria e garantias) |

Links diretos: `#grimorio-merlyn`, `#grimorio-forge-0`, `#grimorio-aelyn-3`.

## Referências de design

- O estudo do HTML e do CSS do caveman.so mostrou o que adaptar:
  - herói com personagens animados (sprites) e chão em parallax;
  - janelas "kit" com barra de título, abas, pílulas e terminais;
  - animações em cascata com atraso (rise, pop com curva de mola `cubic-bezier(.3,1.5,.5,1)`, slam, fade, flyTo);
  - barras que se enchem.
- Tudo foi reinterpretado com a paleta e as personagens de Aetheria. Nenhum código ou arte do caveman foi copiado.

## Acessibilidade

- Respeita `prefers-reduced-motion`: as animações são desligadas e o conteúdo aparece direto.
- Os cartões dos guardiões abrem pelo teclado (Enter ou Espaço) e o grimório fecha com Esc.

## Sprites

Os sprites são gerados por `scripts/build_sprites.py` (32×40 px por quadro; 4 quadros parados e 6 de ação por personagem, desenhados em código) e ficam em `realm/img/sprites/`. `preview_x6.png` mostra todos os quadros.

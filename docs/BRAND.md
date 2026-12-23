# AETHERIA · identidade visual

> **AETHERIA — The Intelligent Realm.** *Where every token has a purpose.*
> Um produto tecnológico premium dentro de um universo fantástico: **Intelligence + Efficiency + Trust**.

## 1. Arquétipo

| Pilar | Personagem | Arquétipo | Função | Símbolo | Cores |
|---|---|---|---|---|---|
| Inteligência | **MERLYN** | Mago · Sábio · Estrategista | estratégia, decisão, aprendizado, Adaptive | estrela / cristal arcano | Arcane Purple + Magic Gold |
| Eficiência | **FORGE** | Engenheiro · Artesão · Inventor | construção, medição, otimização | engrenagem | Forge Bronze + Magic Gold + Crystal Cyan |
| Confiança | **AELYN** | Guardião · Sentinela · Protetor | segurança, validação, robustez, OOD | escudo + runa | Deep Green + Emerald Light + prata |

Arquétipo global: **o Reino Inteligente**, onde MERLYN decide, FORGE otimiza e AELYN protege. O tom é premium, mágico, tecnológico, elegante e confiável. Evite aparência infantil, fantasia genérica, cyberpunk excessivo, medieval sombrio e UI de videogame em excesso. Não use personagens, brasões nem símbolos de franquias existentes.

## 2. Logo

| Peça | Arquivo (`realm/brand/`) | Uso |
|---|---|---|
| Símbolo (cristal de quatro pontas, oito facetas) | `aetheria-symbol.svg` | marca mínima, menu, avatar pequeno |
| Emblema (cristal e órbita arcana) | `aetheria-emblem.svg` | de 64 px para cima |
| Wordmark | `aetheria-wordmark-{dark,light,mono-white,mono-dark}.svg` | títulos, cabeçalhos |
| Horizontal | `aetheria-horizontal-{dark,light,mono-white,mono-dark}.svg` | README, cabeçalhos largos |
| Vertical (com tagline) | `aetheria-vertical-{dark,light,mono-white,mono-dark}.svg` | capas, telas de abertura |
| Favicon | `favicon.svg`, `favicon-16.png` (pixel), `favicon-32.png`, `favicon-64.png` | navegador; `realm/favicon.svg` no painel |
| App icon | `app-icon.svg`, `app-icon-512.png`, `app-icon-180.png` | ícone de aplicativo, apple-touch-icon |
| Avatar social | `social-avatar.svg`, `social-avatar.png` (400 px) | perfis (recorte circular seguro) |
| Banner | `banner.svg`, `banner.png` (1280×640) | prévia social do GitHub |

- O texto dos logos está **convertido em contorno**, por isso renderiza igual no GitHub e em qualquer lugar, sem a fonte instalada.
- **Em 16 px, use a versão pixel-art** do cristal (`favicon-16.png`); de 32 px para cima, a vetorial.
- *Dark* tem o wordmark dourado e o subtítulo em Luminous White sobre fundo escuro; *light* usa Deep Arcana com subtítulo em Arcane Purple; as versões monocromáticas são para impressão e para fundos fotográficos.
- Área de proteção: no mínimo a altura de uma letra do wordmark ao redor do logo.

## 3. Tipografia

**Regra:** fantasia nos títulos; tecnologia na interface.

| Uso | Fonte | Arquivo (`realm/fonts/`) |
|---|---|---|
| Logo | Cinzel Decorative Bold | `CinzelDecorative-Bold.woff` |
| Títulos, rótulos de seção, botões | Cinzel SemiBold / Bold | `Cinzel-Variable.woff` |
| Subtítulos, tagline, falas | Cormorant Garamond (itálico) | `CormorantGaramond-*.woff` |
| Interface, dashboard, números | Inter (algarismos tabulares) | `Inter-Variable.woff` |
| Código, CLI, tabelas técnicas | JetBrains Mono | `JetBrainsMono-Variable.woff` |
| Pixel display | **Aether Pixel** (própria, bitmap 5×7) | `AetherPixel.woff` |

- As fontes são OFL 1.1 (licenças em `realm/fonts/OFL.txt`), em subconjunto latino e servidas localmente, sem CDN.
- A Aether Pixel serve só para badges, plaquinhas, sprites e rótulos curtos, nunca para parágrafos ou tabelas. Use tamanhos múltiplos de 10 px (10, 20, 30) para manter os pixels nítidos.
- Para regerar: `python scripts/build_brand_fonts.py <pasta com os .ttf de github.com/google/fonts>`.

## 4. Paleta

| Nome | HEX | Função | Contraste sobre Night Realm | Contraste sobre Luminous White |
|---|---|---|---:|---:|
| Arcane Purple | `#6A3DF0` | magia, MERLYN, marca | 3,09:1 | 5,73:1 |
| Deep Arcana | `#32175F` | fundos escuros, profundidade | 1,24:1 | 14,24:1 |
| Celestial Blue | `#2E7BFF` | tecnologia e inteligência | 4,70:1 | 3,76:1 |
| Magic Gold | `#F7C24D` | valor, destaque, sucesso | 11,15:1 | 1,59:1 |
| Deep Green | `#1F7A4E` | AELYN, segurança | 3,45:1 | 5,13:1 |
| Emerald Light | `#55C878` | PASS, aprovado, seguro | 8,65:1 | 2,04:1 |
| Forge Bronze | `#B86832` | FORGE, engenharia | 4,42:1 | 4,00:1 |
| Crystal Cyan | `#35CFEA` | dados e telemetria | 9,83:1 | 1,80:1 |
| Luminous White | `#F9FBFF` | texto, luz, contraste | 17,68:1 | — |
| Night Realm | `#0D1230` | dashboard dark, fundos premium | — | 17,68:1 |

Os contrastes seguem a fórmula de luminância relativa da WCAG 2.x. Referências: texto corrido exige 4,5:1; texto grande e elementos gráficos, 3:1.

**Tons derivados** (sombreado de pixel-art e texto): `#9C7BFF` (roxo claro: texto e traço roxo sobre fundo escuro, 5,84:1), `#FFE3A0` (dourado claro), `#C8922B` (dourado escuro, facetas), `#C9D3E6` (prata da AELYN), `#141A45` (fundo de cartões).

**Distribuição:** AETHERIA = Purple + Gold + Celestial Blue · MERLYN = Purple + Gold · FORGE = Bronze + Gold + Cyan · AELYN = Deep Green + Emerald + prata · tecnologia = Blue + Cyan · Safe/PASS = Emerald · Alerta/OOD = Gold/âmbar · Crítico = vermelho `#E5484D`, só funcional e com moderação.

**Cuidados de acessibilidade:**
- Arcane Purple, Deep Green e Deep Arcana **não servem como cor de texto** sobre fundo escuro; use `#9C7BFF`, Emerald Light ou Luminous White.
- Sobre o fundo dos cartões (`#141A45`), o Arcane Purple fica em 2,80:1, abaixo do mínimo de 3:1 para elementos gráficos. Barras roxas precisam ter o valor escrito ao lado (como fazem os gráficos do painel).
- Magic Gold, Emerald Light e Crystal Cyan não servem como texto sobre fundo claro.
- Estado nunca é comunicado só pela cor: badges e recibos trazem ícone e rótulo (PASS, OOD, "protegida").

## 5. Ícones

Cada ícone existe em duas versões com a mesma linguagem visual: **line-art premium** (grade 24, traço 1,5, pontas arredondadas, cor herdada via `currentColor`) e **pixel-art 16-bit** (grade 16×16 na paleta oficial). Ficam num sprite único, `realm/icons.svg`: `#i-<id>` para line-art e `#p-<id>` para pixel-art.

| id | Significado | id | Significado |
|---|---|---|---|
| `aetheria` | cristal arcano, a marca | `adaptive` | cristal geométrico + ciclo |
| `merlyn` | chapéu de mago | `telemetry` | gráfico |
| `forge` | engrenagem | `champion` | Champion–Challenger: duas estrelas em ciclo |
| `aelyn` | escudo + runa | `safe` | escudo + check |
| `tower` | Arcane Tower | `ood` | runa de alerta e limite territorial |
| `the-forge` | The Forge: martelo + engrenagem | `tokens` | moeda com cristal |
| `watch` | Emerald Watch: escudo + folha | `context` | camadas empilhadas |
| `observatory` | Aether Observatory: telescópio | `recovery` | livro com seta de retorno |
| `archives` | The Archives: livro aberto | `labs` | MORSM Labs: frasco |

Uso em HTML: `<svg class="ico"><use href="icons.svg#i-safe"/></svg>`. A pixel-art vai em 16, 32 ou 48 px (múltiplos inteiros), com `image-rendering: pixelated`.

## 6. Ilustração

- **Hero e marketing:** ilustração cinematográfica fantasy-tech, com luz dramática, cristais, arquitetura fantástica e personagens detalhados (key visual em `assets/aetheria_key_visual.jpg`, retratos em `realm/img/`).
- **Produto, social e CLI:** pixel art 16-bit premium, com contornos definidos e sprites reconhecíveis animados quadro a quadro (`realm/img/sprites/`, gerados por `scripts/build_sprites.py`).

## 7. Componentes

O painel (`realm/style.css` + `realm/pixel.css`) define os tokens CSS `--arcane-purple`, `--deep-arcana`, `--celestial-blue`, `--magic-gold`, `--deep-green`, `--emerald-light`, `--forge-bronze`, `--crystal-cyan`, `--luminous-white` e `--night-realm`, e as famílias `--display`, `--title`, `--serif`, `--sans`, `--mono` e `--pixel`.

- **Botões:** primário em dourado com rótulo em Cinzel; fantasma com contorno dourado; na versão light, preenchimento em Deep Arcana.
- **Badges:** borda e ícone na cor do estado e rótulo em JetBrains Mono; na variante pixel, Aether Pixel com cantos retos.
- **Cards:** fundo `#141A45`, borda dourada translúcida, título em Cinzel e número em Inter com algarismos tabulares.
- **Foco:** contorno Crystal Cyan de 2 px em todo elemento interativo.

## 8. Como regerar

```bat
python scripts\build_brand_fonts.py <pasta-com-os-ttf>   :: realm\fonts\*.woff (subconjunto) + Aether Pixel
python scripts\build_brand.py                            :: realm\icons.svg, realm\favicon.svg e realm\brand\*
```

A paleta, a geometria do cristal e os ícones têm uma fonte única (`scripts/brand_icons.py`); o CSS do painel repete só os tokens de cor.

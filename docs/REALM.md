# AETHERIA — The Intelligent Realm

> **Onde cada token tem um propósito.** · *Where every token has a purpose.*
>
> Welcome to Aetheria. A realm where intelligence, efficiency and trust exist in balance.

Aetheria é um reino construído sobre equilíbrio. Conhecimento, eficiência e segurança precisam coexistir.
Nada é desperdiçado. Nada é removido sem propósito. Nada atravessa suas fronteiras sem ser compreendido.

No coração do reino existe uma força chamada **Aether**: a informação. Quanto mais pura, mais poderosa.

```
                     AETHERIA
                  The Intelligent Realm

                         👑
                      MERLYN
                  The Intelligence
                         │
              ┌──────────┴──────────┐
              │                     │
             ⚙️                    🛡️
           FORGE                  AELYN
       The Engineer             The Guardian
         Efficiency                Trust
              │                     │
              └──────────┬──────────┘
                         │
                       ✨ AI
```

## Os três

| Personagem | Papel no reino | O que é no código (todos reais e validados) |
|---|---|---|
| 🧙 **MERLYN** — The Intelligence | Estratégia: governa as decisões e aprende | Preditor de qualidade (Extra Trees por ação), política P11/P11G (`merlyn-1`, `aelyn-1`) e o módulo **Adaptive** (drift, challenger, calibração, gates; só em SHADOW, sem promoção automática) |
| ⚙️ **FORGE** — The Engineer | Eficiência: mantém as máquinas e os recursos | Contagem exata de tokens, compressão estrutural L0/L1, recovery BM25, compositor de misturas e o motor de ações P01–P09 |
| 🛡️ **AELYN** — The Guardian | Confiança: protege as fronteiras | Detector OOD (Mahalanobis + Ledoit–Wolf), fallbacks (OOD→M1, inviável→M0, P11G), gates G1–G12, redação de segredos, só-local, versões imutáveis e rollback |

## As regiões

| Região | Função | Onde fica |
|---|---|---|
| 🏰 **Arcane Tower** | MERLYN: decisões e Adaptive | `morsm_ai/adaptive/`, `morsm_ai/ops/candidates.py` |
| 🔨 **The Forge** | engenharia e otimização | `morsm_ai/context/`, `morsm_ai/static/engine.py` |
| 🌲 **Emerald Watch** | AELYN: OOD, fallback e segurança | `morsm_ai/static/p11_runtime.py` (OOD), `morsm_ai/telemetry/redact.py`, `adaptive/gates.py` |
| 🔭 **Aether Observatory** | telemetria e BI | `morsm_ai/telemetry/`, `AETHERIA/bi/` (`aeth bi`) |
| 📚 **The Archives** | Context Store e registros imutáveis | `context_store/`, `telemetry/raw/`, `registry/` |
| 🧪 **MORSM Labs** | pesquisa (DOE/RSM, misturas, robustez) | `runs/`, `planning/`, `docs/RESULTS_ANALYSIS.md` |

## O ecossistema

| Produto | O que é | Comando |
|---|---|---|
| **Aetheria Console** | CLI e API local | `aeth …`, `aeth serve` |
| **Aetheria Observatory** | painel de BI e telemetria | `aeth bi` |
| **Aetheria Labs** | pesquisa e experimentos (MORSM-AI) | `aeth evals ci`, relatórios em `runs/` |
| **Aetheria Guild** | os agentes: skill e MCP no Claude Code, Codex e Antigravity | `aeth install all` |

## Paleta

A paleta oficial (dez cores), a tipografia, os ícones e as regras de uso estão em [BRAND.md](BRAND.md).

| Cor | Hex | Uso |
|---|---|---|
| Arcane Purple | `#6A3DF0` | magia, MERLYN, marca |
| Deep Arcana | `#32175F` | fundos escuros |
| Celestial Blue | `#2E7BFF` | tecnologia e inteligência |
| Magic Gold | `#F7C24D` | valor, destaque, sucesso |
| Deep Green | `#1F7A4E` | AELYN, segurança |
| Emerald Light | `#55C878` | PASS, estados seguros |
| Forge Bronze | `#B86832` | FORGE, engenharia |
| Crystal Cyan | `#35CFEA` | dados e telemetria |
| Luminous White | `#F9FBFF` | contraste e leitura |
| Night Realm | `#0D1230` | dashboard, fundos premium |

## Personalidade

Premium. Mágica. Tecnológica. Elegante.

> O reino é a narrativa. **Os números não são fantasia:** todas as afirmações do produto vêm dos relatórios dos experimentos, com escopo e limites declarados.

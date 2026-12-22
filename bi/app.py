"""AETHERIA BI — painel de resultados, gráficos e acompanhamento de todos os modelos (Streamlit, somente leitura, 127.0.0.1).
Fonte: bi/results_warehouse.sqlite (gerado por `aeth bi ingest`) e registry/results_history.jsonl (histórico append-only)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

AETH = Path(__file__).resolve().parents[1]
DB = AETH / "bi" / "results_warehouse.sqlite"
HIST = AETH / "registry" / "results_history.jsonl"
MAIN = ["merlyn-1", "aelyn-1", "forge-1", "passthrough"]
COLORS = alt.Scale(domain=MAIN, range=["#5B2C83", "#1F6B4A", "#C9A227", "#8C8C8C"])  # roxo arcano, verde profundo, dourado, cinza
ORDER = {"08B2": 1, "09MIX": 2, "10ROB": 3, "11CROSS": 4, "14CONF": 5}

st.set_page_config(page_title="Aetheria Observatory", page_icon="🔭", layout="wide")


@st.cache_data(ttl=60)
def t(name: str) -> pd.DataFrame:
    if not DB.exists():
        return pd.DataFrame()
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        return pd.read_sql_query(f"SELECT * FROM {name}", c)
    except Exception:  # noqa: BLE001
        return pd.DataFrame()
    finally:
        c.close()


@st.cache_data(ttl=60)
def hist() -> list[dict]:
    return [json.loads(x) for x in HIST.read_text(encoding="utf-8").splitlines() if x.strip()] if HIST.exists() else []


S, M, A, AD, T = t("studies"), t("model_results"), t("archetype_results"), t("adaptive_cycles"), t("telemetry_daily")
H = hist()
if S.empty:
    st.error("Warehouse vazio. Rode `aeth bi ingest`.")
    st.stop()
pages = ["🔴 Ao vivo (agentes)", "Visão geral", "Modelos (leaderboard)", "Evolução", "Arquétipos", "Produção e telemetria", "Adaptive", "Recursos", "Registro de resultados"]
page = st.sidebar.radio("Página", pages)
st.sidebar.caption(f"Última ingestão: {H[-1]['utc'] if H else '—'} · {len(H)} snapshots no histórico")
st.sidebar.caption("Economia = 1 − tokens(modelo)/tokens(contexto completo). Confirmatório ≠ DEV. Telemetria `_cf` = contrafactual.")

if page == "🔴 Ao vivo (agentes)":
    import sys
    sys.path.insert(0, str(AETH))
    from aetheria import live as LV

    @st.fragment(run_every=5)
    def ao_vivo():
        r = LV.report()
        st.title("🔴 Aetheria Observatory — ao vivo")
        st.caption(f"Atualiza a cada 5 s · uso real (origem real_world) · {r['note']}")
        for lab, key in (("Hoje (UTC)", "today"), ("Desde a ativação", "all_time")):
            t = r[key]["total"]
            c = st.columns(4)
            c[0].metric(f"{lab}: requisições", t["requests"])
            c[1].metric("Tokens do contexto completo (cf)", f"{t['tokens_original_cf']:,}".replace(",", " "))
            c[2].metric("Tokens enviados", f"{t['tokens_sent']:,}".replace(",", " "))
            c[3].metric("Economia", f"{t['saving_pct_cf']:.1f} %" if t["saving_pct_cf"] is not None else "—", f"{t['tokens_saved_cf']:,} tokens".replace(",", " "))
        ag = pd.DataFrame([{"agente": k, **v} for k, v in r["all_time"]["by_agent"].items()])
        if len(ag):
            st.subheader("Por agente (desde a ativação)")
            st.altair_chart(alt.Chart(ag).mark_bar(color="#5B2C83").encode(x=alt.X("agente:N", title=None), y=alt.Y("tokens_saved_cf:Q", title="Tokens economizados (cf)"),
                                                                           tooltip=list(ag.columns)).properties(height=240), use_container_width=True)
            st.dataframe(ag, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum uso real ainda. Use o AETHERIA no Claude Code, Codex ou Antigravity (ferramenta aetheria_optimize) ou com `aeth optimize`.")
    ao_vivo()

elif page == "Visão geral":
    st.title("🔭 Aetheria Observatory")
    st.caption("The Intelligent Realm · onde cada token tem um propósito")
    conf = S[S.type == "confirmatory"]
    c = st.columns(6)
    c[0].metric("Estudos registrados", len(S))
    c[1].metric("Confirmatórios", len(conf))
    c[2].metric("Chamadas ao LLM (estudos)", f"{pd.to_numeric(S.get('calls'), errors='coerce').sum():,.0f}".replace(",", " "))
    c[3].metric("Tokens (estudos)", f"{pd.to_numeric(S.get('tokens'), errors='coerce').sum() / 1e6:.1f} M")
    c[4].metric("🧙 Champion (MERLYN)", "merlyn-1 (P11)")
    c[5].metric("🛡️ Guardião (AELYN)", "aelyn-1 (P11G)")
    k = M[(M.study_id.isin(["08B2", "14CONF"])) & (M.model_id.isin(MAIN[:2]))]
    st.subheader("Evidência confirmatória")
    st.dataframe(k[["study_id", "model_id", "quality", "quality_lcb", "delta", "delta_lcb", "economy", "economy_lcb", "worst_archetype", "worst_delta", "passes"]].round(4),
                 use_container_width=True, hide_index=True)
    st.subheader("Estudos")
    st.dataframe(S[[c for c in ("study_id", "name", "type", "families", "calls", "tokens", "llm", "state", "review") if c in S]], use_container_width=True, hide_index=True)

elif page == "Modelos (leaderboard)":
    st.title("⚙️ The Forge — modelos: qualidade × economia")
    llms = sorted(M.llm.dropna().unique())
    llm = st.selectbox("LLM de destino", llms, index=llms.index("qwen2.5-coder:7b") if "qwen2.5-coder:7b" in llms else 0)
    show_research = st.checkbox("incluir braços de pesquisa (misturas, âncoras)", value=False)
    X = M[(M.llm == llm) & (M.model_id.isin(MAIN) | show_research)].copy()
    X["ordem"] = X.study_id.map(ORDER)
    sc = alt.Chart(X).mark_circle(size=140, opacity=0.85).encode(
        x=alt.X("economy:Q", title="Economia de tokens", axis=alt.Axis(format="%")), y=alt.Y("quality:Q", title="Qualidade (acerto)", scale=alt.Scale(zero=False)),
        color=alt.Color("model_id:N", scale=COLORS if not show_research else alt.Undefined, title="Modelo"), shape=alt.Shape("study_id:N", title="Estudo"),
        tooltip=["study_id", "model_id", "policy", alt.Tooltip("quality:Q", format=".3f"), alt.Tooltip("delta:Q", format="+.3f"), alt.Tooltip("economy:Q", format=".1%"), "passes"])
    st.altair_chart(sc.properties(height=420), use_container_width=True)
    bar = alt.Chart(X[X.model_id.isin(MAIN)]).mark_bar().encode(x=alt.X("model_id:N", title=None), y=alt.Y("delta:Q", title="Δ qualidade vs contexto completo"),
                                                                 color=alt.Color("model_id:N", scale=COLORS, legend=None), column=alt.Column("study_id:N", title="Estudo",
                                                                                                                                              sort=sorted(ORDER, key=ORDER.get)))
    st.altair_chart(bar.properties(width=150, height=220), use_container_width=False)
    st.caption("Margem de não inferioridade: −0,05.")
    st.dataframe(X.drop(columns=["ordem"]).round(4), use_container_width=True, hide_index=True)

elif page == "Evolução":
    st.title("🧪 MORSM Labs — evolução dos modelos")
    X = M[M.model_id.isin(MAIN[:2]) & M.study_id.isin(ORDER) & (M.llm == "qwen2.5-coder:7b")].copy()
    X["ordem"] = X.study_id.map(ORDER)
    for met, lab in (("economy", "Economia"), ("quality", "Qualidade"), ("delta", "Δ vs contexto completo")):
        ch = alt.Chart(X).mark_line(point=True).encode(x=alt.X("study_id:N", sort=sorted(ORDER, key=ORDER.get), title="Estudo (ordem cronológica)"),
                                                       y=alt.Y(f"{met}:Q", title=lab, scale=alt.Scale(zero=False)), color=alt.Color("model_id:N", scale=COLORS, title="Modelo"),
                                                       tooltip=["study_id", "model_id", alt.Tooltip(f"{met}:Q", format=".3f")])
        st.altair_chart(ch.properties(height=220, title=lab), use_container_width=True)
    Hh = pd.DataFrame([{"ingest_utc": s["utc"], **r} for s in H for r in s.get("leaderboard", [])])
    if len(Hh):
        st.subheader("Histórico de ingestões (registro append-only)")
        st.caption("Cada `aeth bi ingest` grava um snapshot; novos estudos e resultados manuais aparecem aqui ao longo do tempo.")
        st.dataframe(Hh[Hh.model_id.isin(MAIN)].sort_values(["ingest_utc", "study_id"]).round(4), use_container_width=True, hide_index=True)

elif page == "Arquétipos":
    st.title("🛡️ Emerald Watch — resultados por arquétipo")
    sid = st.selectbox("Estudo", [s for s in sorted(A.study_id.unique(), key=lambda s: ORDER.get(s, 9))])
    X = A[A.study_id == sid]
    llm = st.selectbox("LLM", sorted(X.llm.dropna().unique()))
    X = X[X.llm == llm]
    hm = alt.Chart(X).mark_rect().encode(x=alt.X("archetype:N", title="Arquétipo"), y=alt.Y("model_id:N", title="Modelo"),
                                         color=alt.Color("delta:Q", title="Δ vs completo", scale=alt.Scale(scheme="blueorange", domain=[-0.25, 0.25], reverse=True)),
                                         tooltip=["model_id", "archetype", alt.Tooltip("quality:Q", format=".3f"), alt.Tooltip("delta:Q", format="+.3f")])
    txt = alt.Chart(X).mark_text(fontSize=11).encode(x="archetype:N", y="model_id:N", text=alt.Text("delta:Q", format="+.3f"))
    st.altair_chart((hm + txt).properties(height=max(160, 34 * X.model_id.nunique())), use_container_width=True)
    q = alt.Chart(X).mark_bar().encode(x=alt.X("archetype:N", title=None), y=alt.Y("quality:Q", title="Qualidade"), color="model_id:N", xOffset="model_id:N")
    st.altair_chart(q.properties(height=260), use_container_width=True)
    st.caption("Limite de dano por arquétipo: Δ > −0,10. json_tool e logs têm teto baixo até no contexto completo.")

elif page == "Produção e telemetria":
    st.title("🔭 Aether Observatory — produção e telemetria")
    if T.empty:
        st.info("Sem telemetria.")
    else:
        org = st.multiselect("Origem", sorted(T.origin.unique()), default=sorted(T.origin.unique()))
        X = T[T.origin.isin(org)]
        c = st.columns(4)
        c[0].metric("Requisições", f"{X.requests.sum():,.0f}".replace(",", " "))
        c[1].metric("Tokens originais (cf)", f"{X.tokens_original_cf.sum():,.0f}".replace(",", " "))
        c[2].metric("Tokens usados", f"{X.tokens_used_logical.sum():,.0f}".replace(",", " "))
        c[3].metric("Economia (cf)", f"{100 * (1 - X.tokens_used_logical.sum() / X.tokens_original_cf.sum()):.1f} %" if X.tokens_original_cf.sum() else "—")
        g = X.groupby(["origin", "policy", "model"], dropna=False).agg(requests=("requests", "sum"), t0=("tokens_original_cf", "sum"), t1=("tokens_used_logical", "sum"),
                                                                       succ=("successes", "sum"), lab=("labeled", "sum")).reset_index()
        g["economia_cf"] = 1 - g.t1 / g.t0
        g["qualidade"] = g.succ / g.lab.where(g.lab > 0)
        g["tokens_por_sucesso"] = g.t1 / g.succ.where(g.succ > 0)
        st.altair_chart(alt.Chart(g).mark_bar().encode(x=alt.X("policy:N"), y=alt.Y("economia_cf:Q", axis=alt.Axis(format="%"), title="Economia (cf)"), color="origin:N",
                                                       xOffset="origin:N", tooltip=list(g.columns)).properties(height=260), use_container_width=True)
        st.dataframe(g.round(4), use_container_width=True, hide_index=True)
        st.altair_chart(alt.Chart(X).mark_line(point=True).encode(x="date:T", y=alt.Y("requests:Q", title="Requisições/dia"), color="origin:N").properties(height=220),
                        use_container_width=True)
        st.caption("A origem real_world fica vazia até haver tráfego real; benchmark (14-CONF) é confirmatório e nunca entra no treino.")

elif page == "Adaptive":
    st.title("🏰 Arcane Tower — Adaptive (MERLYN)")
    if AD.empty:
        st.info("Sem ciclos.")
    else:
        ch = alt.Chart(AD).mark_bar().encode(x="version_id:N", y=alt.Y("calibration_error:Q", title="Erro de calibração"), color="state:N")
        lim = alt.Chart(pd.DataFrame({"y": [0.05]})).mark_rule(strokeDash=[4, 4], color="#A3321F").encode(y="y:Q")
        st.altair_chart((ch + lim).properties(height=260), use_container_width=True)
        st.caption("Gate G7: calibração ≤ 0,05 (linha tracejada). Nenhuma promoção automática.")
        rows = []
        for r in AD.itertuples():
            for g, v in json.loads(r.gates).items():
                rows.append({"version_id": r.version_id, "gate": g, "resultado": v})
        G = pd.DataFrame(rows)
        st.altair_chart(alt.Chart(G).mark_rect().encode(x="gate:N", y="version_id:N", color=alt.Color("resultado:N", scale=alt.Scale(domain=["PASS", "FAIL"], range=["#1F6B4A", "#A3321F"])))
                        .properties(height=120), use_container_width=True)
        st.dataframe(AD.round(4), use_container_width=True, hide_index=True)

elif page == "Recursos":
    st.title("Recursos por estudo")
    X = S.dropna(subset=["calls"]).copy() if "calls" in S else pd.DataFrame()
    X = X[pd.to_numeric(X.calls, errors="coerce") > 0] if len(X) else X
    if len(X):
        X["tokens_M"] = pd.to_numeric(X.tokens, errors="coerce") / 1e6
        c1, c2 = st.columns(2)
        c1.altair_chart(alt.Chart(X).mark_bar(color="#5B2C83").encode(x=alt.X("study_id:N", sort=sorted(ORDER, key=ORDER.get)), y=alt.Y("calls:Q", title="Chamadas")).properties(height=260),
                        use_container_width=True)
        c2.altair_chart(alt.Chart(X).mark_bar(color="#1F6B4A").encode(x=alt.X("study_id:N", sort=sorted(ORDER, key=ORDER.get)), y=alt.Y("tokens_M:Q", title="Tokens (milhões)")).properties(height=260),
                        use_container_width=True)
        st.caption("Custo financeiro: 0 (inferência local).")

else:
    st.title("📚 The Archives — registro de resultados")
    st.markdown("""
- **Atualizar o painel:** `aeth bi ingest` (lê todos os relatórios e a telemetria; grava um snapshot no histórico append-only).
- **Registrar um resultado novo** (por exemplo, avaliação em tarefas reais ou outro LLM):
  `aeth results add --study REAL01 --policy P11 --llm qwen2.5-coder:7b --quality 0.81 --delta -0.01 --economy 0.48 --notes "..."`
- **Novos estudos** que sigam o padrão `runs/<estudo>/reports/DECISION_*.json` entram automaticamente na próxima ingestão.
- O histórico (`registry/results_history.jsonl`) e os resultados manuais (`registry/manual_results.jsonl`) nunca são editados: são a memória para melhorar os modelos ao longo do tempo.
""")
    man = AETH / "registry" / "manual_results.jsonl"
    if man.exists():
        st.subheader("Resultados manuais")
        st.dataframe(pd.DataFrame([json.loads(x) for x in man.read_text(encoding="utf-8").splitlines() if x.strip()]), use_container_width=True, hide_index=True)
    if H:
        st.subheader("Ingestões")
        st.dataframe(pd.DataFrame([{"utc": s["utc"], **s["counts"], "fontes_ausentes": len(s["missing_sources"]), "sha": s["warehouse_sha256"][:12]} for s in H]),
                     use_container_width=True, hide_index=True)

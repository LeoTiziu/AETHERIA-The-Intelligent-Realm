"""Treino e validação offline de um challenger (subprocesso: importa o script de pesquisa run_08b1r, que instala a guarda de rede).

Uso: python -m morsm_ai.adaptive.challenger --version-id challenger_v3 [--parent champion_v1]

- O champion NUNCA é treinado in-place: o challenger é um objeto novo (`challenger_vN`).
- Treino: linhas do treino do champion (08B.1 DEV) + logs rotulados do 10-ROBUST DEV do lote A (famílias), mesma regra/hiperparâmetros da P11
  (leaf, λ, q*), OOD do champion mantido (sem limiar novo).
- Calibração: probabilidades out-of-fold por CV agrupada por família (K = 5) dentro do treino → seleção do calibrador (raw/Platt/isotônico/beta)
  por log-loss em CV agrupada → calibrador final ajustado em todas as OOF. O lote de validação nunca entra.
- Validação: replay no lote B (famílias disjuntas), só ações observadas no log são avaliáveis (cobertura é gate). Dados confirmatórios
  (08B.2, 14-CONF) são proibidos no treino (G11).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

LOC = Path(__file__).resolve().parents[2]
R1R = LOC / "runs" / "08B1R_CONTEXTUAL_POLICY_ENGINE"
RB = LOC / "planning" / "10ROBUST"
RBR = LOC / "runs" / "MORSM_MASTER_CONTINUATION" / "10_ROBUST"
P11_SHA = "bc1f097c1e8dde6a8c5718248ef37337d08f39ae9e1fe4542ff0d85e1905b12c"
SEED = 20280701          # mesmo do 13-ADAPTIVE: mesmos lotes A/B
K = 5
CONFIRMATORY_PREFIXES = ("BK",)   # 08B.2-CONF; o 14-CONF acrescenta o seu prefixo em --forbid-prefix


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_obj(o) -> str:
    return sha_bytes(json.dumps(o, sort_keys=True, ensure_ascii=False, default=str).encode())


def lots(meta: pd.DataFrame):
    fams = sorted(meta.family_id.unique())
    rng = np.random.default_rng(SEED)
    lotA = set()
    for a, g in meta.drop_duplicates("family_id").groupby("archetype"):
        fa = sorted(g.family_id)
        rng.shuffle(fa)
        lotA |= set(fa[: len(fa) // 2])
    return lotA, [f for f in fams if f not in lotA]


def action_tables(store_db: Path, case_ids: set) -> pd.DataFrame:
    """Tabela (case_id, action, T_in) lida do replay store (candidates da telemetria, origem replay)."""
    import sqlite3
    with sqlite3.connect(store_db) as c:
        A = pd.read_sql_query("SELECT r.case_id, c.action_id AS action, c.exact_logical_tokens AS T_in FROM candidates c JOIN requests r ON r.request_id = c.request_id "
                              "WHERE r.origin = 'replay' AND r.case_id IS NOT NULL AND r.policy = 'P11'", c)
    A = A[A.case_id.isin(case_ids)].drop_duplicates(["case_id", "action"])
    return A


def train(fit: pd.DataFrame, fcols, leaf: int, RR) -> object:
    return RR.AC(leaf, fcols).fit(fit)


def oof_probs(fit: pd.DataFrame, fcols, leaf: int, RR, seed: int) -> np.ndarray:
    fams = np.array(sorted(fit.family_id.unique()))
    rng = np.random.default_rng(seed)
    rng.shuffle(fams)
    fold = {f: i % K for i, f in enumerate(fams)}
    fk = fit.family_id.map(fold).to_numpy()
    p = np.full(len(fit), np.nan)
    for k in range(K):
        m = RR.AC(leaf, fcols).fit(fit[fk != k])
        p[fk == k] = m.predict(fit[fk == k])
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version-id", required=True)
    ap.add_argument("--parent", default="champion_v1")
    ap.add_argument("--telemetry-root", default=str(LOC / "telemetry"))
    ap.add_argument("--forbid-prefix", action="append", default=[])
    a = ap.parse_args(argv)
    t0 = time.time()
    sys.path.insert(0, str(LOC))
    sys.path.insert(0, str(R1R / "scripts"))
    import run_08b1r as RR  # noqa: E402  guarda de rede ativa (offline)
    from morsm_ai.adaptive import calibration as CAL
    from morsm_ai.adaptive import gates as GT
    from morsm_ai.adaptive.registry import Registry
    from morsm_ai.ops import candidates as CD
    troot = Path(a.telemetry_root)
    areg = troot / "registry" / "adaptive"
    out = areg / "cycles" / a.version_id
    out.mkdir(parents=True, exist_ok=True)
    (areg / "models").mkdir(parents=True, exist_ok=True)
    reg = Registry(areg)
    p11p = R1R / "models" / "P11_FROZEN.joblib"
    assert sha_bytes(p11p.read_bytes()) == P11_SHA
    champ = joblib.load(p11p)
    params = json.loads((R1R / "models" / "P11_FROZEN_PARAMS.json").read_text(encoding="utf-8"))
    fcols = champ["ac"].fcols
    d = RR.Data()
    cases = json.loads((RB / "corpus" / "corpus_10ROB_dev_public.json").read_text(encoding="utf-8"))["cases"]
    meta = pd.DataFrame(cases)[["case_id", "family_id", "archetype", "noise", "kind_detected", "tier"]]
    F1 = pd.read_csv(RB / "plan" / "FEATURES_F1_10ROB_DEV.csv")
    O = pd.read_csv(RBR / "eval" / "DEV_OUTCOMES_10ROB.csv")
    O = O[O.status == "OK"]
    lotA, lotB = lots(meta)
    obs = O[O.arm.isin(["M0", "M1", "P11"])].copy()
    obs["action"] = np.where(obs.arm == "P11", obs.design_point, obs.arm)
    obs = obs.drop_duplicates(["case_id", "action"])
    newrows = obs[obs.family_id.isin(lotA)][["case_id", "family_id", "action", "Y", "T_out"]].merge(
        F1.drop(columns=[c for c in ("family_id", "archetype", "difficulty", "tier", "variant") if c in F1.columns]), on="case_id")
    newrows["retention"] = newrows.action.map(lambda x: RR.PT_RB.get(x, (1.0, 0.0))[0])
    newrows["rec_budget"] = newrows.action.map(lambda x: RR.PT_RB.get(x, (1.0, 0.0))[1])
    cols = ["family_id", "action", "Y", "T_out", "retention", "rec_budget"] + fcols
    fit = pd.concat([d.fitrows[cols], newrows[cols]], ignore_index=True)
    forbid = tuple(CONFIRMATORY_PREFIXES) + tuple(a.forbid_prefix)
    leak = {"train_valid_disjoint": not (set(fit.family_id) & set(lotB)), "confirmatory_in_train": int(fit.family_id.astype(str).str.startswith(forbid).sum()),
            "forbidden_prefixes": list(forbid)}
    leak["ok"] = leak["train_valid_disjoint"] and leak["confirmatory_in_train"] == 0
    # ---- calibração escolhida só dentro do treino (OOF agrupado por família)
    p_oof = oof_probs(fit, fcols, params["leaf"], RR, SEED)
    best, cvtab = CAL.select_grouped(p_oof, fit.Y.to_numpy(int), fit.family_id.to_numpy(), k=K, seed=SEED)
    cvtab.to_csv(out / "CALIBRATION_CV_TRAIN.csv", index=False)
    cal = CAL.Calibrator(best).fit(p_oof, fit.Y.to_numpy(int))
    ac = train(fit, fcols, params["leaf"], RR)
    obj = {"ac": ac, "maha": champ["maha"], "lambda": champ["lambda"], "thr": champ["thr"], "t_out": float(fit.T_out.mean()), "calibrator": cal,
           "nota": "OOD do champion mantido (sem limiar novo); calibrador escolhido por CV agrupada no treino"}
    mp = areg / "models" / f"{a.version_id}.joblib"
    if mp.exists():
        raise SystemExit(f"STOP: {mp.name} já existe (versões imutáveis)")
    joblib.dump(obj, mp)
    # ---- reprodutibilidade: segundo ajuste com a mesma seed deve dar as mesmas probabilidades
    idsB = set(meta[meta.family_id.isin(lotB)].case_id)
    FB = F1[F1.case_id.isin(idsB)].reset_index(drop=True)
    AB = action_tables(troot / "db" / "morsm_telemetry.sqlite", idsB)
    missing = sorted(idsB - set(AB.case_id))
    if missing:
        raise SystemExit(f"STOP: replay store sem tabela de ações para {len(missing)} casos do lote B (rode a ingestão de replay)")
    FB = FB[FB.case_id.isin(set(AB.case_id))].reset_index(drop=True)
    H1, _ = CD.evaluate(obj, FB, AB, calibrator=cal)
    ac_b = train(fit, fcols, params["leaf"], RR)
    H2, _ = CD.evaluate({**obj, "ac": ac_b}, FB, AB, calibrator=CAL.Calibrator(best).fit(p_oof, fit.Y.to_numpy(int)))
    repro = {"ok": bool(np.allclose(H1.p.to_numpy(), H2.p.to_numpy(), atol=0, rtol=0)), "pred_sha256": sha_bytes(np.round(H1.p.to_numpy(), 12).tobytes())}
    # ---- replay no lote B
    _, D2 = CD.evaluate(obj, FB, AB, calibrator=cal)
    _, D1 = CD.evaluate(champ, FB, AB)
    look = obs.set_index(["case_id", "action"])
    m0 = O[O.arm == "M0"].set_index("case_id")
    V = D2[["case_id", "acao_P11", "p_pred", "ood_flag"]].rename(columns={"acao_P11": "acao_ch", "p_pred": "p_ch", "ood_flag": "ood_ch"}).merge(
        D1[["case_id", "acao_P11", "p_pred", "ood_flag"]].rename(columns={"acao_P11": "acao_cp", "p_pred": "p_cp", "ood_flag": "ood_cp"}), on="case_id").merge(meta, on="case_id")
    V["evaluable"] = [(c, x) in look.index for c, x in zip(V.case_id, V.acao_ch)]
    V["Y_ch"] = [look.Y.get((c, x), np.nan) for c, x in zip(V.case_id, V.acao_ch)]
    V["T_ch"] = [look["T"].get((c, x), np.nan) for c, x in zip(V.case_id, V.acao_ch)]
    V["Y_cp"] = [look.Y.get((c, x), np.nan) for c, x in zip(V.case_id, V.acao_cp)]
    V["T_cp"] = [look["T"].get((c, x), np.nan) for c, x in zip(V.case_id, V.acao_cp)]
    V["Y0"], V["T0"] = V.case_id.map(m0.Y), V.case_id.map(m0["T"])
    V.to_csv(out / "OFFLINE_VALIDATION_REPLAY.csv", index=False)
    E = V[V.evaluable]
    calm = {"challenger": CAL.metrics(E.p_ch, E.Y_ch), "champion": CAL.metrics(V[V.Y_cp.notna()].p_cp, V[V.Y_cp.notna()].Y_cp)}
    reloaded = joblib.load(mp)
    H3, _ = CD.evaluate(reloaded, FB, AB, calibrator=reloaded["calibrator"])
    integ = {"ok": bool(reg.champion() is not None and reg.verify(reg.champion()) and np.array_equal(H1.p.to_numpy(), H3.p.to_numpy())),
             "model_sha256": sha_bytes(mp.read_bytes()), "champion": reg.champion(), "reload_same_predictions": bool(np.array_equal(H1.p.to_numpy(), H3.p.to_numpy()))}
    gates, metrics = GT.evaluate(V, integ, leak, repro, seed=SEED)
    state = GT.decision(gates)
    rec = {"version_id": a.version_id, "parent_version": a.parent, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "training_dataset_hash": sha_obj({"base": "08B1_DEV", "logs_lotA": sorted(lotA), "n_rows": len(fit)}),
           "dataset": {"base": "runs/08B1_RSM_ML_BENCHMARK (DEV, treino do champion)", "novos": "10-ROBUST DEV, lote A (ações observadas)", "n_linhas": len(fit), "n_novas": len(newrows)},
           "time_window": "lote único (dados sintéticos de 2026-12; sem ordem temporal de produção)", "families_train": sorted(set(fit.family_id.astype(str))),
           "families_validation": lotB, "features": fcols, "hyperparameters": {"leaf": params["leaf"], "lambda": champ["lambda"], "q_star": params.get("q_star"), "n_estimators": 200,
                                                                                 "random_state": 0, "ood": "champion (thr congelado)"},
           "seed": SEED, "calibrator": {**cal.describe(), "selecao": "log-loss médio em CV agrupada (K=5) sobre OOF do treino", "tabela": cvtab.to_dict("records")},
           "hashes": {"model": integ["model_sha256"], "champion_p11": P11_SHA, "feature_schema": sha_obj(fcols)},
           "metrics": {**{k: v for k, v in metrics.items() if k not in ("integrity", "leakage", "reproducibility")}, "calibration_lotB": calm},
           "gates": gates, "decision_reason": state if state == "PROMOTION_RECOMMENDED" else "falhou: " + ", ".join(k for k, v in gates.items() if v != "PASS"),
           # campos exigidos pelo Registry
           "feature_schema_hash": sha_obj(fcols), "model_hash": integ["model_sha256"], "policy_hash": sha_obj({"P_MIN": 0.65, "DELTA": 0.05, "lambda": champ["lambda"]}),
           "mixture_hash": None, "OOD_hash": sha_obj({"thr": champ["thr"]}), "approval_state": "CHALLENGER", "rollback_target": a.parent}
    reg.register(rec, artifacts={"model": mp})
    reg.mark(a.version_id, "EVALUATION")
    if state == "PROMOTION_RECOMMENDED":
        reg.mark(a.version_id, "CANDIDATE_READY")
        reg.mark(a.version_id, "PROMOTION_RECOMMENDED", {"gates": gates, "nota": "aguarda decisão humana; sem promoção automática"})
    else:
        reg.reject(a.version_id, gates)
    res = {"version_id": a.version_id, "state": state, "gates": gates, "metrics": metrics, "calibrator": best, "cv_table": cvtab.to_dict("records"),
           "calibration_lotB": calm, "model": str(mp.relative_to(LOC)), "model_sha256": integ["model_sha256"], "seconds": time.time() - t0}
    (out / "CYCLE_RESULT.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("version_id", "state", "gates", "calibrator", "calibration_lotB")}, ensure_ascii=False, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

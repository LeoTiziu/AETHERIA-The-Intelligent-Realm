"""Benchmark de modelos com validação cruzada AGRUPADA e ANINHADA (família = unidade; folds externos/internos congelados em CV_SPLITS_08B1.json).
Tudo que é aprendido (padronização, hiperparâmetros, calibração, kernels) usa só as famílias de treino do fold. Armazena todas as previsões externas OOF.
"""
from __future__ import annotations

import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy import stats
from sklearn.metrics import average_precision_score, f1_score, log_loss, matthews_corrcoef, roc_auc_score

from morsm_ai.rsm import models as M

warnings.filterwarnings("ignore")
EPS = 1e-4


# ----------------------------------------------------------------------------------------------------------------- métricas
def calib(y, p):
    """Intercepto e inclinação de calibração: logit(P(Y=1)) = a + b·logit(p) (None se indefinido)."""
    from sklearn.linear_model import LogisticRegression
    y = np.asarray(y, int)
    if y.min() == y.max():
        return None, None
    z = np.log(np.clip(p, EPS, 1 - EPS) / (1 - np.clip(p, EPS, 1 - EPS)))[:, None]
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(z, y)
    return float(lr.intercept_[0]), float(lr.coef_[0, 0])


def ece(y, p, bins=10):
    y, p = np.asarray(y, float), np.asarray(p, float)
    e = 0.0
    for lo in np.linspace(0, 1, bins, endpoint=False):
        m = (p >= lo) & (p < lo + 1 / bins + (1e-9 if lo + 1 / bins >= 1 else 0))
        if m.any():
            e += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(e)


def q_metrics(y, p, thr=0.5) -> dict:
    y = np.asarray(y, int)
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    out = {"log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), "brier": float(np.mean((p - y) ** 2)), "prevalencia": float(y.mean())}
    both = y.min() != y.max()
    varied = len(np.unique(np.round(p, 6))) > 3
    out["auroc"] = float(roc_auc_score(y, p)) if both and varied else np.nan
    out["auprc"] = float(average_precision_score(y, p)) if both and varied else np.nan
    yh = (p >= thr).astype(int)
    out["accuracy"] = float((yh == y).mean())
    tp, tn = int(((yh == 1) & (y == 1)).sum()), int(((yh == 0) & (y == 0)).sum())
    fp, fn = int(((yh == 1) & (y == 0)).sum()), int(((yh == 0) & (y == 1)).sum())
    sens = tp / (tp + fn) if tp + fn else np.nan          # sensibilidade para SUCESSO
    spec = tn / (tn + fp) if tn + fp else np.nan          # especificidade (= sensibilidade para FALHAS)
    out.update({"sensibilidade": sens, "especificidade": spec, "balanced_accuracy": float(np.nanmean([sens, spec])) if both else np.nan,
                "f1": float(f1_score(y, yh, zero_division=0)) if both else np.nan, "mcc": float(matthews_corrcoef(y, yh)) if both else np.nan, "ece": ece(y, p)})
    a, b = calib(y, p)
    out["calib_intercept"], out["calib_slope"] = (a if a is not None else np.nan), (b if b is not None else np.nan)
    return out


def t_metrics(t, that, sd=None) -> dict:
    t, that = np.asarray(t, float), np.asarray(that, float)
    e = that - t
    out = {"mae": float(np.abs(e).mean()), "rmse": float(np.sqrt((e ** 2).mean())), "wape": float(np.abs(e).sum() / t.sum()), "vies": float(e.mean()), "erro_rel_medio": float(np.mean(np.abs(e) / t)),
           "r2_pred": float(1 - (e ** 2).sum() / ((t - t.mean()) ** 2).sum())}
    if sd is not None:
        lo, hi = that * np.exp(-1.96 * sd), that * np.exp(1.96 * sd)
        out["cobertura_ic95"] = float(((t >= lo) & (t <= hi)).mean())
    return out


# ----------------------------------------------------------------------------------------------------------------- dados
def prepare(outcomes: pd.DataFrame, f1: pd.DataFrame, drop_rep1: bool) -> pd.DataFrame:
    """Linhas do delineamento (braços R**B**) com características F1 do caso; flags: `fit` (entra no ajuste) e `eval`."""
    d = outcomes[(outcomes.status == "OK") & outcomes.arm.str.startswith("R")].copy()
    d = d.merge(f1.drop(columns=[c for c in f1.columns if c in d.columns and c not in ("case_id",)]), on="case_id", how="left")
    d["T_in_exact"] = d["T_in"]
    d["fit"] = ~((d.replicate == 1) & drop_rep1)
    return d[d.fit].reset_index(drop=True)


def hp_key(hp: dict) -> str:
    return ",".join(f"{k}={v}" for k, v in sorted(hp.items())) or "-"


def tune(reg: dict, fs: str, train: pd.DataFrame, inner: dict, kind: str):
    grid = reg["grid"]
    if len(grid) == 1:
        return grid[0], []
    fam = train.family_id.map(inner)
    res = []
    for hp in grid:
        loss = []
        for j in sorted(fam.dropna().unique()):
            tr, va = train[fam != j], train[fam == j]
            if len(va) == 0:
                continue
            try:
                m = reg["factory"](fs, **hp).fit(tr)
                p = m.predict(va)
                if kind == "Q":
                    y = va.Y.to_numpy(int)
                    pp = np.clip(p, EPS, 1 - EPS)
                    loss.append(float(-np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp))))
                else:
                    loss.append(float(np.sqrt(np.mean((np.log(p) - np.log(va["T"].to_numpy(float))) ** 2))))
            except Exception:  # noqa: BLE001
                loss.append(np.inf)
        res.append({"hp": hp_key(hp), "perda_interna": float(np.mean(loss))})
    best = grid[int(np.argmin([r["perda_interna"] for r in res]))]
    return best, res


def run_task(name: str, fs: str, k: int, df: pd.DataFrame, cv: dict, extra: dict | None = None):
    reg = M.registry()[name]
    kind = reg["kind"]
    outer = cv["outer"]
    fam_fold = df.family_id.map(outer)
    train, test = df[fam_fold != k], df[fam_fold == k]
    hold = (extra or {}).get("hold_point")
    if hold:   # interpolação: o ponto experimental excluído do treino é o único avaliado no teste
        train, test = train[train.design_point != hold], test[test.design_point == hold]
    inner = cv["inner"][str(k)]
    t0 = time.perf_counter()
    err = None
    try:
        hp, tune_res = tune(reg, fs, train, inner, kind)
        m = reg["factory"](fs, **hp).fit(train)
        fit_s = time.perf_counter() - t0
        t1 = time.perf_counter()
        p = m.predict(test)
        sd = m.predict_sd(test)
        pred_s = time.perf_counter() - t1
        info = dict(getattr(m, "info", {}) or {})
        if hasattr(m, "m") and hasattr(m.m, "info"):
            info.update({f"m_{a}": b for a, b in m.m.info.items() if not isinstance(b, (list, dict))})
    except Exception as e:  # noqa: BLE001
        err, p, sd, hp, tune_res, fit_s, pred_s, info = str(e)[:200], None, None, {}, [], time.perf_counter() - t0, 0.0, {}
    return {"hold": (extra or {}).get("hold_point"), "model": name, "fs": fs, "fold": k, "hp": hp_key(hp) if err is None else "-", "erro": err, "fit_s": fit_s, "pred_s": pred_s, "n_train": len(train), "n_test": len(test),
            "info": {a: b for a, b in info.items() if isinstance(b, (int, float, str, bool))}, "tune": tune_res, "idx": test.index.to_numpy(), "p": None if p is None else np.asarray(p, float),
            "sd": None if sd is None else np.asarray(sd, float)}


def benchmark(df: pd.DataFrame, cv: dict, names: list[str], fsets: dict[str, list[str]] | None, out: Path, n_jobs: int = 4, folds=range(8), tag: str = "", holds=(None,)) -> pd.DataFrame:
    reg = M.registry()
    tasks = []
    for n in names:
        r = reg[n]
        if r["status"] != "EXECUTED":
            continue
        for fs in (fsets or {}).get(n, r["fsets"]):
            for k in folds:
                for h in holds:
                    tasks.append((n, fs, k, h))
    res = Parallel(n_jobs=n_jobs, backend="loky")(delayed(run_task)(n, fs, k, df, cv, {"hold_point": h} if h else None) for n, fs, k, h in tasks)
    rows, oof = [], []
    for r in res:
        rows.append({k: v for k, v in r.items() if k not in ("idx", "p", "sd", "info", "tune")} | {f"info_{a}": b for a, b in r["info"].items()})
        if r["p"] is not None:
            kind = reg[r["model"]]["kind"]
            o = df.loc[r["idx"], ["physical_attempt_id", "family_id", "case_id", "archetype", "tier", "difficulty", "design_point", "replicate", "x1", "x2", "Y", "T"]].copy()
            o["model"], o["fs"], o["fold"], o["kind"], o["pred"] = r["model"], r["fs"], r["fold"], kind, r["p"]
            o["hold"] = r["hold"]
            o["pred_sd"] = r["sd"] if r["sd"] is not None else np.nan
            oof.append(o)
    F = pd.DataFrame(rows)
    O = pd.concat(oof, ignore_index=True) if oof else pd.DataFrame()
    out.mkdir(parents=True, exist_ok=True)
    F.to_csv(out / f"CV_FOLD_RESULTS_{tag}.csv", index=False)
    O.to_csv(out / f"OOF_PREDICTIONS_{tag}.csv", index=False)
    return O


def summarize(O: pd.DataFrame, F: pd.DataFrame | None = None) -> pd.DataFrame:
    rows = []
    for (m, fs, kind), g in O.groupby(["model", "fs", "kind"]):
        r = {"model": m, "fs": fs, "kind": kind, "n_linhas": len(g), "n_familias": int(g.family_id.nunique())}
        if kind == "Q":
            r.update(q_metrics(g.Y, g.pred))
            fam = g.assign(l=-(g.Y * np.log(np.clip(g.pred, EPS, 1 - EPS)) + (1 - g.Y) * np.log(1 - np.clip(g.pred, EPS, 1 - EPS)))).groupby("family_id").l.mean()
            r["log_loss_familia_dp"] = float(fam.std(ddof=1))
        else:
            sd = g.pred_sd.to_numpy() if g.pred_sd.notna().all() else None
            r.update(t_metrics(g["T"], g.pred, sd))
        if F is not None:
            f = F[(F.model == m) & (F.fs == fs)]
            r.update({"fit_s_medio": float(f.fit_s.mean()), "pred_s_medio": float(f.pred_s.mean()), "n_falhas": int(f.erro.notna().sum())})
        rows.append(r)
    return pd.DataFrame(rows)


def family_losses(O: pd.DataFrame, kind: str) -> pd.DataFrame:
    """Perda média por família × (model, fs): log loss (Q) ou erro absoluto relativo (T)."""
    g = O[O.kind == kind].copy()
    if kind == "Q":
        p = np.clip(g.pred, EPS, 1 - EPS)
        g["loss"] = -(g.Y * np.log(p) + (1 - g.Y) * np.log(1 - p))
    else:
        g["loss"] = np.abs(g.pred - g["T"]) / g["T"]
    g["mf"] = g.model + "|" + g.fs
    return g.groupby(["family_id", "mf"]).loss.mean().unstack()


def pairwise(O: pd.DataFrame, kind: str, ref: str, B: int = 2000, seed: int = 1) -> pd.DataFrame:
    """Diferença de perda (modelo − referência) por bootstrap de FAMÍLIAS; IC percentil 95 %; Holm entre os modelos comparados à referência."""
    L = family_losses(O, kind)
    if ref not in L:
        return pd.DataFrame()
    rng = np.random.default_rng(seed)
    G = len(L)
    idx = rng.integers(0, G, (B, G))
    rows = []
    for c in L.columns:
        if c == ref:
            continue
        d = (L[c] - L[ref]).dropna()
        if len(d) < 5:
            continue
        v = d.to_numpy()
        bs = v[rng.integers(0, len(v), (B, len(v)))].mean(1)
        p2 = float(2 * min((bs <= 0).mean(), (bs >= 0).mean()))
        sdv = v.std(ddof=1)
        rows.append({"referencia": ref, "modelo": c, "dif_media": float(v.mean()), "ic95_lo": float(np.quantile(bs, 0.025)), "ic95_hi": float(np.quantile(bs, 0.975)), "p_boot": max(p2, 1 / B),
                     "d_cohen_pareado": float(v.mean() / sdv) if sdv > 0 else np.nan, "G": len(v)})
    R = pd.DataFrame(rows)
    if len(R):
        order = R.p_boot.sort_values().index
        m = len(R)
        adj, run = {}, 0.0
        for i, ix in enumerate(order):
            run = max(run, min(1.0, (m - i) * R.loc[ix, "p_boot"]))
            adj[ix] = run
        R["p_holm"] = pd.Series(adj)
    return R

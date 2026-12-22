"""Potência e erro tipo I do IUT (C1 ∧ C2 ∧ C3) com resposta BINÁRIA pareada (offline, sem LLM).

Gerador: família g tem q0_g ~ Beta (média p0, correlação intraclasse ρ); cada caso i: Y0 ~ Bernoulli(q0_g); o braço candidato cruza o par:
P(Y1=1|Y0=0) = c e P(Y1=0|Y0=1) = a_g, com a_g = a·exp(τ z_g − τ²/2) (z_g ~ N(0,1); heterogeneidade de efeito entre famílias).
Com c fixo, a é resolvido para que o Δ médio verdadeiro seja o do cenário (a ≥ 0 e a ≤ 1 verificados; viabilidade da conjunta checada).
Economia por família ~ N(s, σ_s²) (C3). Testes t unilaterais (α = 0,05) sobre médias familiares: C1 p̄1 > 0,65; C2 d̄ > −0,05; C3 s̄ > 0,20.
Erro Monte Carlo: intervalo de Wilson; G exato por busca binária com simulação em cada G testado (não interpolação).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass
class Calib:
    p0: float = 0.792
    rho: float = 0.4
    c: float = 0.133
    tau: float = 0.5
    s_mean: float = 0.59
    s_sd: float = 0.05


_GH_X, _GH_W = np.polynomial.hermite_e.hermegauss(80)


def mean_clipped(a: float, tau: float) -> float:
    """E[min(a·exp(τz − τ²/2), 1)], z ~ N(0,1), por quadratura de Gauss–Hermite (o truncamento em 1 enviesa a média se não for corrigido)."""
    return float((np.minimum(a * np.exp(tau * _GH_X - tau ** 2 / 2), 1.0) * _GH_W).sum() / _GH_W.sum())


def calibrate_a(a_target: float, tau: float) -> float:
    """a tal que E[a_g truncado] = a_target (bisseção)."""
    if tau == 0:
        return a_target
    lo, hi = a_target, 1.0
    while mean_clipped(hi, tau) < a_target and hi < 1e4:
        hi *= 2
    for _ in range(80):
        mid = (lo + hi) / 2
        if mean_clipped(mid, tau) < a_target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def solve_a(cal: Calib, delta: float) -> float:
    """Δ = −p0·a + (1−p0)·c  (marginal) ⇒ a = ((1−p0)c − Δ)/p0."""
    a = ((1 - cal.p0) * cal.c - delta) / cal.p0
    if not 0 <= a <= 1:
        raise ValueError(f"Δ = {delta} inviável com c = {cal.c}, p0 = {cal.p0} (a = {a:.3f})")
    return a


def simulate_dataset(rng, S: int, G: int, m: int, cal: Calib, delta: float, s_mean: float | None = None, p1_override: float | None = None):
    p0, rho = cal.p0, cal.rho
    k = (1 - rho) / rho
    q0 = rng.beta(p0 * k, (1 - p0) * k, (S, G))
    if p1_override is not None:    # fronteira de C1: ajusta a para p̄1 = p1_override (c fixo)
        a = calibrate_a(((1 - p0) * cal.c - (p1_override - p0)) / p0, cal.tau)
    else:
        a = calibrate_a(solve_a(cal, delta), cal.tau)
    z = rng.standard_normal((S, G))
    ag = np.clip(a * np.exp(cal.tau * z - cal.tau ** 2 / 2), 0, 1)
    y0 = rng.random((S, G, m)) < q0[..., None]
    u = rng.random((S, G, m))
    y1 = np.where(y0, u >= ag[..., None], u < cal.c)
    s = rng.normal(cal.s_mean if s_mean is None else s_mean, cal.s_sd, (S, G))
    return y0, y1, s


def tests(y0, y1, s, alpha: float = 0.05):
    S, G, m = y1.shape
    crit = stats.t.ppf(1 - alpha, G - 1)
    p1 = y1.mean(2)
    d = p1 - y0.mean(2)
    t = lambda x, mu: (x.mean(1) - mu) / (x.std(1, ddof=1) / np.sqrt(G) + 1e-12)  # noqa: E731
    c1, c2, c3 = t(p1, 0.65) > crit, t(d, -0.05) > crit, t(s, 0.20) > crit
    return c1, c2, c3


def wilson(k: int, n: int, z: float = 1.96):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return float(c - h), float(c + h)


def power_at(G: int, m: int, delta: float, cal: Calib, S: int, seed: int, **kw) -> dict:
    rng = np.random.default_rng(seed)
    acc = np.zeros(4, int)
    done, chunk = 0, max(50, int(4e6 // (G * m)))
    while done < S:
        n = min(chunk, S - done)
        y0, y1, s = simulate_dataset(rng, n, G, m, cal, delta, **kw)
        c1, c2, c3 = tests(y0, y1, s)
        acc += [c1.sum(), c2.sum(), c3.sum(), (c1 & c2 & c3).sum()]
        done += n
    lo, hi = wilson(int(acc[3]), S)
    return {"G": G, "m": m, "delta": delta, "S": S, "poder_C1": acc[0] / S, "poder_C2": acc[1] / S, "poder_C3": acc[2] / S, "poder_IUT": acc[3] / S,
            "IUT_ic95_lo": lo, "IUT_ic95_hi": hi, "erro_MC": float(np.sqrt(acc[3] / S * (1 - acc[3] / S) / S))}


def required_G(m: int, delta: float, cal: Calib, target: float = 0.80, S: int = 3000, seed: int = 1, g_max: int = 3000, **kw) -> dict:
    """Menor G inteiro com poder_IUT ≥ target por simulação direta em cada G testado (busca exponencial + binária) e confirmação com S × 3."""
    lo, hi = 10, 20
    while hi <= g_max and power_at(hi, m, delta, cal, S, seed, **kw)["poder_IUT"] < target:
        lo, hi = hi, hi * 2
    if hi > g_max:
        return {"m": m, "delta": delta, "G_necessario": None, "nota": f"> {g_max}"}
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if power_at(mid, m, delta, cal, S, seed, **kw)["poder_IUT"] >= target:
            hi = mid
        else:
            lo = mid
    conf = power_at(hi, m, delta, cal, S * 3, seed + 1, **kw)
    return {"m": m, "delta": delta, "G_necessario": hi, "confirmacao": conf, "nota": "simulação direta; busca binária com ruído MC (±1–3 famílias)"}

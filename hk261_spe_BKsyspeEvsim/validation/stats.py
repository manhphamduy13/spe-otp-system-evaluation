# Công cụ thống kê cho kiểm chứng (design D2)
import math

import numpy as np
from scipy import stats as sps


CONF = 0.95         
N_REPS = 10          
REL_HALF_MAX = 0.05  
N_RERUN = 30       
TOL = 1e-9          


def mean_ci(xs, conf=CONF):
   
    x = np.asarray(xs, dtype=float)
    n = len(x)
    if n < 2:
        raise ValueError("cần ít nhất 2 lần lặp")
    m = x.mean()
    s = x.std(ddof=1)
    half = sps.t.ppf((1 + conf) / 2, n - 1) * s / math.sqrt(n)
    return m, half, m - half, m + half


def rel_half(xs):
    m, half, _, _ = mean_ci(xs)
    return half / abs(m) if m != 0 else float("inf")


def need_more_reps(xs):
    return rel_half(xs) > REL_HALF_MAX


def diff_ci(xs, ys, conf=CONF): 
    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    n1, n2 = len(x), len(y)
    v1, v2 = x.var(ddof=1) / n1, y.var(ddof=1) / n2
    d = y.mean() - x.mean()
    se = math.sqrt(v1 + v2)
    if se == 0:
        return d, 0.0, d, d
    df = (v1 + v2) ** 2 / (v1**2 / (n1 - 1) + v2**2 / (n2 - 1))
    half = sps.t.ppf((1 + conf) / 2, df) * se
    return d, half, d - half, d + half


def decreases(xs, ys):
    _, _, _, hi = diff_ci(xs, ys)
    return hi < 0


def rel_err(sim, ana):
    return abs(sim - ana) / abs(ana) if ana != 0 else float("inf")


def covers(ana, xs):
    _, _, lo, hi = mean_ci(xs)
    return lo <= ana <= hi


def same(a, b, tol=TOL):
    if isinstance(a, int) and isinstance(b, int):
        return a == b
    return abs(a - b) < tol


def lp_seed(run_seed, lp_id):
    return run_seed * 1000 + lp_id


def run_reps(fn, n=N_REPS):
    return [fn(seed) for seed in range(1, n + 1)]


def welch(series, w):
    m = min(len(s) for s in series)
    avg = np.mean([s[:m] for s in series], axis=0)
    out = []
    for i in range(m - w):
        if i < w:
            out.append(avg[: 2 * i + 1].mean())
        else:
            out.append(avg[i - w : i + w + 1].mean())
    return np.array(out)

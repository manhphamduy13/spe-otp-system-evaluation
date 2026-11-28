# Công cụ thống kê cho kiểm chứng (design D2)
import math

import numpy as np
from scipy import stats as sps


CONF = 0.95         
N_REPS = 20          # fixed number of independent replications (seeds 1..N_REPS)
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


def unpaired_diff_ci(xs, ys, conf=CONF):
    """CI of mean(ys) - mean(xs) for unpaired observations (Jain 13.4.2):
    independent samples, effective number of degrees of freedom."""
    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    n1, n2 = len(x), len(y)
    v1, v2 = x.var(ddof=1) / n1, y.var(ddof=1) / n2
    d = y.mean() - x.mean()
    se = math.sqrt(v1 + v2)
    if se == 0:
        return d, 0.0, d, d
    df = (v1 + v2) ** 2 / (v1**2 / (n1 + 1) + v2**2 / (n2 + 1)) - 2
    half = sps.t.ppf((1 + conf) / 2, df) * se
    return d, half, d - half, d + half


def paired_diff_ci(xs, ys, conf=CONF):
    """CI of mean(ys - xs) for paired observations (Jain 13.4.1):
    xs[i] and ys[i] come from the same seed, so the differences are analysed as one sample."""
    d = np.asarray(ys, dtype=float) - np.asarray(xs, dtype=float)
    return mean_ci(d, conf)


def diff_ci_by_seed(rx, ry, metric, conf=CONF):
    """Paired CI over the seeds both samples share; unpaired CI if they share fewer than 2 seeds.
    Returns (d, half, lo, hi, n, kind)."""
    sx = {r["seed"]: r[metric] for r in rx}
    sy = {r["seed"]: r[metric] for r in ry}
    common = sorted(set(sx) & set(sy))
    if len(common) >= 2:
        d, half, lo, hi = paired_diff_ci([sx[k] for k in common], [sy[k] for k in common], conf)
        return d, half, lo, hi, len(common), "paired"
    d, half, lo, hi = unpaired_diff_ci(list(sx.values()), list(sy.values()), conf)
    return d, half, lo, hi, min(len(sx), len(sy)), "unpaired"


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


def moving_average_replications(series, k):
    """Moving average of independent replications (Jain 25.3.5).

    series: m replications, each a list of observations per time bin.
    Step 1: average the replications bin by bin.
    Step 2: smooth with a window of 2k + 1 bins (shorter, symmetric window near the start).
    """
    m = min(len(s) for s in series)
    avg = np.mean([s[:m] for s in series], axis=0)
    out = []
    for i in range(m - k):
        if i < k:
            out.append(avg[: 2 * i + 1].mean())
        else:
            out.append(avg[i - k : i + k + 1].mean())
    return np.array(out)

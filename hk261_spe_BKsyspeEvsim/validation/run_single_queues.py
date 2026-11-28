import csv
import os

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from validation import analytic as A
from validation import stats as S
from validation.single_queue import run_once

WARMUP = 50.0
T = 2000.0
END = WARMUP + T
LITTLE_TOL = 0.001
OUT = "results/validation"

CFGS = [
    ("M/M/1", 8, 10, 1, None, A.mm1(8, 10)),
    ("M/M/1/K", 8, 10, 1, 5, A.mm1k(8, 10, 5)),
    ("M/M/1/K rho=1", 10, 10, 1, 5, A.mm1k(10, 10, 5)),
    ("M/M/c", 24, 10, 3, None, A.mmc(24, 10, 3)),
    ("M/M/c/K", 30, 10, 3, 6, A.mmck(30, 10, 3, 6)),
    ("M/M/n/n", 20, 10, 3, 3, A.erlang_b(20, 10, 3)),
    ("M/M/inf", 20, 10, None, None, A.mminf(20, 10)),
]
METRICS = ("Ploss", "L", "W", "U")


def binned(n_log, end, dt=1.0):
    nb = int(end / dt)
    out = np.zeros(nb)
    prev_t, prev_n = 0.0, 0
    for t, n in n_log + [(end, None)]:
        a = prev_t
        while a < t:
            b = min(t, (int(a / dt) + 1) * dt)
            i = int(a / dt)
            if i < nb:
                out[i] += prev_n * (b - a)
            a = b
        prev_t = t
        if n is not None:
            prev_n = n
    return out / dt


def welch_plot(n_pilot=20, end=300.0, w=10):
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    for name, lam, mu, c, k, th in (CFGS[0], CFGS[3]):
        ser = []
        for s in range(1, n_pilot + 1):
            r = run_once(lam, mu, c, k, seed=s, warmup=0.0, end=end, keep_n=True)
            ser.append(binned(r["n_log"], end))
        ax.plot(S.moving_average_replications(ser, w), label="%s (L lý thuyết = %.2f)" % (name, th["L"]))
        ax.axhline(th["L"], ls=":", color="gray")
    ax.axvline(WARMUP, color="red", lw=1, label="warmup = %g s" % WARMUP)
    ax.set_xlabel("t (s)")
    ax.set_ylabel("số khách trung bình\n(trung bình trượt, k = %d)" % w)
    ax.set_xlim(0, 150)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=1, fontsize=8, frameon=False)
    fig.tight_layout()
    path = os.path.join(OUT, "welch_single.png")
    fig.savefig(path, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print("Saved", path)


def reps(cfg, n, start=1):
    name, lam, mu, c, k, th = cfg
    return [run_once(lam, mu, c, k, seed=s, warmup=WARMUP, end=END) for s in range(start, start + n)]


def check(cfg):
    name, lam, mu, c, k, th = cfg
    keys = [m for m in METRICS if m in th]

    # fixed number of independent replications, seeds 1..N_REPS
    n = S.N_REPS
    rs = reps(cfg, n)

    rows = []
    for m in keys:
        xs = [r[m] for r in rs]
        mean, half, lo, hi = S.mean_ci(xs)
        rows.append([name, m, th[m], mean, lo, hi, S.rel_err(mean, th[m]),
                     S.covers(th[m], xs), n])

    d = [r["L"] - r["lam_eff"] * r["W"] for r in rs]
    mean, half, lo, hi = S.mean_ci(d)
    rows.append([name, "L - lam_eff*W", 0.0, mean, lo, hi, little_rel(rs),
                 little_ok(rs), n])
    return rows


def little_rel(rs):
    d = np.mean([r["L"] - r["lam_eff"] * r["W"] for r in rs])
    return abs(d) / np.mean([r["L"] for r in rs])


def little_ok(rs):
    return little_rel(rs) < LITTLE_TOL


HEAD = ["hang_doi", "chi_so", "ly_thuyet", "mo_phong", "ci_duoi", "ci_tren",
        "sai_so_tuong_doi", "khop", "n"]


def write_md(rows, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write("| Hàng đợi | Chỉ số | Lý thuyết | Mô phỏng | CI 95% | Sai số tương đối | Khớp | n |\n")
        f.write("|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            err = "%.3f%%" % (100 * r[6])
            f.write("| %s | %s | %.4f | %.4f | [%.4f; %.4f] | %s | %s | %d |\n" % (
                r[0], r[1], r[2], r[3], r[4], r[5], err,
                "có" if r[7] else "**không**", r[8]))


def main():
    os.makedirs(OUT, exist_ok=True)
    welch_plot()
    rows = []
    for cfg in CFGS:
        print("running", cfg[0])
        rows += check(cfg)
    with open(os.path.join(OUT, "single_queues.csv"), "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(HEAD)
        wr.writerows(rows)
    write_md(rows, os.path.join(OUT, "single_queues.md"))
    bad = [r for r in rows if not r[7]]
    print("comparisons:", len(rows), "- mismatches:", len(bad))
    for r in bad:
        print("  ", r[0], r[1])


if __name__ == "__main__":
    main()

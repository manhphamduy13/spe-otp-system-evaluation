import csv
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from validation import analytic as A
from validation import stats as S
from validation import network_adapter as N

WARMUP = 50.0
T = 2000.0
END = WARMUP + T
LITTLE_TOL = 0.001
OUT = "results/validation"


def cfg_of(lam, k1=15, c4=6):
    c = dict(A.BASE)
    c.update(lam=lam, k1=k1, c4=c4)
    return c


GROUP1 = [("lam=%d" % l, cfg_of(l)) for l in (40, 60, 80, 100, 120)]
GROUP2 = [("lam=150 c4=8 K1=5", cfg_of(150, k1=5, c4=8)),
          ("lam=150 c4=8 K1=15", cfg_of(150, k1=15, c4=8))]
TN1_TTL = [("lam=%d" % l, cfg_of(l)) for l in (40, 60, 80, 100, 120, 140, 160)]


def one(args):
    cfg, seed, use_ttl, memoryless = args
    res = N.run(cfg, seed, WARMUP, END, use_ttl=use_ttl, memoryless=memoryless)
    m = N.metrics(res, cfg)
    m["Psucc"] = N.finished_rates(res)["Psucc"]
    m["n_arr"] = res["n_arr"]
    m["n_rej"] = res["n_rej"]
    m["seed"] = seed
    return m


def reps(cfg, seeds, use_ttl, memoryless):
    with ProcessPoolExecutor() as ex:
        return list(ex.map(one, [(cfg, s, use_ttl, memoryless) for s in seeds]))


def run_fixed(cfg, use_ttl, memoryless):
    # fixed number of independent replications, seeds 1..N_REPS, decided before the runs
    return reps(cfg, range(1, S.N_REPS + 1), use_ttl, memoryless)


def theory(cfg):
    a = A.network(cfg)
    a = dict(a)
    a["W4"] = a["W4"] / (1 - cfg["q"])
    return a


RARE = 0.01

def rare_count(rs, p_th):
    """Ploss < 1%: the t-based CI degenerates (many runs have 0 rejections) and the normal
    approximation for proportions needs n*p >= 10 (Jain 13.8). Only the observed total number
    of rejections and the expected number are reported, as an expert-intuition check."""
    k = sum(r["n_rej"] for r in rs)
    mu = sum(r["n_arr"] for r in rs) * p_th
    return k, mu


def little_rel(rs, i):
    d = np.mean([r["L%d" % i] - r["lam%d" % i] * r["W%d" % i] for r in rs])
    return abs(d) / np.mean([r["L%d" % i] for r in rs])


def xeff_diff(rs, cfg):
    return [r["Xeff"] - cfg["lam"] * r["Psucc"] for r in rs]


def row(part, name, metric, th, xs, n):
    mean, half, lo, hi = S.mean_ci(xs)
    ok = bool(S.covers(th, xs)) if th is not None else None
    err = S.rel_err(mean, th) if th else None
    return [part, name, metric, th, mean, lo, hi, err, ok, n]


def part_a(name, cfg, full):
    th = theory(cfg)
    rare = th["Ploss"] < RARE
    keys = ["W1", "U1", "U2", "U3", "U4"]
    if not rare:
        keys = ["Ploss"] + keys
    if full:
        keys += ["W2", "W3", "W4", "ET"]

    rs = run_fixed(cfg, use_ttl=False, memoryless=True)
    n = len(rs)
    rows = [row("A", name, m, th[m], [r[m] for r in rs], n) for m in keys]
    if rare:
        k, mu = rare_count(rs, th["Ploss"])
        rows.insert(0, ["A", name, "so tu choi (Ploss nho)", mu, k, None, None, None, None, n])
    for i in (1, 2, 3, 4):
        rel = little_rel(rs, i)
        rows.append(["A", name, "Little T%d" % i, 0.0, rel, None, None, rel, bool(rel < LITTLE_TOL), n])
    rows.append(row("A", name, "Xeff - lam*Psucc", 0.0, xeff_diff(rs, cfg), n))
    return rows, rs


def part_b(name, cfg):
    keys = ["U1", "U2", "U3", "U4", "ET"]
    th = theory(cfg)
    rs = run_fixed(cfg, use_ttl=False, memoryless=False)
    n = len(rs)
    rows = [row("B", name, m, th[m], [r[m] for r in rs], n) for m in keys[:4]]
    # E[Tresp] with real routing: no pass/fail, only the relative deviation from the Jackson formula
    r_et = row("B", name, "ET", th["ET"], [r["ET"] for r in rs], n)
    r_et[8] = None
    rows.append(r_et)
    return rows, rs


def monotone_rows(part, metric, runs):
    # runs: list of (name, results) ordered by increasing lambda
    rows = []
    # neighbouring loads share seeds 1..n, so the samples are paired by seed (Jain 13.4.1)
    for (n1, r1), (n2, r2) in zip(runs, runs[1:]):
        d, half, lo, hi, n, kind = S.diff_ci_by_seed(r1, r2, metric)
        rows.append([part, "%s -> %s (%s)" % (n1, n2, kind), "%s tang/khong giam" % metric, None, d, lo, hi,
                     None, not bool(hi < 0), n])
    return rows


def xeff_rows(all_runs):
    bad = sum(1 for _, rs in all_runs for r in rs if r["Xeff"] > r["lam"])
    total = sum(len(rs) for _, rs in all_runs)
    return [["C(a)", "moi lan chay", "Xeff <= lam_hat", None, bad, None, None, None, bad == 0, total]]


HEAD = ["phan", "cau_hinh", "chi_so", "ly_thuyet", "mo_phong", "ci_duoi", "ci_tren",
        "sai_so_tuong_doi", "khop", "n"]


def fmt(x, p="%.5g"):
    return "—" if x is None else p % x


def write_md(rows, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write("| Phần | Cấu hình | Chỉ số | Lý thuyết | Mô phỏng | CI 95% | Sai số tương đối | Khớp | n |\n")
        f.write("|---|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            ci = "—" if r[5] is None else "[%.5g; %.5g]" % (r[5], r[6])
            err = "—" if r[7] is None else "%.3f%%" % (100 * r[7])
            ok = "—" if r[8] is None else ("có" if r[8] else "**không**")
            f.write("| %s | %s | %s | %s | %s | %s | %s | %s | %d |\n" % (
                r[0], r[1], r[2], fmt(r[3]), fmt(r[4]), ci, err, ok, r[9]))


def main():
    os.makedirs(OUT, exist_ok=True)
    rows, all_runs = [], []

    for group, full in ((GROUP1, True), (GROUP2, False)):
        for name, cfg in group:
            print("A", name)
            rw, rs = part_a(name, cfg, full)
            rows += rw
            all_runs.append((name, rs))

    b_runs = []
    for name, cfg in GROUP1:
        print("B", name)
        rw, rs = part_b(name, cfg)
        rows += rw
        b_runs.append((name, rs))
        all_runs.append((name, rs))

    c_runs = []
    for name, cfg in TN1_TTL:
        print("C ttl", name)
        rs = run_fixed(cfg, use_ttl=True, memoryless=False)
        c_runs.append((name, rs))
        all_runs.append((name, rs))

    rows += xeff_rows(all_runs)
    rows += monotone_rows("C(b)", "ET", b_runs)
    rows += monotone_rows("C(c)", "Pexp", c_runs)

    with open(os.path.join(OUT, "network_checks.csv"), "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(HEAD)
        wr.writerows(rows)
    write_md(rows, os.path.join(OUT, "network_checks.md"))
    bad = [r for r in rows if r[8] is not None and not r[8]]
    print("comparisons:", len(rows), "- failed:", len(bad))
    for r in bad:
        print("  ", r[0], r[1], r[2])


if __name__ == "__main__":
    main()

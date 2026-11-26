import csv
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.stats import poisson

from validation import analytic as A
from validation import stats as S
from validation import network_adapter as N

WARMUP = 50.0
T = 2000.0
END = WARMUP + T
N_MAX = 40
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
    return m


def reps(cfg, seeds, use_ttl, memoryless):
    with ProcessPoolExecutor() as ex:
        return list(ex.map(one, [(cfg, s, use_ttl, memoryless) for s in seeds]))


def run_until(cfg, keys, use_ttl, memoryless):
    # bắt đầu 10 lần, nửa độ rộng > 5% ở chỉ số nào thì chạy thêm seed n+1..n+10, tối đa 40
    n = S.N_REPS
    rs = reps(cfg, range(1, n + 1), use_ttl, memoryless)
    while n < N_MAX and any(S.need_more_reps([r[m] for r in rs]) for m in keys):
        rs += reps(cfg, range(n + 1, n + 11), use_ttl, memoryless)
        n += 10
    return rs


def theory(cfg):
    a = A.network(cfg)
    a = dict(a)
    a["W4"] = a["W4"] / (1 - cfg["q"])
    return a


RARE = 0.01

    # Ploss lý thuyết < 1%: CI của n lần chạy suy biến nên so số đếm.
    # Tổng số từ chối K so với Poisson trung bình mu = (tổng số đến) * Ploss lý thuyết, hai phía 95%
def rare_count(rs, p_th):

    k = sum(r["n_rej"] for r in rs)
    mu = sum(r["n_arr"] for r in rs) * p_th
    ok = bool(poisson.cdf(k, mu) > 0.025 and poisson.sf(k - 1, mu) > 0.025)
    return k, mu, ok


def little_rel(rs, i):
    d = np.mean([r["L%d" % i] - r["lam%d" % i] * r["W%d" % i] for r in rs])
    return abs(d) / np.mean([r["L%d" % i] for r in rs])


def xeff_diff(rs, cfg):
    return [r["Xeff"] - cfg["lam"] * r["Psucc"] for r in rs]


def row(part, name, metric, th, xs, n, rerun):
    mean, half, lo, hi = S.mean_ci(xs)
    ok = bool(S.covers(th, xs)) if th is not None else None
    err = S.rel_err(mean, th) if th else None
    return [part, name, metric, th, mean, lo, hi, err, ok, n, rerun]


def part_a(name, cfg, full):
    th = theory(cfg)
    rare = th["Ploss"] < RARE
    keys = ["W1", "U1", "U2", "U3", "U4"]
    if not rare:
        keys = ["Ploss"] + keys
    if full:
        keys += ["W2", "W3", "W4", "ET"]

    def all_ok(rs):
        return (all(S.covers(th[m], [r[m] for r in rs]) for m in keys)
                and (not rare or rare_count(rs, th["Ploss"])[2])
                and all(little_rel(rs, i) < LITTLE_TOL for i in (1, 2, 3, 4))
                and S.covers(0.0, xeff_diff(rs, cfg)))

    rs = run_until(cfg, keys, use_ttl=False, memoryless=True)
    rerun = False
    if not all_ok(rs):
        # D2.7: trượt thì chạy lại với n = 30 trước khi kết luận
        rerun = True
        rs = reps(cfg, range(1, max(len(rs), S.N_RERUN) + 1), False, True)
    n = len(rs)
    rows = [row("A", name, m, th[m], [r[m] for r in rs], n, rerun) for m in keys]
    if rare:
        k, mu, ok = rare_count(rs, th["Ploss"])
        rows.insert(0, ["A", name, "so tu choi (Ploss nho)", mu, k, poisson.ppf(0.025, mu), poisson.ppf(0.975, mu),
                        None, ok, n, rerun])
    for i in (1, 2, 3, 4):
        rel = little_rel(rs, i)
        rows.append(["A", name, "Little T%d" % i, 0.0, rel, None, None, rel, bool(rel < LITTLE_TOL), n, rerun])
    rows.append(row("A", name, "Xeff - lam*Psucc", 0.0, xeff_diff(rs, cfg), n, rerun))
    return rows, rs


def part_b(name, cfg):
    keys = ["U1", "U2", "U3", "U4", "ET"]
    th = theory(cfg)
    rs = run_until(cfg, keys, use_ttl=False, memoryless=False)
    rerun = False
    if not all(S.covers(th[m], [r[m] for r in rs]) for m in keys[:4]):
        rerun = True
        rs = reps(cfg, range(1, max(len(rs), S.N_RERUN) + 1), False, False)
    n = len(rs)
    rows = [row("B", name, m, th[m], [r[m] for r in rs], n, rerun) for m in keys[:4]]
    # E[Tresp] với định tuyến thật: không có ngưỡng, chỉ ghi sai số tương đối so với công thức Jackson
    r_et = row("B", name, "ET", th["ET"], [r["ET"] for r in rs], n, rerun)
    r_et[8] = None
    rows.append(r_et)
    return rows, rs


def monotone_rows(part, metric, runs):
    # runs: list (tên, list kết quả) theo λ tăng dần
    rows = []
    for (n1, r1), (n2, r2) in zip(runs, runs[1:]):
        xs, ys = [r[metric] for r in r1], [r[metric] for r in r2]
        d, half, lo, hi = S.diff_ci(xs, ys)
        rows.append([part, "%s -> %s" % (n1, n2), "%s tang/khong giam" % metric, None, d, lo, hi,
                     None, not bool(S.decreases(xs, ys)), min(len(xs), len(ys)), False])
    return rows


def xeff_rows(all_runs):
    bad = sum(1 for _, rs in all_runs for r in rs if r["Xeff"] > r["lam"])
    total = sum(len(rs) for _, rs in all_runs)
    return [["C(a)", "moi lan chay", "Xeff <= lam_hat", None, bad, None, None, None, bad == 0, total, False]]


HEAD = ["phan", "cau_hinh", "chi_so", "ly_thuyet", "mo_phong", "ci_duoi", "ci_tren",
        "sai_so_tuong_doi", "khop", "n", "chay_lai"]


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
            f.write("| %s | %s | %s | %s | %s | %s | %s | %s | %d%s |\n" % (
                r[0], r[1], r[2], fmt(r[3]), fmt(r[4]), ci, err, ok, r[9], " (chạy lại)" if r[10] else ""))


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
        rs = run_until(cfg, ["Pexp"], use_ttl=True, memoryless=False)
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
    print("so phep so:", len(rows), "- khong dat:", len(bad))
    for r in bad:
        print("  ", r[0], r[1], r[2])


if __name__ == "__main__":
    main()

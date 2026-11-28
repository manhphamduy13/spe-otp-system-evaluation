import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import math
import os

from apps.otp_notification_simulation import NetworkConfig, run_network


def run_simulation(**cfg):
    net_cfg = NetworkConfig(
        lam=cfg["lam"],
        p=cfg["p"],
        q=cfg["q"],
        tau_dl=cfg["tau_dl"] / 1000.0,
        k1=int(cfg["K1"]),
        mu1=cfg["mu1"],
        c2=int(cfg["c2"]),
        mu2=cfg["mu2"],
        c3=int(cfg["c3"]),
        mu3=cfg["mu3"],
        c4=int(cfg["c4"]),
        mu4=cfg["mu4"],
        warmup=cfg["warmup_time"],
        end=cfg["sim_time"],
        seed=int(cfg.get("seed", 202601)),
    )
    res = run_network(net_cfg)
    tresp = res["Tresp"]
    return {
        "X_eff": res["Xeff"],
        "P_succ": res["Psucc"],
        "P_loss": res["Ploss"],
        "P_exp": res["Pexp"],
        "T_resp_mean": tresp["mean"] * 1000.0,
        "T_resp_std": tresp["std"] * 1000.0,
        "T_resp_p95": tresp["p95"] * 1000.0,
        "U1": res["U1"],
        "U2": res["U2"],
        "U3": res["U3"],
        "U4": res["U4"],
    }


BASE_CONFIG = {
    "lam": 80.0,
    "p": 0.40,
    "q": 0.15,
    "tau_dl": 300.0,
    "K1": 15,
    "mu1": 180.0,
    "c2": 2,
    "mu2": 125.0,
    "c3": 4,
    "mu3": 30.0,
    "c4": 6,
    "mu4": 25.0,
    # warmup = 50 s follows the Welch plots used for validation (report section 1.5);
    # the measurement window is sim_time - warmup_time = 200 s per replication
    "sim_time": 250.0,
    "warmup_time": 50.0,
}

METRICS = [
    "X_eff",
    "P_succ",
    "P_loss",
    "P_exp",
    "T_resp_mean",
    "T_resp_std",
    "T_resp_p95",
    "U1",
    "U2",
    "U3",
    "U4",
]

T_TABLE_95 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
    6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
    11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131,
    16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086,
    21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060,
    26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042,
    31: 2.040, 32: 2.037, 33: 2.035, 34: 2.032, 35: 2.030,
    36: 2.028, 37: 2.026, 38: 2.024, 39: 2.023, 40: 2.021,
    41: 2.020, 42: 2.018, 43: 2.017, 44: 2.015, 45: 2.014,
    46: 2.013, 47: 2.012, 48: 2.011, 49: 2.010, 50: 2.009,
    51: 2.008, 52: 2.007, 53: 2.006, 54: 2.005, 55: 2.004,
    56: 2.003, 57: 2.002, 58: 2.002, 59: 2.001, 60: 2.000,
}


def mean_ci95(values):
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    m = sum(values) / n
    if n == 1:
        return m, 0.0
    var = sum((x - m) ** 2 for x in values) / (n - 1)
    t_val = T_TABLE_95.get(n - 1, 1.96)
    return m, t_val * math.sqrt(var) / math.sqrt(n)


def _run_single_rep(task):
    sim_fn, run_cfg = task
    return sim_fn(**run_cfg)


def _run_batch(sim_fn, cfg, n_reps, start_seed, workers=1):
    tasks = []
    for r in range(n_reps):
        run_cfg = dict(cfg)
        run_cfg["seed"] = start_seed + r
        tasks.append((sim_fn, run_cfg))
    if workers > 1 and n_reps > 1:
        with ProcessPoolExecutor(max_workers=min(workers, n_reps)) as pool:
            return list(pool.map(_run_single_rep, tasks))
    return [_run_single_rep(t) for t in tasks]


def _summarize_runs(raw_runs):
    summary = {}
    for m in METRICS:
        mean_val, ci_val = mean_ci95([run[m] for run in raw_runs])
        summary[f"{m}_mean"] = round(mean_val, 6)
        summary[f"{m}_ci95"] = round(ci_val, 6)
    summary["reps"] = len(raw_runs)
    return summary


def run_replications(sim_fn, cfg, reps, base_seed, workers=1):
    """Fixed number of independent replications with seeds base_seed .. base_seed + reps - 1."""
    raw_runs = _run_batch(sim_fn, cfg, reps, base_seed, workers)
    return _summarize_runs(raw_runs), raw_runs


def make_row(exp_name, vary_param, vary_val, cfg, summary):
    row = {
        "experiment": exp_name,
        "varied_param": vary_param,
        "varied_value": vary_val,
        "lam": cfg["lam"],
        "c4": cfg["c4"],
        "p": cfg["p"],
        "q": cfg["q"],
        "tau_dl": cfg["tau_dl"],
        "K1": cfg["K1"],
    }
    row.update(summary)
    return row


def compute_anova_2x2(cell_runs, metric, log=False):
    """2^2 r factorial analysis with the sign-table method.

    cell_runs[(i, j)] holds the replications of the cell with factor A (lambda) at level i
    and factor B (c4) at level j, level 0 = low, 1 = high. With log=True the analysis is done
    on ln(y). Returns (anova_row, residual_rows), or None when log is requested and some
    value is <= 0.
    """
    r = len(cell_runs[(0, 0)])
    y = {}
    for k, runs in cell_runs.items():
        vals = [run[metric] for run in runs]
        if log:
            if min(vals) <= 0.0:
                return None
            vals = [math.log(v) for v in vals]
        y[k] = vals
    m = {k: sum(v) / r for k, v in y.items()}

    # sign table: x_A = -1/+1 for lambda low/high, x_B = -1/+1 for c4 low/high
    def sgn(level):
        return 1.0 if level else -1.0

    q0 = sum(m.values()) / 4.0
    qA = sum(sgn(i) * m[(i, j)] for (i, j) in m) / 4.0
    qB = sum(sgn(j) * m[(i, j)] for (i, j) in m) / 4.0
    qAB = sum(sgn(i) * sgn(j) * m[(i, j)] for (i, j) in m) / 4.0

    transform = "log" if log else "none"
    resid_rows = []
    sse = 0.0
    for (i, j), vals in sorted(y.items()):
        for rep_idx, v in enumerate(vals):
            e = v - m[(i, j)]
            sse += e ** 2
            resid_rows.append({
                "metric": metric, "transform": transform, "cell_i": i, "cell_j": j,
                "rep": rep_idx, "fitted": round(m[(i, j)], 9), "residual": round(e, 9),
            })

    ssa = 4 * r * qA ** 2
    ssb = 4 * r * qB ** 2
    ssab = 4 * r * qAB ** 2
    sst = ssa + ssb + ssab + sse

    df_err = 4 * (r - 1)
    mse = sse / df_err if df_err > 0 else 0.0
    se = math.sqrt(mse)
    t_val = T_TABLE_95.get(df_err, 1.96)
    ci_q = t_val * se / math.sqrt(4 * r)

    # spread check: largest / smallest cell standard deviation. A large ratio that grows
    # with the cell mean suggests the log transform.
    def _sd(vals, mean_val):
        return math.sqrt(sum((v - mean_val) ** 2 for v in vals) / (r - 1)) if r > 1 else 0.0

    sds = [_sd(y[k], m[k]) for k in y]
    sd_ratio = (max(sds) / min(sds)) if min(sds) > 0 else float("inf")

    def pct(ss):
        return (ss / sst * 100.0) if sst > 0 else 0.0

    def f_stat(ss):
        return (ss / mse) if mse > 0 else 0.0

    def signif(q):
        return int(abs(q) > ci_q)

    row = {
        "metric": metric,
        "transform": transform,
        "r": r,
        "q0": round(q0, 6),
        "qA_lam": round(qA, 6),
        "qB_c4": round(qB, 6),
        "qAB_inter": round(qAB, 6),
        "ci95_q": round(ci_q, 6),
        "se": round(se, 6),
        "sig_lam": signif(qA),
        "sig_c4": signif(qB),
        "sig_inter": signif(qAB),
        "SSA_lam": round(ssa, 6),
        "SSB_c4": round(ssb, 6),
        "SSAB_inter": round(ssab, 6),
        "SSE_error": round(sse, 6),
        "SST": round(sst, 6),
        "pct_lam": round(pct(ssa), 2),
        "pct_c4": round(pct(ssb), 2),
        "pct_inter": round(pct(ssab), 2),
        "pct_error": round(pct(sse), 2),
        "F_lam": round(f_stat(ssa), 3),
        "F_c4": round(f_stat(ssb), 3),
        "F_inter": round(f_stat(ssab), 3),
        "sd_ratio": round(sd_ratio, 3),
    }
    return row, resid_rows


PHASE1_LAM = (80.0, 140.0)
PHASE1_C4 = (7, 10)
ANOVA_METRICS = ("X_eff", "P_succ", "P_exp", "T_resp_mean")


def run_phase1_factorial(sim_fn, reps, base_seed, workers=1):
    print(f"Phase 1: 2^2 r factorial (lam={PHASE1_LAM}, c4={PHASE1_C4}, r={reps})")
    keys = [(i, j) for j in (0, 1) for i in (0, 1)]
    cfgs, cell_runs, summaries = {}, {}, {}
    for idx, (i, j) in enumerate(keys):
        cfg = dict(BASE_CONFIG)
        cfg["lam"] = PHASE1_LAM[i]
        cfg["c4"] = PHASE1_C4[j]
        cfgs[(i, j)] = cfg
        cell_runs[(i, j)] = _run_batch(sim_fn, cfg, reps, base_seed + idx * 1000, workers)
        summaries[(i, j)] = _summarize_runs(cell_runs[(i, j)])

    exp_rows = []
    for k in keys:
        lam, c4 = cfgs[k]["lam"], cfgs[k]["c4"]
        exp_rows.append(make_row("Phase1_factorial_2x2", f"lam={int(lam)}_c4={c4}",
                                 f"({int(lam)},{c4})", cfgs[k], summaries[k]))

    anova_rows, resid_rows = [], []
    for metric in ANOVA_METRICS:
        for log in (False, True):
            out = compute_anova_2x2(cell_runs, metric, log=log)
            if out is None:
                print(f"  skip log({metric}): some values <= 0")
                continue
            row, resid = out
            row["lam_levels"] = f"{int(PHASE1_LAM[0])}/{int(PHASE1_LAM[1])}"
            row["c4_levels"] = f"{PHASE1_C4[0]}/{PHASE1_C4[1]}"
            anova_rows.append(row)
            for e in resid:
                e["lam"] = PHASE1_LAM[e.pop("cell_i")]
                e["c4"] = PHASE1_C4[e.pop("cell_j")]
            resid_rows.extend(resid)
    return exp_rows, anova_rows, resid_rows


def run_phase2_grid(sim_fn, reps, base_seed, workers=1):
    print("Phase 2: grid sweep (lam=40..160, c4 in {4,6,8,10})")
    lams = [40.0, 60.0, 80.0, 100.0, 120.0, 140.0, 160.0]
    rows = []
    for c4 in (4, 6, 8, 10):
        for lam in lams:
            cfg = dict(BASE_CONFIG)
            cfg["lam"] = lam
            cfg["c4"] = c4
            summary, _ = run_replications(sim_fn, cfg, reps, base_seed, workers)
            rows.append(make_row("Phase2_grid", f"c4={c4}", lam, cfg, summary))
    return rows


def run_sensitivity(sim_fn, reps, base_seed, workers=1):
    print("Sensitivity: one-at-a-time sweeps (p, q, tau_dl, K1)")
    sweeps = [
        ("p", [0.2, 0.4, 0.6], 80.0, 6),
        ("q", [0.05, 0.15, 0.30], 80.0, 6),
        ("tau_dl", [150.0, 300.0, 600.0], 80.0, 6),
        ("K1", [5, 10, 15, 30], 140.0, 10),
    ]
    rows = []
    for param, values, lam_val, c4_val in sweeps:
        for val in values:
            cfg = dict(BASE_CONFIG)
            cfg["lam"] = lam_val
            cfg["c4"] = c4_val
            cfg[param] = val
            summary, _ = run_replications(sim_fn, cfg, reps, base_seed, workers)
            rows.append(make_row("Sensitivity", param, val, cfg, summary))
    return rows


def save_csv(path, rows):
    if not rows:
        return
    out_dir = os.path.dirname(path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved {len(rows)} rows -> {path}")


def main():
    parser = argparse.ArgumentParser(
        description="Run OTP notification simulation experiments"
    )
    parser.add_argument("--reps", type=int, default=10, help="fixed number of replications per configuration")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--exp", type=str, default="all")
    parser.add_argument("--out", type=str, default="results/experiments_data.csv")
    parser.add_argument("--anova-out", type=str, default="results/anova_results.csv")
    parser.add_argument("--resid-out", type=str, default="results/anova_residuals.csv")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    args = parser.parse_args()

    sim_fn = run_simulation
    all_rows = []
    anova_rows = []
    resid_rows = []
    choice = args.exp.lower()

    if choice in ("all", "1", "phase1"):
        rows_1, anova_rows, resid_rows = run_phase1_factorial(
            sim_fn, args.reps, args.seed, args.workers
        )
        all_rows.extend(rows_1)
    if choice in ("all", "2", "phase2"):
        all_rows.extend(
            run_phase2_grid(
                sim_fn, args.reps, args.seed, args.workers
            )
        )
    if choice in ("all", "3", "sensitivity", "sens"):
        all_rows.extend(
            run_sensitivity(
                sim_fn, args.reps, args.seed, args.workers
            )
        )

    save_csv(args.out, all_rows)
    if anova_rows:
        save_csv(args.anova_out, anova_rows)
        save_csv(args.resid_out, resid_rows)


if __name__ == "__main__":
    main()

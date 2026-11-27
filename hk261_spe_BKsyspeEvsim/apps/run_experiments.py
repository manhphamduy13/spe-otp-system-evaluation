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
    "sim_time": 100.0,
    "warmup_time": 10.0,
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
    1: 12.706,
    2: 4.303,
    3: 3.182,
    4: 2.776,
    5: 2.571,
    6: 2.447,
    7: 2.365,
    8: 2.306,
    9: 2.262,
    10: 2.228,
    11: 2.201,
    12: 2.179,
    13: 2.160,
    14: 2.145,
    15: 2.131,
    16: 2.120,
    17: 2.110,
    18: 2.101,
    19: 2.093,
    20: 2.086,
    21: 2.080,
    22: 2.074,
    23: 2.069,
    24: 2.064,
    25: 2.060,
    26: 2.056,
    27: 2.052,
    28: 2.048,
    29: 2.045,
    30: 2.042,
}


def mean_ci95(values):
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    m = sum(values) / n
    if n == 1:
        return m, 0.0
    var = sum((x - m) ** 2 for x in values) / (n - 1)
    sd = math.sqrt(var)
    t_val = T_TABLE_95.get(n - 1, 1.96)
    ci = t_val * sd / math.sqrt(n)
    return m, ci


def _run_single_rep(task):
    sim_fn, run_cfg = task
    return sim_fn(**run_cfg)


def run_replications(sim_fn, cfg, reps, base_seed, workers=1):
    tasks = []
    for r in range(reps):
        run_cfg = dict(cfg)
        run_cfg["seed"] = base_seed + r
        tasks.append((sim_fn, run_cfg))

    if workers > 1 and reps > 1:
        with ProcessPoolExecutor(max_workers=min(workers, reps)) as pool:
            raw_runs = list(pool.map(_run_single_rep, tasks))
    else:
        raw_runs = [_run_single_rep(t) for t in tasks]

    summary = {}
    for m in METRICS:
        vals = [run[m] for run in raw_runs]
        mean_val, ci_val = mean_ci95(vals)
        summary[f"{m}_mean"] = round(mean_val, 6)
        summary[f"{m}_ci95"] = round(ci_val, 6)
    return summary, raw_runs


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


def run_exp1(sim_fn, reps, base_seed, workers=1):
    print("Exp 1: Workload sweep (lambda = 40 - 160 req/s)")
    rows = []
    for lam in range(40, 161, 20):
        cfg = dict(BASE_CONFIG)
        cfg["lam"] = float(lam)
        summary, _ = run_replications(sim_fn, cfg, reps, base_seed, workers)
        rows.append(make_row("Exp1_workload_sweep", "lam", lam, cfg, summary))
    return rows


def run_exp2(sim_fn, reps, base_seed, workers=1):
    print("Exp 2: Delivery channel sizing (c4 = 4 - 8, lambda = 80, 100, 120)")
    rows = []
    for lam in [80.0, 100.0, 120.0]:
        for c4 in [4, 5, 6, 7, 8]:
            cfg = dict(BASE_CONFIG)
            cfg["lam"] = lam
            cfg["c4"] = c4
            summary, _ = run_replications(sim_fn, cfg, reps, base_seed, workers)
            rows.append(
                make_row("Exp2_c4_sizing", f"c4_at_lam_{int(lam)}", c4, cfg, summary)
            )
    return rows


def run_exp3(sim_fn, reps, base_seed, workers=1):
    print("Exp 3: Component utilization & bottleneck (lambda = 80, 120)")
    rows = []
    for lam in [80.0, 120.0]:
        cfg = dict(BASE_CONFIG)
        cfg["lam"] = lam
        summary, _ = run_replications(sim_fn, cfg, reps, base_seed, workers)
        rows.append(make_row("Exp3_utilization", "lam", lam, cfg, summary))
    return rows


def run_exp4(sim_fn, reps, base_seed, workers=1):
    print("Exp 4: Sensitivity analysis (p, q, tau_dl, K1)")
    rows = []
    sweeps = [
        ("p", [0.2, 0.4, 0.6, 0.8], 80.0),
        ("q", [0.05, 0.15, 0.25, 0.35], 80.0),
        ("tau_dl", [100.0, 200.0, 300.0, 500.0], 80.0),
        ("K1", [5, 10, 15, 30], 150.0),
    ]
    for param, values, lam_val in sweeps:
        for val in values:
            cfg = dict(BASE_CONFIG)
            cfg["lam"] = lam_val
            cfg[param] = val
            summary, _ = run_replications(sim_fn, cfg, reps, base_seed, workers)
            rows.append(make_row("Exp4_sensitivity", param, val, cfg, summary))
    return rows


def compute_anova_2x2(cell_runs, metric):
    r = len(cell_runs[(0, 0)])
    all_vals = []
    cell_means = {}
    for i in (0, 1):
        for j in (0, 1):
            vals = [run[metric] for run in cell_runs[(i, j)]]
            cell_means[(i, j)] = sum(vals) / r
            all_vals.extend(vals)

    grand_mean = sum(all_vals) / len(all_vals)
    a_means = {
        0: (cell_means[(0, 0)] + cell_means[(0, 1)]) / 2.0,
        1: (cell_means[(1, 0)] + cell_means[(1, 1)]) / 2.0,
    }
    b_means = {
        0: (cell_means[(0, 0)] + cell_means[(1, 0)]) / 2.0,
        1: (cell_means[(0, 1)] + cell_means[(1, 1)]) / 2.0,
    }

    ssa = 2 * r * sum((a_means[i] - grand_mean) ** 2 for i in (0, 1))
    ssb = 2 * r * sum((b_means[j] - grand_mean) ** 2 for j in (0, 1))
    ssab = r * sum(
        (cell_means[(i, j)] - a_means[i] - b_means[j] + grand_mean) ** 2
        for i in (0, 1)
        for j in (0, 1)
    )
    sse = 0.0
    for i in (0, 1):
        for j in (0, 1):
            for run in cell_runs[(i, j)]:
                sse += (run[metric] - cell_means[(i, j)]) ** 2

    sst = ssa + ssb + ssab + sse
    df_err = 4 * (r - 1)
    mse = sse / df_err if df_err > 0 else 0.0

    def pct(ss):
        return (ss / sst * 100.0) if sst > 0 else 0.0

    def f_stat(ss):
        return (ss / mse) if mse > 0 else 0.0

    return {
        "metric": metric,
        "SSA_c4": round(ssa, 6),
        "SSB_lam": round(ssb, 6),
        "SSAB_inter": round(ssab, 6),
        "SSE_error": round(sse, 6),
        "SST": round(sst, 6),
        "pct_c4": round(pct(ssa), 2),
        "pct_lam": round(pct(ssb), 2),
        "pct_inter": round(pct(ssab), 2),
        "pct_error": round(pct(sse), 2),
        "F_c4": round(f_stat(ssa), 3),
        "F_lam": round(f_stat(ssb), 3),
        "F_inter": round(f_stat(ssab), 3),
    }


def run_exp5(sim_fn, reps, base_seed, workers=1):
    print(
        f"Exp 5: 2^2*r Factorial ANOVA (c4={{4,8}}, lambda={{60,120}}, r={reps})"
    )
    c4_levels = [4, 8]
    lam_levels = [60.0, 120.0]

    exp_rows = []
    cell_runs = {}
    for i, c4 in enumerate(c4_levels):
        for j, lam in enumerate(lam_levels):
            cfg = dict(BASE_CONFIG)
            cfg["c4"] = c4
            cfg["lam"] = lam
            summary, raw_runs = run_replications(
                sim_fn, cfg, reps, base_seed + (i * 2 + j) * 100, workers
            )
            cell_runs[(i, j)] = raw_runs
            exp_rows.append(
                make_row(
                    "TN5_factorial_2x2",
                    f"c4={c4}_lam={int(lam)}",
                    f"({c4},{int(lam)})",
                    cfg,
                    summary,
                )
            )

    anova_rows = []
    for metric in ["X_eff", "P_succ", "P_exp", "T_resp_mean"]:
        anova_rows.append(compute_anova_2x2(cell_runs, metric))

    return exp_rows, anova_rows


def save_csv(path, rows):
    if not rows:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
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
    parser.add_argument(
        "--reps", type=int, default=10, help="Number of replications per configuration"
    )
    parser.add_argument("--seed", type=int, default=42, help="Base random seed")
    parser.add_argument(
        "--exp", type=str, default="all", help="Experiment to run: all, 1, 2, 3, 4, 5"
    )
    parser.add_argument(
        "--out",
        type=str,
        default="results/experiments_data.csv",
        help="Output CSV path",
    )
    parser.add_argument(
        "--anova-out",
        type=str,
        default="results/anova_results.csv",
        help="ANOVA output CSV path",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=os.cpu_count() or 1,
        help="Number of parallel worker processes",
    )
    args = parser.parse_args()

    sim_fn = run_simulation

    all_rows = []
    anova_rows = []
    choice = args.exp.lower()

    if choice in ("all", "1"):
        all_rows.extend(run_exp1(sim_fn, args.reps, args.seed, args.workers))
    if choice in ("all", "2"):
        all_rows.extend(run_exp2(sim_fn, args.reps, args.seed, args.workers))
    if choice in ("all", "3"):
        all_rows.extend(run_exp3(sim_fn, args.reps, args.seed, args.workers))
    if choice in ("all", "4"):
        all_rows.extend(run_exp4(sim_fn, args.reps, args.seed, args.workers))
    if choice in ("all", "5"):
        rows_5, anova_rows = run_exp5(sim_fn, args.reps, args.seed, args.workers)
        all_rows.extend(rows_5)

    save_csv(args.out, all_rows)
    if anova_rows:
        save_csv(args.anova_out, anova_rows)


if __name__ == "__main__":
    main()

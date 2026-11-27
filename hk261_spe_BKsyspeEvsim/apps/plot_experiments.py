import argparse
import csv
import os
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def read_csv_rows(path):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    return rows


def to_float(row, key):
    return float(row[key])


def plot_exp1(rows, out_dir):
    data = [r for r in rows if r["experiment"] == "Exp1_workload_sweep"]
    if not data:
        return
    data.sort(key=lambda r: to_float(r, "lam"))

    x = [to_float(r, "lam") for r in data]
    xeff = [to_float(r, "X_eff_mean") for r in data]
    xeff_ci = [to_float(r, "X_eff_ci95") for r in data]
    psucc = [to_float(r, "P_succ_mean") * 100.0 for r in data]
    psucc_ci = [to_float(r, "P_succ_ci95") * 100.0 for r in data]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    ax1.errorbar(x, xeff, yerr=xeff_ci, marker="o", capsize=3, label="X_eff")
    ax1.axvline(
        127.5,
        color="red",
        linestyle="--",
        linewidth=1,
        label="Station 4 Stability Limit (127.5 req/s)",
    )
    ax1.set_title("Exp 1: Effective Throughput vs. Arrival Rate")
    ax1.set_xlabel("Arrival Rate lambda (req/s)")
    ax1.set_ylabel("Effective Throughput X_eff (req/s)")
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend()

    ax2.errorbar(
        x, psucc, yerr=psucc_ci, marker="s", color="green", capsize=3, label="P_succ"
    )
    ax2.axvline(
        127.5,
        color="red",
        linestyle="--",
        linewidth=1,
        label="Station 4 Stability Limit (127.5 req/s)",
    )
    ax2.set_title("Exp 1: End-to-End Success Rate vs. Arrival Rate")
    ax2.set_xlabel("Arrival Rate lambda (req/s)")
    ax2.set_ylabel("Success Rate P_succ (%)")
    ax2.set_ylim(0, 105)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend()

    plt.tight_layout()
    out_path = os.path.join(out_dir, "exp1_workload_sweep.png")
    plt.savefig(out_path, dpi=200)
    plt.close(fig)
    print(f"Saved {out_path}")


def plot_exp2(rows, out_dir):
    data = [r for r in rows if r["experiment"] == "Exp2_c4_sizing"]
    if not data:
        return

    lams = sorted(set(int(to_float(r, "lam")) for r in data))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    for lam in lams:
        sub = [r for r in data if int(to_float(r, "lam")) == lam]
        sub.sort(key=lambda r: to_float(r, "c4"))
        c4_vals = [int(to_float(r, "c4")) for r in sub]
        pexp = [to_float(r, "P_exp_mean") * 100.0 for r in sub]
        pexp_ci = [to_float(r, "P_exp_ci95") * 100.0 for r in sub]
        t_mean = [to_float(r, "T_resp_mean_mean") for r in sub]
        t_p95 = [to_float(r, "T_resp_p95_mean") for r in sub]

        ax1.errorbar(
            c4_vals, pexp, yerr=pexp_ci, marker="o", capsize=3, label=f"lam={lam}"
        )
        line = ax2.plot(c4_vals, t_mean, marker="o", label=f"Mean (lam={lam})")[0]
        ax2.plot(
            c4_vals,
            t_p95,
            marker="^",
            linestyle="--",
            color=line.get_color(),
            label=f"P95 (lam={lam})",
        )

    ax1.set_title("Exp 2: Expiration Rate (P_exp) vs. Delivery Channels (c4)")
    ax1.set_xlabel("Delivery Channels c4")
    ax1.set_ylabel("Expiration Rate P_exp (%)")
    ax1.set_xticks([4, 5, 6, 7, 8])
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend()

    ax2.axhline(300.0, color="red", linestyle=":", linewidth=1, label="tau_dl = 300 ms")
    ax2.set_title("Exp 2: Response Time (T_resp) vs. Delivery Channels (c4)")
    ax2.set_xlabel("Delivery Channels c4")
    ax2.set_ylabel("Response Time T_resp (ms)")
    ax2.set_xticks([4, 5, 6, 7, 8])
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(fontsize=8)

    plt.tight_layout()
    out_path = os.path.join(out_dir, "exp2_c4_sizing.png")
    plt.savefig(out_path, dpi=200)
    plt.close(fig)
    print(f"Saved {out_path}")


def plot_exp3(rows, out_dir):
    data = [r for r in rows if r["experiment"] == "Exp3_utilization"]
    if not data:
        return
    data.sort(key=lambda r: to_float(r, "lam"))

    stations = ["U1", "U2", "U3", "U4"]
    labels = [
        "Station 1\n(Gateway)",
        "Station 2\n(Dispatcher)",
        "Station 3\n(Profile Store)",
        "Station 4\n(Delivery Pool)",
    ]
    x_pos = list(range(len(stations)))
    width = 0.35

    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    for idx, row in enumerate(data):
        lam = int(to_float(row, "lam"))
        vals = [to_float(row, f"{s}_mean") * 100.0 for s in stations]
        cis = [to_float(row, f"{s}_ci95") * 100.0 for s in stations]
        offset = (-width / 2) if idx == 0 else (width / 2)
        bars = ax.bar(
            [p + offset for p in x_pos],
            vals,
            width,
            yerr=cis,
            capsize=3,
            label=f"lambda = {lam}",
        )
        for b, v in zip(bars, vals):
            ax.text(
                b.get_x() + b.get_width() / 2,
                v + 1.5,
                f"{v:.1f}%",
                ha="center",
                va="bottom",
                fontsize=8,
            )

    ax.set_title("Exp 3: Component Utilization (Bottleneck Analysis)")
    ax.set_ylabel("Utilization (%)")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 115)
    ax.grid(True, axis="y", linestyle=":", alpha=0.6)
    ax.legend()

    plt.tight_layout()
    out_path = os.path.join(out_dir, "exp3_utilization.png")
    plt.savefig(out_path, dpi=200)
    plt.close(fig)
    print(f"Saved {out_path}")


def plot_exp4(rows, out_dir):
    data = [r for r in rows if r["experiment"] == "Exp4_sensitivity"]
    if not data:
        return

    params = [
        ("p", "Cache Miss Probability p (lambda = 80)"),
        ("q", "Connection Failure Probability q (lambda = 80)"),
        ("tau_dl", "Message Lifetime tau_dl [ms] (lambda = 80)"),
        ("K1", "Gateway Capacity K1 (lambda = 150)"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    axes = axes.flatten()

    for ax, (param, title) in zip(axes, params):
        sub = [r for r in data if r["varied_param"] == param]
        sub.sort(key=lambda r: to_float(r, "varied_value"))
        if not sub:
            continue

        x = [to_float(r, "varied_value") for r in sub]
        ploss = [to_float(r, "P_loss_mean") * 100.0 for r in sub]
        pexp = [to_float(r, "P_exp_mean") * 100.0 for r in sub]
        psucc = [to_float(r, "P_succ_mean") * 100.0 for r in sub]

        ax.plot(x, psucc, marker="o", label="P_succ (%)")
        ax.plot(x, pexp, marker="s", label="P_exp (%)")
        ax.plot(x, ploss, marker="^", label="P_loss (%)")
        ax.set_title(title)
        ax.set_xlabel(param)
        ax.set_ylabel("Rate (%)")
        ax.set_ylim(-2, 105)
        ax.grid(True, linestyle=":", alpha=0.6)
        ax.legend(fontsize=8)

    plt.tight_layout()
    out_path = os.path.join(out_dir, "exp4_sensitivity.png")
    plt.savefig(out_path, dpi=200)
    plt.close(fig)
    print(f"Saved {out_path}")


def plot_exp5(anova_path, out_dir):
    if not os.path.exists(anova_path):
        return
    rows = read_csv_rows(anova_path)
    if not rows:
        return

    metrics = [r["metric"] for r in rows]
    pct_c4 = [to_float(r, "pct_c4") for r in rows]
    pct_lam = [to_float(r, "pct_lam") for r in rows]
    pct_inter = [to_float(r, "pct_inter") for r in rows]
    pct_err = [to_float(r, "pct_error") for r in rows]

    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    x = list(range(len(metrics)))

    ax.bar(x, pct_c4, label="c4 (A)")
    ax.bar(x, pct_lam, bottom=pct_c4, label="lambda (B)")
    b2 = [a + b for a, b in zip(pct_c4, pct_lam)]
    ax.bar(x, pct_inter, bottom=b2, label="Interaction c4 x lambda (AB)")
    b3 = [a + b for a, b in zip(b2, pct_inter)]
    ax.bar(x, pct_err, bottom=b3, label="Experimental Error (E)")

    ax.set_title("Exp 5: Variance Contribution (2^2*r Factorial ANOVA)")
    ax.set_ylabel("Variance Contribution (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(metrics)
    ax.set_ylim(0, 108)
    ax.grid(True, axis="y", linestyle=":", alpha=0.6)
    ax.legend(loc="upper right", fontsize=8)

    plt.tight_layout()
    out_path = os.path.join(out_dir, "exp5_anova.png")
    plt.savefig(out_path, dpi=200)
    plt.close(fig)
    print(f"Saved {out_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Plot experiment results from CSV files"
    )
    parser.add_argument(
        "--data",
        type=str,
        default="results/experiments_data.csv",
        help="Input experiments CSV path",
    )
    parser.add_argument(
        "--anova",
        type=str,
        default="results/anova_results.csv",
        help="Input ANOVA CSV path",
    )
    parser.add_argument(
        "--out-dir",
        type=str,
        default="results/plots",
        help="Output directory for plots",
    )
    args = parser.parse_args()

    if not os.path.exists(args.data):
        print(f"[ERROR] File not found: {args.data}. Run apps.run_experiments first.")
        return

    os.makedirs(args.out_dir, exist_ok=True)
    rows = read_csv_rows(args.data)

    plot_exp1(rows, args.out_dir)
    plot_exp2(rows, args.out_dir)
    plot_exp3(rows, args.out_dir)
    plot_exp4(rows, args.out_dir)
    plot_exp5(args.anova, args.out_dir)


if __name__ == "__main__":
    main()

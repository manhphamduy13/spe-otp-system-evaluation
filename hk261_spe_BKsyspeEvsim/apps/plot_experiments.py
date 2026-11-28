import argparse
import csv
import os
from statistics import NormalDist

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"lines.linewidth": 1.6, "lines.markersize": 5, "axes.spines.top": False,
                     "axes.spines.right": False, "grid.linestyle": ":", "grid.alpha": 0.6})

# Figure labels are in Vietnamese because the figures go straight into the report.
METRIC_VI = {
    "X_eff": "X_eff",
    "P_succ": "P_succ",
    "P_exp": "P_exp",
    "T_resp_mean": "T_resp TB",
}
LAM_LABEL = "Cường độ đến λ (req/s)"


def read_csv_rows(path):
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def to_float(row, key):
    return float(row[key])


def _save(fig, out_dir, name):
    out_path = os.path.join(out_dir, name)
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out_path}")


def _legend_below(ax, ncol, handles=None, labels=None):
    # placed under the axes so it never covers data
    kw = dict(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=ncol, fontsize=8, frameon=False)
    if handles is None:
        ax.legend(**kw)
    else:
        ax.legend(handles, labels, **kw)


def _phase2(rows):
    return [r for r in rows if r["experiment"] == "Phase2_grid"]


def _series(data, c4, key, scale=1.0):
    sub = sorted((r for r in data if int(to_float(r, "c4")) == c4), key=lambda r: to_float(r, "lam"))
    x = [to_float(r, "lam") for r in sub]
    y = [to_float(r, key + "_mean") * scale for r in sub]
    ci = [to_float(r, key + "_ci95") * scale for r in sub]
    return x, y, ci


def plot_phase1_anova(anova_path, out_dir):
    if not os.path.exists(anova_path):
        return
    rows = read_csv_rows(anova_path)
    if not rows:
        return
    names = [METRIC_VI.get(r["metric"], r["metric"]) + ("\n(log)" if r["transform"] == "log" else "\n(gốc)")
             for r in rows]
    parts = [("pct_lam", "λ (A)"), ("pct_c4", "c4 (B)"), ("pct_inter", "Tương tác AB"), ("pct_error", "Sai số (E)")]

    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    x = list(range(len(rows)))
    bottom = [0.0] * len(rows)
    for key, label in parts:
        vals = [to_float(r, key) for r in rows]
        ax.bar(x, vals, 0.7, bottom=bottom, label=label, edgecolor="white", linewidth=1)
        bottom = [b + v for b, v in zip(bottom, vals)]
    ax.set_ylabel("Phần trăm biến thiên giải thích (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=8)
    ax.set_ylim(0, 100)
    ax.grid(True, axis="y")
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=8, frameon=False)
    _save(fig, out_dir, "phase1_anova.png")


def plot_phase1_residuals(resid_path, out_dir):
    """Residual vs fitted (constant spread) and normal Q-Q (normal errors) per metric."""
    if not os.path.exists(resid_path):
        return
    rows = read_csv_rows(resid_path)
    for transform in ("none", "log"):
        sub = [r for r in rows if r["transform"] == transform]
        metrics = list(dict.fromkeys(r["metric"] for r in sub))
        if not metrics:
            continue
        fig, axes = plt.subplots(2, len(metrics), figsize=(3.2 * len(metrics), 6.0), squeeze=False)
        for col, m in enumerate(metrics):
            pts = [r for r in sub if r["metric"] == m]
            fitted = [to_float(r, "fitted") for r in pts]
            resid = [to_float(r, "residual") for r in pts]

            ax = axes[0][col]
            ax.scatter(fitted, resid, s=14, alpha=0.8)
            ax.axhline(0.0, color="gray", linewidth=1)
            ax.set_title(METRIC_VI.get(m, m) + (" (log)" if transform == "log" else " (gốc)"), fontsize=9)
            ax.set_xlabel("Giá trị khớp (trung bình ô)", fontsize=8)
            ax.set_ylabel("Phần dư", fontsize=8)
            ax.tick_params(labelsize=7)
            ax.grid(True)

            ax = axes[1][col]
            e = sorted(resid)
            n = len(e)
            theo = [NormalDist().inv_cdf((i + 0.5) / n) for i in range(n)]
            ax.scatter(theo, e, s=14, alpha=0.8)
            sd = (sum(v * v for v in e) / max(1, n - 1)) ** 0.5
            ax.plot([theo[0], theo[-1]], [theo[0] * sd, theo[-1] * sd], color="gray", linewidth=1)
            ax.set_xlabel("Phân vị chuẩn lý thuyết", fontsize=8)
            ax.set_ylabel("Phần dư đã sắp xếp", fontsize=8)
            ax.tick_params(labelsize=7)
            ax.grid(True)
        fig.tight_layout()
        _save(fig, out_dir, f"phase1_residuals_{transform}.png")


def plot_phase2_throughput_success(rows, out_dir):
    data = _phase2(rows)
    if not data:
        return
    c4_vals = sorted(set(int(to_float(r, "c4")) for r in data))
    lams = sorted(set(to_float(r, "lam") for r in data))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    for c4 in c4_vals:
        x, y, ci = _series(data, c4, "X_eff")
        ax1.errorbar(x, y, yerr=ci, marker="o", capsize=3, label=f"c4 = {c4}")
        x, y, ci = _series(data, c4, "P_succ", 100.0)
        ax2.errorbar(x, y, yerr=ci, marker="s", capsize=3, label=f"c4 = {c4}")
    ax1.plot(lams, lams, "k--", linewidth=1, label="X_eff = λ")
    ax1.set_title("(a) Thông lượng hữu hiệu", fontsize=10)
    ax1.set_xlabel(LAM_LABEL)
    ax1.set_ylabel("X_eff (req/s)")
    ax1.grid(True)
    _legend_below(ax1, 5)
    ax2.set_title("(b) Tỉ lệ thành công", fontsize=10)
    ax2.set_xlabel(LAM_LABEL)
    ax2.set_ylabel("P_succ (%)")
    ax2.set_ylim(0, 105)
    ax2.grid(True)
    _legend_below(ax2, 4)
    fig.tight_layout()
    _save(fig, out_dir, "phase2_throughput_success.png")


def plot_phase2_latency_expiry(rows, out_dir):
    data = _phase2(rows)
    if not data:
        return
    c4_vals = sorted(set(int(to_float(r, "c4")) for r in data))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    for c4 in c4_vals:
        x, y, ci = _series(data, c4, "P_exp", 100.0)
        ax1.errorbar(x, y, yerr=ci, marker="o", capsize=3, label=f"c4 = {c4}")
        x, y, ci = _series(data, c4, "T_resp_mean")
        line = ax2.errorbar(x, y, yerr=ci, marker="o", capsize=3, label=f"TB, c4 = {c4}")[0]
        x, y, _ = _series(data, c4, "T_resp_p95")
        ax2.plot(x, y, marker="^", linestyle="--", color=line.get_color(), label=f"P95, c4 = {c4}")
    ax1.set_title("(a) Tỉ lệ quá hạn", fontsize=10)
    ax1.set_xlabel(LAM_LABEL)
    ax1.set_ylabel("P_exp (%)")
    ax1.grid(True)
    _legend_below(ax1, 4)
    ax2.axhline(300.0, color="gray", linestyle=":", linewidth=1.2, label="τ_dl = 300 ms")
    ax2.set_title("(b) Thời gian đáp ứng của yêu cầu thành công", fontsize=10)
    ax2.set_xlabel(LAM_LABEL)
    ax2.set_ylabel("T_resp (ms)")
    ax2.grid(True)
    # legend columns: one column per c4 (mean above P95), the deadline line last
    handles, labels = ax2.get_legend_handles_labels()
    by_label = dict(zip(labels, handles))
    order = [f"{kind}, c4 = {c4}" for c4 in c4_vals for kind in ("TB", "P95")] + ["τ_dl = 300 ms"]
    _legend_below(ax2, len(c4_vals) + 1, [by_label[k] for k in order], order)
    fig.tight_layout()
    _save(fig, out_dir, "phase2_latency_expiry.png")


def plot_phase2_utilization(rows, out_dir):
    data = _phase2(rows)
    if not data:
        return
    stations = [("U1", "U1 (Trạm 1)"), ("U2", "U2 (Trạm 2)"), ("U3", "U3 (Trạm 3)"), ("U4", "U4 (Trạm 4)")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for ax, c4_target, tag in zip(axes, (6, 10), ("(a)", "(b)")):
        for key, label in stations:
            x, y, ci = _series(data, c4_target, key, 100.0)
            ax.errorbar(x, y, yerr=ci, marker="o", capsize=3, label=label)
        ax.set_title(f"{tag} c4 = {c4_target}", fontsize=10)
        ax.set_xlabel(LAM_LABEL)
        ax.set_ylabel("Độ bận U (%)")
        ax.set_ylim(0, 105)
        ax.grid(True)
        _legend_below(ax, 4)
    fig.tight_layout()
    _save(fig, out_dir, "phase2_utilization.png")


def plot_sensitivity(rows, out_dir):
    data = [r for r in rows if r["experiment"] == "Sensitivity"]
    if not data:
        return
    params = [
        ("p", "(a) p, λ = 80, c4 = 6", "p"),
        ("q", "(b) q, λ = 80, c4 = 6", "q"),
        ("tau_dl", "(c) τ_dl, λ = 80, c4 = 6", "τ_dl (ms)"),
        ("K1", "(d) K1, λ = 140, c4 = 10", "K1"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(11, 8.2))
    for ax, (param, title, xlabel) in zip(axes.flatten(), params):
        sub = sorted((r for r in data if r["varied_param"] == param), key=lambda r: to_float(r, "varied_value"))
        if not sub:
            continue
        x = [to_float(r, "varied_value") for r in sub]
        h_exp = ax.errorbar(x, [to_float(r, "P_exp_mean") * 100 for r in sub],
                            yerr=[to_float(r, "P_exp_ci95") * 100 for r in sub], marker="s", capsize=3,
                            color="tab:orange", label="P_exp (%)")
        h_loss = ax.errorbar(x, [to_float(r, "P_loss_mean") * 100 for r in sub],
                             yerr=[to_float(r, "P_loss_ci95") * 100 for r in sub], marker="^", capsize=3,
                             color="tab:green", label="P_loss (%)")
        ax.set_ylabel("P_exp, P_loss (%)")
        ax.set_ylim(bottom=0)
        ax.set_xlabel(xlabel)
        ax.set_title(title, fontsize=10)
        ax.grid(True)
        # mean response time on the right axis, each panel scaled to its own range
        ax_t = ax.twinx()
        ax_t.spines["right"].set_visible(True)
        h_t = ax_t.errorbar(x, [to_float(r, "T_resp_mean_mean") for r in sub],
                            yerr=[to_float(r, "T_resp_mean_ci95") for r in sub], marker="o", capsize=3,
                            linestyle="--", color="tab:blue", label="T_resp TB (ms)")
        ax_t.set_ylabel("T_resp TB (ms)")
        handles = [h_exp, h_loss, h_t]
        _legend_below(ax, 3, handles, [h.get_label() for h in handles])
    fig.tight_layout(h_pad=2.5)
    _save(fig, out_dir, "sensitivity_analysis.png")


def main():
    parser = argparse.ArgumentParser(description="Plot experiment results from CSV files")
    parser.add_argument("--data", type=str, default="results/experiments_data.csv")
    parser.add_argument("--anova", type=str, default="results/anova_results.csv")
    parser.add_argument("--resid", type=str, default="results/anova_residuals.csv")
    parser.add_argument("--out-dir", type=str, default="results/plots")
    args = parser.parse_args()

    if not os.path.exists(args.data):
        print(f"[ERROR] File not found: {args.data}. Run apps.run_experiments first.")
        return

    os.makedirs(args.out_dir, exist_ok=True)
    rows = read_csv_rows(args.data)
    plot_phase1_anova(args.anova, args.out_dir)
    plot_phase1_residuals(args.resid, args.out_dir)
    plot_phase2_throughput_success(rows, args.out_dir)
    plot_phase2_latency_expiry(rows, args.out_dir)
    plot_phase2_utilization(rows, args.out_dir)
    plot_sensitivity(rows, args.out_dir)


if __name__ == "__main__":
    main()

"""Transient removal for the OTP network: moving average of independent replications (Jain 25.3.5).

Runs 20 replications of 300 s from an empty system at lambda = 120, c4 = 6, for the real model
(TTL on, real routing) and for the Jackson-comparable model (TTL off, memoryless routing), and
plots the replication-averaged number of requests in the system, smoothed with k = 10.
Output: results/validation/welch_network.png
"""
import os

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from validation import analytic as A
from validation import stats as S
from validation import network_adapter as N

OUT = "results/validation"
WARMUP = 50.0
N_PILOT = 20
END = 300.0
K = 10
DT = 1.0


def n_in_system(reqs, end, dt=DT):
    """Time-average number of requests in the system per bin of width dt."""
    nb = int(end / dt)
    out = np.zeros(nb)
    for q in reqs:
        if q["outcome"] == "rejected":
            continue
        a = q["t_arr"]
        b = q["t_end"] if q["t_end"] is not None and q["outcome"] != "alive" else end
        b = min(b, end)
        while a < b:
            i = int(a / dt)
            if i >= nb:
                break
            nxt = min(b, (i + 1) * dt)
            out[i] += nxt - a
            a = nxt
    return out / dt


def main():
    os.makedirs(OUT, exist_ok=True)
    cfg = dict(A.BASE)
    cfg.update(lam=120, c4=6)
    theory_l = sum(A.network(cfg)["L%d" % i] for i in (1, 2, 3, 4))

    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    for label, use_ttl, memoryless in (("thật: có τdl, định tuyến thật", True, False),
                                       ("so Jackson: tắt τdl, định tuyến không nhớ", False, True)):
        series = []
        for seed in range(1, N_PILOT + 1):
            r = N.run(cfg, seed, 0.0, END, use_ttl=use_ttl, memoryless=memoryless)
            series.append(n_in_system(r["reqs"], END))
        ax.plot(S.moving_average_replications(series, K), label=label)
    ax.axhline(theory_l, ls=":", color="gray", label="L lý thuyết Jackson = %.2f" % theory_l)
    ax.axvline(WARMUP, color="red", lw=1, label="warmup = %g s" % WARMUP)
    ax.set_xlabel("t (s)")
    ax.set_ylabel("số yêu cầu trong hệ thống\n(trung bình trượt, k = %d)" % K)
    ax.set_xlim(0, 150)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=1, fontsize=8, frameon=False)
    fig.tight_layout()
    path = os.path.join(OUT, "welch_network.png")
    fig.savefig(path, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print("Saved", path)


if __name__ == "__main__":
    main()

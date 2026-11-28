# Giá trị giải tích cho mạng OTP và 6 hàng đợi đơn (design D1, D4.4)
# Không áp thời hạn sống. Thời gian tính bằng giây.
import csv
import math
import os

INF = float("inf")


def mm1(lam, mu):
    rho = lam / mu
    if rho >= 1:
        return {"L": INF, "W": INF, "U": 1.0}
    return {"L": rho / (1 - rho), "W": 1 / (mu - lam), "U": rho}


def mm1k(lam, mu, k):
    # D1.1, D1.2: K tính cả yêu cầu đang phục vụ
    rho = lam / mu
    if abs(rho - 1) < 1e-12:
        ploss = 1 / (k + 1)
        L = k / 2
    else:
        ploss = (1 - rho) * rho**k / (1 - rho ** (k + 1))
        L = rho / (1 - rho) - (k + 1) * rho ** (k + 1) / (1 - rho ** (k + 1))
    lam_eff = lam * (1 - ploss)
    return {"Ploss": ploss, "lam_eff": lam_eff, "L": L, "W": L / lam_eff, "U": lam_eff / mu}


def mmc(lam, mu, c):
    # D1.6: Erlang C
    a = lam / mu
    rho = a / c
    if rho >= 1:
        return {"Pwait": 1.0, "L": INF, "W": INF, "U": 1.0}
    s = sum(a**i / math.factorial(i) for i in range(c))
    t = a**c / (math.factorial(c) * (1 - rho))
    pw = t / (s + t)
    W = pw / (c * mu - lam) + 1 / mu
    return {"Pwait": pw, "L": lam * W, "W": W, "U": rho}


def mmck(lam, mu, c, k):
    # D4.4: P(n) ~ a^n/n! khi n < c, ~ (a^c/c!) rho^(n-c) khi c <= n <= k
    a = lam / mu
    rho = a / c
    w = []
    for n in range(k + 1):
        if n < c:
            w.append(a**n / math.factorial(n))
        else:
            w.append(a**c / math.factorial(c) * rho ** (n - c))
    tot = sum(w)
    P = [x / tot for x in w]
    ploss = P[k]
    L = sum(n * pn for n, pn in enumerate(P))
    lam_eff = lam * (1 - ploss)
    return {"Ploss": ploss, "lam_eff": lam_eff, "L": L, "W": L / lam_eff, "U": lam_eff / (c * mu)}


def erlang_b(lam, mu, n):
    a = lam / mu
    b = (a**n / math.factorial(n)) / sum(a**i / math.factorial(i) for i in range(n + 1))
    L = a * (1 - b)
    return {"Ploss": b, "lam_eff": lam * (1 - b), "L": L, "W": 1 / mu, "U": L / n}


def mminf(lam, mu):
    return {"L": lam / mu, "W": 1 / mu}


# Bảng 6 của otp_spe_v2.pdf
BASE = {"lam": 80, "p": 0.40, "q": 0.15, "tau": 0.300, "k1": 15,
        "mu1": 180, "c2": 2, "mu2": 125, "c3": 4, "mu3": 30, "c4": 6, "mu4": 25}


def network(cfg):
    # D1.1 - D1.9
    p, q = cfg["p"], cfg["q"]
    st1 = mm1k(cfg["lam"], cfg["mu1"], cfg["k1"])
    lam_eff = st1["lam_eff"]
    lam_i = {2: (1 + p) * lam_eff, 3: p * lam_eff, 4: lam_eff / (1 - q)}
    st = {1: st1}
    for i in (2, 3, 4):
        st[i] = mmc(lam_i[i], cfg["mu%d" % i], cfg["c%d" % i])

    stable = all(st[i]["W"] < INF for i in (2, 3, 4))
    if stable:
        t_resp = st[1]["W"] + (1 + p) * st[2]["W"] + p * st[3]["W"] + st[4]["W"] / (1 - q)
    else:
        t_resp = INF

    out = {"Ploss": st1["Ploss"], "lam_eff": lam_eff,
           "lam2": lam_i[2], "lam3": lam_i[3], "lam4": lam_i[4]}
    for i in (1, 2, 3, 4):
        out["U%d" % i] = st[i]["U"]
        out["W%d" % i] = st[i]["W"]
        out["L%d" % i] = st[i]["L"]
    out["ET"] = t_resp
    out["stable"] = stable
    out["ploss_lt_1pct"] = st1["Ploss"] < 0.01
    return out


def experiment_configs():
    """Configurations run by apps/run_experiments.py (Phase 1, Phase 2, sensitivity)."""
    rows = []

    def add(exp, **chg):
        cfg = dict(BASE)
        cfg.update(chg)
        rows.append((exp, cfg))

    # Phase 1: 2^2 r factorial, lambda in {80, 140} x c4 in {7, 10}
    for c4 in (7, 10):
        for lam in (80, 140):
            add("Phase1", lam=lam, c4=c4)
    # Phase 2: grid lambda = 40..160 (step 20) x c4 in {4, 6, 8, 10}
    for c4 in (4, 6, 8, 10):
        for lam in range(40, 161, 20):
            add("Phase2", lam=lam, c4=c4)
    # Sensitivity: one parameter at a time around the base configuration
    for p in (0.2, 0.4, 0.6):
        add("Sens-p", p=p)
    for q in (0.05, 0.15, 0.30):
        add("Sens-q", q=q)
    # tau_dl is not part of the analytic model, so every level gives the same values
    for tau in (0.15, 0.30, 0.60):
        add("Sens-tau", tau=tau)
    for k1 in (5, 10, 15, 30):
        add("Sens-K1", lam=140, k1=k1, c4=10)
    return rows


IN_COLS = ["lam", "p", "q", "tau", "k1", "mu1", "c2", "mu2", "c3", "mu3", "c4", "mu4"]
OUT_COLS = ["Ploss", "lam_eff", "lam2", "lam3", "lam4",
            "U1", "U2", "U3", "U4", "W1", "W2", "W3", "W4",
            "L1", "L2", "L3", "L4", "ET", "stable", "ploss_lt_1pct"]


UNSTABLE = "không ổn định"


def to_row(r):
    # trạm có W = inf thì ghi chữ thay cho U, W, L của trạm đó
    bad = [i for i in (2, 3, 4) if r["W%d" % i] == INF]
    row = []
    for c in OUT_COLS:
        if c[0] in "UWL" and c[1:].isdigit() and int(c[1:]) in bad:
            row.append(UNSTABLE)
        elif c == "ET" and bad:
            row.append(UNSTABLE)
        else:
            row.append(r[c])
    return row


def main(out_dir="results/validation"):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "analytic_experiments.csv")
    # utf-8-sig để Excel đọc đúng tiếng Việt
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(["experiment"] + IN_COLS + OUT_COLS)
        for exp, cfg in experiment_configs():
            wr.writerow([exp] + [cfg[c] for c in IN_COLS] + to_row(network(cfg)))
    print("da ghi", path)


if __name__ == "__main__":
    main()

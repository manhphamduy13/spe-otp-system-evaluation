"""Sinh các bảng .tex của báo cáo từ file kết quả CSV.

Chạy từ thư mục report:  python make_tables.py
Đọc results/validation/*.csv của repo; nếu chưa có network_checks.csv thì dùng bản tạm trong data/.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", "hk261_spe_BKsyspeEvsim"))
RES = os.path.join(REPO, "results", "validation")
OUT = os.path.join(HERE, "tables")

sys.path.insert(0, REPO)


def read(name):
    for d in (RES, os.path.join(HERE, "data")):
        p = os.path.join(d, name)
        if os.path.exists(p):
            with open(p, encoding="utf-8-sig") as f:
                return list(csv.DictReader(f)), p
    return None, None


def num(s):
    return None if s in ("", "None", None) else float(s)


def f(x, p=4):
    if x is None:
        return "--"
    return ("%%.%dg" % p) % x


def ok(s):
    if s in ("", "None"):
        return "--"
    return "có" if s == "True" else r"\textbf{không}"


def tex(s):
    return (s.replace("_", r"\_").replace("lam=", r"$\lambda$ = ").replace("lam_eff", r"$\hat\lambda_{eff}$")
            .replace("lam*", r"$\lambda\cdot$").replace("<=", r"$\le$").replace("lam_hat", r"$\hat\lambda$")
            .replace(" -> ", r" $\to$ ").replace(" c4=8 K1=", r", $K_1$="))


def write(name, body):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
        fh.write(body)


def analytic_table():
    from validation import analytic as A
    cfgs = [(l, 15, 6) for l in (40, 60, 80, 100, 120)] + [(150, 5, 8), (150, 15, 8)]
    lines = []
    for lam, k1, c4 in cfgs:
        c = dict(A.BASE)
        c.update(lam=lam, k1=k1, c4=c4)
        a = A.network(c)
        pl = r"$\approx 0$" if a["Ploss"] < 5e-5 else "%.3f\\%%" % (100 * a["Ploss"])
        et = "%.1f" % (1000 * a["ET"]) if a["Ploss"] < 0.01 else "xấp xỉ"
        lines.append("%d & %d & %d & %s & %.3f & %.3f & %.3f & %.3f & %.2f & %s \\\\" % (
            lam, k1, c4, pl, a["U1"], a["U2"], a["U3"], a["U4"], 1000 * a["W1"], et))
    write("analytic.tex", "\n".join(lines) + "\n")


def single_table():
    rows, _ = read("single_queues.csv")
    lines = []
    for r in rows:
        m = r["chi_so"].replace("L - lam_eff*W", r"$L-\hat\lambda_{eff}W$")
        lines.append("%s & %s & %s & %s & [%s; %s] & %.2f\\%% & %s & %s \\\\" % (
            tex(r["hang_doi"]).replace("rho=1", r"$\rho=1$").replace("inf", r"$\infty$"), m,
            "%.4f" % num(r["ly_thuyet"]), "%.4f" % num(r["mo_phong"]), "%.4f" % num(r["ci_duoi"]), "%.4f" % num(r["ci_tren"]),
            100 * num(r["sai_so_tuong_doi"]), ok(r["khop"]), r["n"]))
    write("single.tex", "\n".join(lines) + "\n")


MS = {"W1", "W2", "W3", "W4", "ET"}


def net_tables():
    rows, path = read("network_checks.csv")
    if rows is None:
        write("net_src.tex", "chưa có file kết quả")
        return
    shown = os.path.relpath(path, REPO) if path.startswith(REPO) else os.path.relpath(path, HERE)
    write("net_src.tex", tex(shown.replace(os.sep, "/")))
    parts = {}
    for r in rows:
        parts.setdefault(r["phan"], []).append(r)
    for part, rs in parts.items():
        lines = []
        for r in rs:
            th, mo, lo, hi = (num(r[k]) for k in ("ly_thuyet", "mo_phong", "ci_duoi", "ci_tren"))
            name = r["chi_so"]
            unit = 1000 if name in MS else 1
            if part.startswith("C"):
                if part == "C(a)":
                    lines.append("%s & %s & %d lần vi phạm & %s & %s \\\\" % (
                        "Mọi lần chạy", r"$X_{eff} \le \hat\lambda$", int(mo), r["n"], ok(r["khop"])))
                else:
                    u = 1000 if name.startswith("ET") else 1
                    lab = r"$E[T_{resp}]$ (ms)" if name.startswith("ET") else r"$P_{exp}$"
                    lines.append("%s & %s & %s & [%s; %s] & %s \\\\" % (
                        tex(r["cau_hinh"]), lab, f(mo * u, 4), f(lo * u, 4), f(hi * u, 4), ok(r["khop"])))
                continue
            if name.startswith("so tu choi"):
                name = r"Số từ chối (Poisson)"
                cell_th, cell_mo = f(th), "%d" % mo
                ci = "[%d; %d]" % (lo, hi)
            elif name.startswith("Little"):
                name = r"Little " + name.split()[-1]
                cell_th, cell_mo, ci = r"$<0.1\%$", "%.4f\\%%" % (100 * mo), "--"
            else:
                name = tex(name) + (" (ms)" if unit == 1000 else "")
                cell_th = "--" if th is None else f(th * unit, 5)
                cell_mo = f(mo * unit, 5)
                ci = "--" if lo is None else "[%s; %s]" % (f(lo * unit, 5), f(hi * unit, 5))
            err = num(r["sai_so_tuong_doi"])
            err = "--" if err is None or err == float("inf") or name.startswith("Little") else "%.3f\\%%" % (100 * err)
            n = r["n"] + ("*" if r["chay_lai"] == "True" else "")
            lines.append("%s & %s & %s & %s & %s & %s & %s & %s \\\\" % (
                tex(r["cau_hinh"]), name, cell_th, cell_mo, ci, err, ok(r["khop"]), n))
        key = part.replace("(", "").replace(")", "")
        write("net_%s.tex" % key, "\n".join(lines) + "\n")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    analytic_table()
    single_table()
    net_tables()
    print("da ghi bang vao", OUT)

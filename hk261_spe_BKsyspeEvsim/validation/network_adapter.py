from apps.otp_notification_simulation import (
    run_network,
    NetworkConfig,
    SourceLP,
    GatewayLP,
    DispatcherLP,
    ProfileStoreLP,
    DeliveryLP,
)

LP_CLASSES = (SourceLP, GatewayLP, DispatcherLP, ProfileStoreLP, DeliveryLP)


def make_config(cfg, seed, warmup, end, use_ttl=True, memoryless=False, deterministic=False, arrivals=None):
    return NetworkConfig(
        lam=cfg["lam"], p=cfg["p"], q=cfg["q"], tau_dl=cfg["tau"], k1=cfg["k1"],
        mu1=cfg["mu1"], c2=cfg["c2"], mu2=cfg["mu2"], c3=cfg["c3"], mu3=cfg["mu3"],
        c4=cfg["c4"], mu4=cfg["mu4"],
        use_ttl=use_ttl, memoryless_routing=memoryless, deterministic=deterministic,
        arrivals=arrivals, warmup=warmup, end=end, seed=seed,
    )


def run(cfg, seed, warmup, end, use_ttl=True, memoryless=False, deterministic=False, arrivals=None, trace=None):
    nc = make_config(cfg, seed, warmup, end, use_ttl, memoryless, deterministic, arrivals)
    if trace is not None:
        trace.attach_classes(LP_CLASSES)
    try:
        r = run_network(nc)
    finally:
        if trace is not None:
            trace.detach()

    reqs = r["reqs"]
    st = {i: r["stations"][i] for i in (1, 2, 3, 4)}
    return {
        "n_arr": r["n_arr"],
        "n_rej": r["n_rej"],
        "n_exp": r["n_exp"],
        "n_done": r["n_done"],
        # Huy đếm cả yêu cầu đến trước warmup; ở đây chỉ đếm yêu cầu trong cửa sổ đo
        "n_in_sys": sum(1 for q in reqs if q["t_arr"] >= warmup and q["outcome"] == "alive"),
        "tresp": r["tresp"],
        "reqs": reqs,
        "st": st,
        "T": end - warmup,
        "warmup": warmup,
    }


def metrics(res, cfg):
    T = res["T"]
    c = {1: 1, 2: cfg["c2"], 3: cfg["c3"], 4: cfg["c4"]}
    out = {}
    for i in (1, 2, 3, 4):
        s = res["st"][i]
        out["L%d" % i] = s["area_n"] / T
        out["W%d" % i] = s["sum_sojourn"] / s["n_visit"] if s["n_visit"] else float("nan")
        out["U%d" % i] = s["busy_time"] / (c[i] * T)
        out["lam%d" % i] = s["n_visit"] / T
    n_acc = res["n_arr"] - res["n_rej"]
    out["lam"] = res["n_arr"] / T
    out["lam_eff"] = n_acc / T
    out["Ploss"] = res["n_rej"] / res["n_arr"] if res["n_arr"] else 0.0
    out["Pexp"] = res["n_exp"] / n_acc if n_acc else 0.0
    out["Xeff"] = res["n_done"] / T
    tr = res["tresp"]
    out["ET"] = sum(tr) / len(tr) if tr else float("nan")
    return out


def finished_rates(res):
    fin = [q for q in res["reqs"] if q["t_arr"] >= res["warmup"] and q["outcome"] != "alive"]
    n = len(fin)
    if n == 0:
        return {"n_fin": 0, "Psucc": float("nan"), "Ploss": float("nan"), "Pexp": float("nan")}
    k = {o: sum(1 for q in fin if q["outcome"] == o) for o in ("done", "rejected", "expired")}
    n_acc = n - k["rejected"]
    return {
        "n_fin": n,
        "Psucc": k["done"] / n,
        "Ploss": k["rejected"] / n,
        "Pexp": k["expired"] / n_acc if n_acc else 0.0,
    }

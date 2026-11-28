import re

import pytest

from validation import analytic as A
from validation import network_adapter as N
from validation.stats import same
from validation.trace import Trace

F = 1e6
STATION_EVENTS = ("OTP_ARRIVAL", "PROFILE_QUERY", "PROFILE_QUERY_DONE")


def det(arrivals, **over):
    cfg = dict(A.BASE)
    cfg.update(over)
    tr = Trace()
    res = N.run(cfg, seed=1, warmup=0.0, end=5.0, deterministic=True, arrivals=arrivals, trace=tr)
    return res, tr


def routes(tr):
    r = {}
    for t, etype, snd, rcv, payload in tr.rows:
        if etype in STATION_EVENTS and snd != rcv:
            r.setdefault(payload["req"].rid, []).append(rcv)
    return r


def req_objs(tr):
    return {payload["req"].rid: payload["req"] for *_, payload in tr.rows if "req" in payload}


def test_L1():
    res, tr = det([0.0], p=0, q=0)
    assert same(res["tresp"][0], 1 / 180 + 1 / 125 + 1 / 25)
    assert res["reqs"][0]["outcome"] == "done"
    assert routes(tr)[res["reqs"][0]["rid"]] == [1, 2, 4]
    assert tr.time_ok()


def test_L2():
    res, tr = det([0.0], p=1, q=0)
    assert same(res["tresp"][0], 1 / 180 + 2 / 125 + 1 / 30 + 1 / 25)
    assert res["reqs"][0]["n_query"] == 1
    assert routes(tr)[res["reqs"][0]["rid"]] == [1, 2, 3, 2, 4]
    assert tr.time_ok()
    fut = req_objs(tr)[res["reqs"][0]["rid"]].profile_fut
    assert fut.done() and not fut.cancelled()


def test_L3():
    res, tr = det([0.0], p=0, q=1)
    q0 = res["reqs"][0]
    assert q0["outcome"] == "expired"
    assert q0["n_delivery"] == 8
    assert same(res["st"][4]["busy_time"], 0.32)
    assert routes(tr)[res["reqs"][0]["rid"]] == [1, 2, 4]
    assert tr.time_ok()


def test_H1():
    res, tr = det([0.0, 0.0, 0.35], p=0, q=0, mu1=2.5, k1=2, mu2=F, mu3=F, mu4=F)
    assert res["n_rej"] == 0
    assert all(q["outcome"] == "expired" for q in res["reqs"])
    assert same(res["st"][1]["busy_time"], 0.8)
    assert all(q["n_dispatch"] == 0 for q in res["reqs"])
    assert tr.time_ok()


def test_H2():
    res, tr = det([0.0, 0.0], p=0, q=0, c2=1, mu2=2.5, mu1=F, mu3=F, mu4=F)
    assert all(q["outcome"] == "expired" for q in res["reqs"])
    assert same(res["st"][2]["busy_time"], 0.4)
    assert all(q["n_delivery"] == 0 for q in res["reqs"])
    assert tr.time_ok()


def test_H3():
    res, tr = det([0.0, 0.0], p=1, q=0, c3=1, mu3=2.5, mu1=F, mu2=F, mu4=F)
    assert all(q["outcome"] == "expired" for q in res["reqs"])
    assert same(res["st"][3]["busy_time"], 0.4)
    assert all(q["n_dispatch"] == 1 for q in res["reqs"])
    assert tr.time_ok()
    # hết hạn ở Trạm 3 thì future của truy vấn hồ sơ phải bị hủy
    assert all(r.profile_fut.cancelled() for r in req_objs(tr).values())


def test_H4():
    res, tr = det([0.0, 0.0, 0.0], p=0, q=0, c4=1, mu4=4, mu1=F, mu2=F, mu3=F)
    assert [q["outcome"] for q in res["reqs"]] == ["done", "expired", "expired"]
    assert same(res["st"][4]["busy_time"], 0.5)
    assert [q["n_delivery"] for q in res["reqs"]] == [1, 1, 0]
    # tính tay 3 x 0.25 + 2 x 0.05 + 1 x 0.2 = 1.05; ba trạm trước phục vụ 1/F nên yêu cầu tới T4 lúc 2/F, 3/F, 4/F -> bớt 5/F
    assert same(res["st"][4]["area_n"], 1.05 - 5 / F)
    assert tr.time_ok()


def test_H6():
    res, tr = det([0.0], p=0, q=0, tau=1 / 180 + 1 / 125 + 1 / 25)
    assert res["reqs"][0]["outcome"] == "expired"
    assert res["n_done"] == 0
    assert tr.time_ok()


@pytest.fixture(scope="module")
def poisson_run():
    tr = Trace()
    res = N.run(dict(A.BASE), seed=7, warmup=5.0, end=60.0, trace=tr)
    return res, tr


def test_B1_conservation(poisson_run):
    res, _ = poisson_run
    assert res["n_arr"] == res["n_rej"] + res["n_exp"] + res["n_done"] + res["n_in_sys"]


def test_B2_psucc(poisson_run):
    res, _ = poisson_run
    f = N.finished_rates(res)
    assert same(f["Psucc"], (1 - f["Ploss"]) * (1 - f["Pexp"]))


def test_routes_poisson(poisson_run):
    res, tr = poisson_run
    assert tr.time_ok()
    r = routes(tr)
    for q in res["reqs"]:
        path = " ".join(map(str, r.get(q["rid"], [])))
        if q["outcome"] == "done":
            assert re.fullmatch(r"1 2( 3 2)? 4", path), (q["rid"], path)
            assert path.count("3") == q["n_query"]
        elif q["outcome"] == "rejected":
            assert path == "1"

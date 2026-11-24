from validation import analytic as A
from validation.stats import same


def test_stable_limit_c4_6():
    assert A.network(dict(A.BASE, lam=127))["stable"]
    assert not A.network(dict(A.BASE, lam=128))["stable"]


def test_mmc_c1_is_mm1():
    assert same(A.mmc(8, 10, 1)["W"], A.mm1(8, 10)["W"])
    assert same(A.mmc(8, 10, 1)["L"], A.mm1(8, 10)["L"])


def test_mm1k_big_k_is_mm1():
    assert same(A.mm1k(8, 10, 500)["W"], A.mm1(8, 10)["W"])
    assert same(A.mm1k(8, 10, 500)["L"], A.mm1(8, 10)["L"])


def test_mm1k_rho_1():
    r = A.mm1k(10, 10, 5)
    assert same(r["Ploss"], 1 / 6)
    assert same(r["L"], 2.5)


def test_mmck_c1_is_mm1k():
    a = A.mmck(8, 10, 1, 5)
    b = A.mm1k(8, 10, 5)
    for k in ("Ploss", "L", "W", "U"):
        assert same(a[k], b[k])


def test_erlang_b_is_mmck():
    assert same(A.erlang_b(20, 10, 3)["Ploss"], A.mmck(20, 10, 3, 3)["Ploss"])
    assert same(A.erlang_b(20, 10, 3)["L"], A.mmck(20, 10, 3, 3)["L"])


def test_base_values():
    r = A.network(A.BASE)
    assert abs(r["U4"] - 0.6274) < 1e-4
    assert abs(r["ET"] * 1000 - 89.37) < 0.01

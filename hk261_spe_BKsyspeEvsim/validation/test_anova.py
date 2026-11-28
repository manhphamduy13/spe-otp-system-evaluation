import math
import random

from apps.run_experiments import compute_anova_2x2


def test_anova_2x2_identity_and_residuals():
    rng = random.Random(3)
    cells = {(i, j): [{"y": 10 + 5 * i + 2 * j + 3 * i * j + rng.gauss(0, 1)} for _ in range(6)]
             for i in (0, 1) for j in (0, 1)}
    for log in (False, True):
        row, resid = compute_anova_2x2(cells, "y", log=log)
        ys = [math.log(r["y"]) if log else r["y"] for runs in cells.values() for r in runs]
        g = sum(ys) / len(ys)
        assert math.isclose(row["SST"], sum((v - g) ** 2 for v in ys), rel_tol=1e-6)
        assert len(resid) == 24
        for k in cells:
            assert abs(sum(e["residual"] for e in resid if (e["cell_i"], e["cell_j"]) == k)) < 1e-6
    assert compute_anova_2x2({k: [{"y": 0.0}, {"y": 1.0}] for k in cells}, "y", log=True) is None

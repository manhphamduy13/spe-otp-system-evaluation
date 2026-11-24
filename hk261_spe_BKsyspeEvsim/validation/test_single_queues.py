import pytest

from validation.run_single_queues import CFGS, check


@pytest.mark.parametrize("cfg", CFGS, ids=[c[0] for c in CFGS])
def test_single_queue(cfg):
    rows = check(cfg)
    bad = [(r[1], r[2], r[3], r[4], r[5]) for r in rows if not r[7]]
    assert bad == []

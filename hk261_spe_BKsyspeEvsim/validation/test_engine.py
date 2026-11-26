import random

import bkitevsim.core
from bkitevsim.core import Event, BkSysLogicalProcess
from bkitevsim.queues import LadderQueue
from bkitevsim.dispatchers import SequentialEventDispatcher

from validation.trace import Trace


def pop_all(q):
    out = []
    while not q.is_empty():
        out.append(q.pop())
    return out


def is_sorted(ts):
    return all(ts[i] <= ts[i + 1] for i in range(len(ts) - 1))


def test_order_random():
    rng = random.Random(1)
    q = LadderQueue(bucket_width=1.0)
    for i in range(10000):
        q.push(Event(rng.uniform(0, 1000), 0, 0, "E"))
    ts = [e.timestamp for e in pop_all(q)]
    assert len(ts) == 10000
    assert is_sorted(ts)


def test_same_time_fifo():
    q = LadderQueue(bucket_width=1.0)
    for i in range(10):
        q.push(Event(7.0, 0, 0, "X"))
        q.push(Event(5.0, 0, 0, "A%d" % i))
        q.push(Event(3.0, 0, 0, "Y"))
    got = [e.event_type for e in pop_all(q) if e.timestamp == 5.0]
    assert got == ["A%d" % i for i in range(10)]


class Ticker(BkSysLogicalProcess):
    def __init__(self, lp_id, step=1.0, n_max=20, back_at=None):
        super().__init__(lp_id)
        self.step = step
        self.n_max = n_max
        self.back_at = back_at
        self.seen = []
        self.done = False

    def initialize(self):
        self.send_event(Event(self.step, self.lp_id, self.lp_id, "TICK"))

    def handle_event(self, e):
        self.seen.append((e.timestamp, self.local_virt_time))
        n = len(self.seen)
        if n >= self.n_max:
            return
        if n == self.back_at:
            t = e.timestamp - self.step / 2
        else:
            t = e.timestamp + self.step
        self.send_event(Event(t, self.lp_id, self.lp_id, "TICK"))

    def finalize(self):
        self.done = True


def test_dispatcher():
    d = SequentialEventDispatcher(end_time=10.0, bucket_width=0.1)
    lp = Ticker(0, step=1.0, n_max=20)
    d.register_lp(lp)
    d.run()
    ts = [t for t, _ in lp.seen]
    assert ts == [float(i) for i in range(1, 11)]
    assert all(t == lvt for t, lvt in lp.seen)
    assert lp.done


def test_past_event():
    d = SequentialEventDispatcher(end_time=100.0, bucket_width=0.1)
    lp = Ticker(0, step=1.0, n_max=5, back_at=3)
    d.register_lp(lp)
    tr = Trace()
    tr.attach([lp])
    d.run()
    assert [r[0] for r in tr.rows] == [1.0, 2.0, 3.0, 2.5, 3.5]
    assert not tr.time_ok()
    assert tr.time_errors() == [3]

import random
from collections import deque

import bkitevsim.core
from bkitevsim.core import Event, BkSysLogicalProcess
from bkitevsim.dispatchers import SequentialEventDispatcher

from validation.stats import lp_seed

SRC, Q = 0, 1


class SrcLP(BkSysLogicalProcess):
    def __init__(self, lam, seed):
        super().__init__(SRC)
        self.lam = lam
        self.rng = random.Random(lp_seed(seed, SRC))

    def initialize(self):
        self.send_event(Event(self.rng.expovariate(self.lam), SRC, SRC, "GEN"))

    def handle_event(self, e):
        t = e.timestamp
        self.send_event(Event(t, SRC, Q, "ARR"))
        self.send_event(Event(t + self.rng.expovariate(self.lam), SRC, SRC, "GEN"))


class QLP(BkSysLogicalProcess):
    # c = None: vô số máy chủ (M/M/inf); k = None: không giới hạn sức chứa
    def __init__(self, mu, c, k, seed, warmup, end, keep_n=False):
        super().__init__(Q)
        self.mu = mu
        self.c = c
        self.k = k
        self.rng = random.Random(lp_seed(seed, Q))
        self.warmup = warmup
        self.end = end

        self.n = 0
        self.busy = 0
        self.wait = deque()
        self.last_t = 0.0

        self.n_arr = 0
        self.n_rej = 0
        self.area_n = 0.0
        self.busy_time = 0.0
        self.n_done = 0
        self.sum_soj = 0.0

        self.keep_n = keep_n
        self.n_log = []

    def initialize(self):
        pass

    def _move(self, t):
        # chỉ cộng phần thời gian sau warmup
        a = max(self.last_t, self.warmup)
        if t > a:
            self.area_n += self.n * (t - a)
            self.busy_time += self.busy * (t - a)
        self.last_t = t

    def _start(self, t, t_arr):
        self.busy += 1
        self.send_event(Event(t + self.rng.expovariate(self.mu), Q, Q, "DONE", t_arr))

    def handle_event(self, e):
        t = e.timestamp
        self._move(t)
        if e.event_type == "ARR":
            if t >= self.warmup:
                self.n_arr += 1
            if self.k is not None and self.n >= self.k:
                if t >= self.warmup:
                    self.n_rej += 1
                return
            self.n += 1
            if self.c is None or self.busy < self.c:
                self._start(t, t)
            else:
                self.wait.append(t)
        elif e.event_type == "DONE":
            t_arr = e.payload
            self.n -= 1
            if t_arr >= self.warmup:
                self.n_done += 1
                self.sum_soj += t - t_arr
            self.busy -= 1
            if self.wait:
                self._start(t, self.wait.popleft())
        if self.keep_n:
            self.n_log.append((t, self.n))

    def finalize(self):
        self._move(self.end)


def run_once(lam, mu, c, k, seed, warmup, end, keep_n=False):
    d = SequentialEventDispatcher(end_time=end, bucket_width=end / 1000)
    src = SrcLP(lam, seed)
    q = QLP(mu, c, k, seed, warmup, end, keep_n)
    d.register_lp(src)
    d.register_lp(q)
    d.run()

    T = end - warmup
    r = {
        "L": q.area_n / T,
        "W": q.sum_soj / q.n_done if q.n_done else float("nan"),
        "lam_eff": (q.n_arr - q.n_rej) / T,
        "Ploss": q.n_rej / q.n_arr if q.n_arr else float("nan"),
        "n_arr": q.n_arr,
    }
    if c is not None:
        r["U"] = q.busy_time / (c * T)
    if keep_n:
        r["n_log"] = q.n_log
    return r

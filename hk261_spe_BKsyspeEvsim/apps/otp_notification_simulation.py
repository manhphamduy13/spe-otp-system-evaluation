#
# OTP Asynchronous Queueing Simulation 
#
"""
Asynchronous OTP and Notification Queueing System Simulation.
Implements five Logical Processes (IDs 0..4) built on BkSysLogicalProcess:
- SourceLP (0): Poisson or deterministic arrivals, unique request IDs, n_arr/n_rej/n_exp
- GatewayLP (1): M/M/1/K1 finite-capacity queue, admission/rejection, TTL scheduling, cancellation
- DispatcherLP (2): M/M/c2 shared queue with c2 workers, first/second pass, Future coordination
- ProfileStoreLP (3): M/M/c3 connection pool, profile lookup, cooperative cancellation
- DeliveryLP (4): M/M/c4 delivery channels, Bernoulli failure q, unbounded retry, n_done/tresp
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import math
import random
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Any, Deque, Dict, List, Optional

from bkitevsim.core import (
    BkSysCoLogicalProcess,
    BkSysFuture,
    BkSysLogicalProcess,
    BkSysLogicalProcessState,
    Event,
    Simulation,
    SimulationOptions,
)
from bkitevsim.core.logical_coProcess import CANCELLED_ERROR
from bkitevsim.dispatchers import SequentialEventDispatcher

logger = logging.getLogger(__name__)

# Owner loop for BkSysFuture objects. It is never run: DispatcherLP steps its coroutines by hand
# inside the sequential dispatcher, so virtual time stays under the simulation engine.
_FUTURE_LOOP = asyncio.new_event_loop()

"""Discrete events."""
class OtpEventType(str, Enum):

    WARMUP_DONE = "WARMUP_DONE"
    NEXT_ARRIVAL = "NEXT_ARRIVAL"
    ARRIVAL = "OTP_ARRIVAL"
    GATEWAY_SERVICE_DONE = "GATEWAY_SERVICE_DONE"
    GATEWAY_REJECTED = "GATEWAY_REJECTED"
    TIMEOUT = "OTP_TIMEOUT"
    DISPATCH_FIRST_DONE = "DISPATCH_FIRST_DONE"
    PROFILE_QUERY = "PROFILE_QUERY"
    PROFILE_QUERY_DONE = "PROFILE_QUERY_DONE"
    DISPATCH_SECOND_DONE = "DISPATCH_SECOND_DONE"
    DELIVERY_SERVICE_DONE = "DELIVERY_SERVICE_DONE"
    DELIVERY_RETRY = "DELIVERY_RETRY"

"""Request states."""
class RequestState(str, Enum):

    ALIVE = "alive"
    DONE = "done"
    EXPIRED = "expired"
    REJECTED = "rejected"

"""Workload and experiment configuration illustrated in Table 6 pdf."""
@dataclass
class NetworkConfig:

    lam: float = 80.0
    p: float = 0.40
    q: float = 0.15
    tau_dl: float = 0.300
    k1: int = 15
    mu1: float = 180.0
    c2: int = 2
    mu2: float = 125.0
    c3: int = 4
    mu3: float = 30.0
    c4: int = 6
    mu4: float = 25.0

    use_ttl: bool = True
    memoryless_routing: bool = False
    deterministic: bool = False
    arrivals: Optional[List[float]] = None
    warmup: float = 5.0
    end: float = 50.0
    seed: int = 202601

    @property
    def end_time(self) -> float:
        return self.end

"""Request object passed by reference inside Event.payload."""
@dataclass
class Req:

    rid: int
    t_arr: float
    state: RequestState = RequestState.ALIVE
    loc: int = 1
    dispatch_count: int = 0
    queried: bool = False
    query_count: int = 0
    attempts: int = 0

    t_acc: Optional[float] = None
    deadline: Optional[float] = None
    t_end: Optional[float] = None
    in_flight_profile: bool = False
    profile_fut: Optional[BkSysFuture] = None
    _station_enter_t: Optional[float] = None

    @property
    def is_alive(self) -> bool:
        return self.state == RequestState.ALIVE

"""Per-station queueing statistics via the post-warmup measurement."""
@dataclass
class StationStats:

    busy_time: float = 0.0
    area_n: float = 0.0
    n_visit: int = 0
    sum_sojourn: float = 0.0
    last_area_t: float = 0.0
    initialized_at_warmup: bool = False

"""Base helper for warm-up reset, station area_n integration, and cancellation."""
class _BaseOtpLP(BkSysLogicalProcess):


    def __init__(self, lp_id: int, cfg: NetworkConfig, rng: random.Random):
        super().__init__(lp_id, BkSysLogicalProcessState())
        self.cfg = cfg
        self.rng = rng
        self.sim: Optional[Simulation] = None
        self._warmup_reset_done: bool = False

    def _schedule_warmup_done(self) -> None:
        if self.cfg.warmup > 0.0 and self.cfg.warmup <= self.cfg.end:
            self.send_event(
                Event(
                    timestamp=float(self.cfg.warmup),
                    sender_id=self.lp_id,
                    receiver_id=self.lp_id,
                    event_type=OtpEventType.WARMUP_DONE.value,
                    payload={},
                )
            )
        elif self.cfg.warmup <= 0.0:
            self._apply_warmup_reset(0.0)

    def initialize(self) -> None:
        self._schedule_warmup_done()

    def cancel_request(self, req: Req, now: float) -> None:
        pass

    def _sample_exp(self, rate: float) -> float:
        if rate <= 0.0:
            raise ValueError("Arrival rate must be positive")
        if self.cfg.deterministic:
            return 1.0 / rate
        u = self.rng.random()
        while u <= 0.0:
            u = self.rng.random()
        return -math.log(u) / rate

    def _sample_bernoulli(self, prob: float) -> bool:
        if prob <= 0.0:
            return False
        if prob >= 1.0:
            return True
        return self.rng.random() < prob

    def _apply_warmup_reset(self, now: float) -> None:
        if self._warmup_reset_done:
            return
        self._warmup_reset_done = True
        self._reset_for_warmup(now)

    def _on_virtual_time_tick(self, now: float) -> None:
        if not self._warmup_reset_done and now >= self.cfg.warmup:
            self._apply_warmup_reset(now)

    def _reset_for_warmup(self, now: float) -> None:
        pass

    def _accumulate_area(self, st: StationStats, n_in_station: int, now: float) -> None:
        if not st.initialized_at_warmup:
            st.last_area_t = now
            st.initialized_at_warmup = True
            return
        if now >= self.cfg.warmup:
            start = max(st.last_area_t, self.cfg.warmup)
            stop = min(now, self.cfg.end)  # the drain phase after end is not part of the window
            if stop > start:
                st.area_n += n_in_station * (stop - start)
        st.last_area_t = now

    def _add_busy(self, st: StationStats, start_t: float, end_t: float) -> None:
        end_t = min(end_t, self.cfg.end)  # clip the drain phase, as in _accumulate_area
        if end_t <= start_t:
            return
        if end_t <= self.cfg.warmup:
            return
        effective_start = max(start_t, self.cfg.warmup)
        if end_t > effective_start:
            st.busy_time += end_t - effective_start

    def _record_sojourn(self, st: StationStats, req: Req, exit_t: float) -> None:
        if req._station_enter_t is not None and exit_t >= req._station_enter_t:
            if req.t_arr >= self.cfg.warmup:
                st.sum_sojourn += exit_t - req._station_enter_t
            req._station_enter_t = None

"""LP 0: Generates Poisson or fixed arrival stream and records n_arr, n_rej, n_exp."""
class SourceLP(_BaseOtpLP):

    def __init__(self, lp_id: int, cfg: NetworkConfig, rng: random.Random, gateway_id: int = 1):
        super().__init__(lp_id, cfg, rng)
        self.gateway_id = gateway_id
        self._next_rid = 1
        self.n_arr: int = 0
        self.n_rej: int = 0
        self.n_exp: int = 0
        self.all_reqs: List[Req] = []

    def initialize(self) -> None:
        super().initialize()
        if self.cfg.arrivals is not None:
            for t in self.cfg.arrivals:
                if t <= self.cfg.end:
                    self.send_event(
                        Event(
                            timestamp=float(t),
                            sender_id=self.lp_id,
                            receiver_id=self.lp_id,
                            event_type=OtpEventType.NEXT_ARRIVAL.value,
                            payload={},
                        )
                    )
        else:
            first_t = self._sample_exp(self.cfg.lam)
            if first_t <= self.cfg.end:
                self.send_event(
                    Event(
                        timestamp=first_t,
                        sender_id=self.lp_id,
                        receiver_id=self.lp_id,
                        event_type=OtpEventType.NEXT_ARRIVAL.value,
                        payload={},
                    )
                )

    def _reset_for_warmup(self, now: float) -> None:
        self.n_arr = 0
        self.n_rej = 0
        self.n_exp = 0

    def _emit_request(self, now: float) -> None:
        if now > self.cfg.end:
            return
        req = Req(rid=self._next_rid, t_arr=now, state=RequestState.ALIVE, loc=self.gateway_id)
        self._next_rid += 1
        self.all_reqs.append(req)
        if now >= self.cfg.warmup:
            self.n_arr += 1

        self.send_event(
            Event(
                timestamp=now,
                sender_id=self.lp_id,
                receiver_id=self.gateway_id,
                event_type=OtpEventType.ARRIVAL.value,
                payload={"req": req},
            )
        )

        if self.cfg.arrivals is None:
            next_t = now + self._sample_exp(self.cfg.lam)
            if next_t <= self.cfg.end:
                self.send_event(
                    Event(
                        timestamp=next_t,
                        sender_id=self.lp_id,
                        receiver_id=self.lp_id,
                        event_type=OtpEventType.NEXT_ARRIVAL.value,
                        payload={},
                    )
                )

    def handle_event(self, event: Event) -> None:
        self.local_virt_time = event.timestamp
        etype = event.event_type

        if etype == OtpEventType.WARMUP_DONE.value:
            self._apply_warmup_reset(event.timestamp)
            return

        self._on_virtual_time_tick(event.timestamp)

        if etype == OtpEventType.NEXT_ARRIVAL.value:
            self._emit_request(event.timestamp)
        elif etype == OtpEventType.GATEWAY_REJECTED.value:
            req: Req = event.payload["req"]
            if req.t_arr >= self.cfg.warmup:
                self.n_rej += 1
        elif etype == OtpEventType.TIMEOUT.value:
            req: Req = event.payload["req"]
            if req.t_arr >= self.cfg.warmup:
                self.n_exp += 1

    def finalize(self) -> None:
        pass

    def get_statistics(self) -> Dict[str, Any]:
        return {
            "lp_id": self.lp_id,
            "n_arr": self.n_arr,
            "n_rej": self.n_rej,
            "n_exp": self.n_exp,
            "total_generated": len(self.all_reqs),
        }

"""LP 1: Station 1 M/M/1/K1 admission, timeout scheduling, and cooperative cancellation."""
class GatewayLP(_BaseOtpLP):

    def __init__(
        self,
        lp_id: int,
        cfg: NetworkConfig,
        rng: random.Random,
        source_id: int = 0,
        dispatcher_id: int = 2,
    ):
        super().__init__(lp_id, cfg, rng)
        self.source_id = source_id
        self.dispatcher_id = dispatcher_id
        self.queue: Deque[Req] = deque()
        self.active_req: Optional[Req] = None
        self.srv_start: Optional[float] = None
        self.stats = StationStats()

    @property
    def occupancy(self) -> int:
        return (1 if self.active_req is not None else 0) + len(self.queue)

    def _reset_for_warmup(self, now: float) -> None:
        self.stats = StationStats(last_area_t=now, initialized_at_warmup=True)

    def _remove_from_queue(self, req: Req) -> bool:
        try:
            self.queue.remove(req)
            return True
        except ValueError:
            return False

    def cancel_request(self, req: Req, now: float) -> None:
        """Called directly on the LP currently holding req when timeout triggers."""
        removed = self._remove_from_queue(req)
        if removed:
            self._record_sojourn(self.stats, req, now)#)

    def handle_event(self, event: Event) -> None:
        now = event.timestamp
        self.local_virt_time = now
        etype = event.event_type

        if etype == OtpEventType.WARMUP_DONE.value:
            self._apply_warmup_reset(now)
            return

        self._on_virtual_time_tick(now)

        if etype == OtpEventType.ARRIVAL.value:
            req: Req = event.payload["req"]
            self._accumulate_area(self.stats, self.occupancy, now)
            if self.occupancy >= self.cfg.k1:
                req.state = RequestState.REJECTED
                req.t_end = now
                self.send_event(
                    Event(
                        timestamp=now,
                        sender_id=self.lp_id,
                        receiver_id=self.source_id,
                        event_type=OtpEventType.GATEWAY_REJECTED.value,
                        payload={"req": req},
                    )
                )
                return

            req.t_acc = now
            req.loc = self.lp_id
            req._station_enter_t = now
            if req.t_arr >= self.cfg.warmup:
                self.stats.n_visit += 1

            if self.cfg.use_ttl:
                req.deadline = now + self.cfg.tau_dl
                self.send_event(
                    Event(
                        timestamp=req.deadline,
                        sender_id=self.lp_id,
                        receiver_id=self.lp_id,
                        event_type=OtpEventType.TIMEOUT.value,
                        payload={"req": req},
                    )
                )

            if self.active_req is None:
                self._start_service(req, now)
            else:
                self.queue.append(req)

        elif etype == OtpEventType.GATEWAY_SERVICE_DONE.value:
            req = event.payload["req"]
            self._accumulate_area(self.stats, self.occupancy, now)
            if self.active_req is req and self.srv_start is not None:
                self._add_busy(self.stats, self.srv_start, now)
                self._record_sojourn(self.stats, req, now)
                self.active_req = None
                self.srv_start = None

                expired_now = (
                    self.cfg.use_ttl
                    and req.deadline is not None
                    and now >= req.deadline
                )
                if req.is_alive and not expired_now:
                    req.loc = self.dispatcher_id
                    self.send_event(
                        Event(
                            timestamp=now,
                            sender_id=self.lp_id,
                            receiver_id=self.dispatcher_id,
                            event_type=OtpEventType.ARRIVAL.value,
                            payload={"req": req, "pass": 1},
                        )
                    )

            self._drain_queue(now)

        elif etype == OtpEventType.TIMEOUT.value:
            req = event.payload["req"]
            self._accumulate_area(self.stats, self.occupancy, now)
            if not req.is_alive:
                return
            req.state = RequestState.EXPIRED
            req.t_end = req.deadline if req.deadline is not None else now
            holder_id = req.loc
            if self.sim is not None:
                holder = self.sim.get_lp(holder_id)
                if holder is not None and hasattr(holder, "cancel_request"):
                    holder.cancel_request(req, now)
            self.send_event(
                Event(
                    timestamp=now,
                    sender_id=self.lp_id,
                    receiver_id=self.source_id,
                    event_type=OtpEventType.TIMEOUT.value,
                    payload={"req": req},
                )
            )

    def _start_service(self, req: Req, now: float) -> None:
        self.active_req = req
        self.srv_start = now
        done_t = now + self._sample_exp(self.cfg.mu1)
        self.send_event(
            Event(
                timestamp=done_t,
                sender_id=self.lp_id,
                receiver_id=self.lp_id,
                event_type=OtpEventType.GATEWAY_SERVICE_DONE.value,
                payload={"req": req},
            )
        )

    def _drain_queue(self, now: float) -> None:
        while self.active_req is None and self.queue:
            nxt = self.queue.popleft()
            if nxt.is_alive:
                self._start_service(nxt, now)
                break

    def finalize(self) -> None:
        end_t = max(self.local_virt_time, self.cfg.end, self.cfg.warmup)
        if self.active_req is not None and self.srv_start is not None:
            self._add_busy(self.stats, self.srv_start, end_t)
        self._accumulate_area(self.stats, self.occupancy, end_t)

    def get_statistics(self) -> Dict[str, Any]:
        return {
            "lp_id": self.lp_id,
            "busy_time": self.stats.busy_time,
            "area_n": self.stats.area_n,
            "n_visit": self.stats.n_visit,
            "sum_sojourn": self.stats.sum_sojourn,
        }


@dataclass
class _DispatchItem:
    req: Req
    pass_num: int

"""LP 2: Station 2 M/M/c2 shared queue, first/second pass, Future & immediate worker release.

On a cache miss the first pass creates a BkSysFuture, sends PROFILE_QUERY, releases the worker
and suspends a coroutine on `await future`. ProfileStoreLP calls set_result (or cancel on
expiry); the coroutine then resumes and queues the second pass.
"""
class DispatcherLP(_BaseOtpLP, BkSysCoLogicalProcess):

    def __init__(
        self,
        lp_id: int,
        cfg: NetworkConfig,
        rng: random.Random,
        profile_id: int = 3,
        delivery_id: int = 4,
    ):
        super().__init__(lp_id, cfg, rng)
        self.profile_id = profile_id
        self.delivery_id = delivery_id
        self.queue: Deque[_DispatchItem] = deque()
        self.busy_workers: Dict[int, tuple[Req, int, float]] = {}
        self._waiting: Dict[int, Any] = {}  # rid -> coroutine suspended on req.profile_fut
        self.stats = StationStats()

    @property
    def _n_in_station(self) -> int:
        return len(self.busy_workers) + len(self.queue)

    def _reset_for_warmup(self, now: float) -> None:
        self.stats = StationStats(last_area_t=now, initialized_at_warmup=True)

    def _free_worker(self) -> Optional[int]:
        for i in range(self.cfg.c2):
            if i not in self.busy_workers:
                return i
        return None

    def cancel_request(self, req: Req, now: float) -> None:
        self._accumulate_area(self.stats, self._n_in_station, now)
        self.queue = deque(item for item in self.queue if item.req is not req)
        if req.profile_fut is not None:
            req.profile_fut.cancel()  # no-op if the store already resolved it
        self.resume_profile_wait(req)

    async def _await_profile(self, req: Req) -> None:
        try:
            await req.profile_fut
        except CANCELLED_ERROR:
            return  # request expired while the query was at Station 3
        if req.is_alive:
            self._enqueue_or_start(req, pass_num=2, now=self.local_virt_time)

    def resume_profile_wait(self, req: Req) -> None:
        """Step the coroutine awaiting req.profile_fut once it is resolved or cancelled."""
        coro = self._waiting.pop(req.rid, None)
        if coro is None:
            return
        try:
            coro.send(None)
        except StopIteration:
            pass

    def _enqueue_or_start(self, req: Req, pass_num: int, now: float) -> None:
        req.loc = self.lp_id
        if req._station_enter_t is None:
            req._station_enter_t = now
        if req.t_arr >= self.cfg.warmup:
            self.stats.n_visit += 1

        w_idx = self._free_worker()
        if w_idx is not None:
            self._start_worker(w_idx, req, pass_num, now)
        else:
            self.queue.append(_DispatchItem(req=req, pass_num=pass_num))

    def _start_worker(self, worker_idx: int, req: Req, pass_num: int, now: float) -> None:
        self.busy_workers[worker_idx] = (req, pass_num, now)
        done_t = now + self._sample_exp(self.cfg.mu2)
        etype = (
            OtpEventType.DISPATCH_FIRST_DONE.value
            if pass_num == 1
            else OtpEventType.DISPATCH_SECOND_DONE.value
        )
        self.send_event(
            Event(
                timestamp=done_t,
                sender_id=self.lp_id,
                receiver_id=self.lp_id,
                event_type=etype,
                payload={"req": req, "worker_idx": worker_idx, "pass": pass_num},
            )
        )

    def _release_worker(self, worker_idx: int, now: float) -> None:
        entry = self.busy_workers.pop(worker_idx, None)
        if entry is not None:
            _, _, start_t = entry
            self._add_busy(self.stats, start_t, now)

        while worker_idx not in self.busy_workers and self.queue:
            nxt = self.queue.popleft()
            if nxt.req.is_alive:
                self._start_worker(worker_idx, nxt.req, nxt.pass_num, now)
                break

    def _route_after_dispatch(self, req: Req, now: float, pass_num: int) -> None:
        if not req.is_alive:
            return
        if self.cfg.use_ttl and req.deadline is not None and now >= req.deadline:
            return

        if self.cfg.memoryless_routing:
            r_prob = self.cfg.p / (1.0 + self.cfg.p)
            if self._sample_bernoulli(r_prob):
                self._send_profile_query(req, now)
            else:
                self._forward_delivery(req, now)
            return

        if pass_num == 1:
            cache_miss = self._sample_bernoulli(self.cfg.p)
            if cache_miss and not req.queried and not req.in_flight_profile:
                self._send_profile_query(req, now)
            else:
                self._forward_delivery(req, now)
        else:
            self._forward_delivery(req, now)

    def _send_profile_query(self, req: Req, now: float) -> None:
        self._record_sojourn(self.stats, req, now)
        req.queried = True
        req.query_count += 1
        req.in_flight_profile = True
        req.loc = self.profile_id
        req.profile_fut = BkSysFuture(loop=_FUTURE_LOOP)
        coro = self._await_profile(req)
        coro.send(None)  # run up to `await req.profile_fut`
        self._waiting[req.rid] = coro
        self.send_event(
            Event(
                timestamp=now,
                sender_id=self.lp_id,
                receiver_id=self.profile_id,
                event_type=OtpEventType.PROFILE_QUERY.value,
                payload={"req": req},
            )
        )

    def _forward_delivery(self, req: Req, now: float) -> None:
        self._record_sojourn(self.stats, req, now)
        req.loc = self.delivery_id
        self.send_event(
            Event(
                timestamp=now,
                sender_id=self.lp_id,
                receiver_id=self.delivery_id,
                event_type=OtpEventType.ARRIVAL.value,
                payload={"req": req},
            )
        )

    def handle_event(self, event: Event) -> None:
        now = event.timestamp
        self.local_virt_time = now
        etype = event.event_type

        if etype == OtpEventType.WARMUP_DONE.value:
            self._apply_warmup_reset(now)
            return

        self._on_virtual_time_tick(now)
        self._accumulate_area(self.stats, self._n_in_station, now)

        if etype == OtpEventType.ARRIVAL.value:
            req: Req = event.payload["req"]
            if not req.is_alive:
                return
            pass_num = int(event.payload.get("pass", 1))
            self._enqueue_or_start(req, pass_num, now)

        elif etype == OtpEventType.DISPATCH_FIRST_DONE.value:
            req = event.payload["req"]
            w_idx = int(event.payload["worker_idx"])
            req.dispatch_count += 1
            if req.is_alive:
                self._route_after_dispatch(req, now, pass_num=1)
            self._release_worker(w_idx, now)

        elif etype == OtpEventType.PROFILE_QUERY_DONE.value:
            # wake-up: ProfileStoreLP has already called set_result on req.profile_fut
            req = event.payload["req"]
            req.in_flight_profile = False
            self.resume_profile_wait(req)

        elif etype == OtpEventType.DISPATCH_SECOND_DONE.value:
            req = event.payload["req"]
            w_idx = int(event.payload["worker_idx"])
            req.dispatch_count += 1
            if req.is_alive:
                self._route_after_dispatch(req, now, pass_num=2)
            self._release_worker(w_idx, now)

    def finalize(self) -> None:
        end_t = max(self.local_virt_time, self.cfg.end, self.cfg.warmup)
        for _, _, start_t in self.busy_workers.values():
            self._add_busy(self.stats, start_t, end_t)
        self._accumulate_area(self.stats, self._n_in_station, end_t)

    def get_statistics(self) -> Dict[str, Any]:
        return {
            "lp_id": self.lp_id,
            "busy_time": self.stats.busy_time,
            "area_n": self.stats.area_n,
            "n_visit": self.stats.n_visit,
            "sum_sojourn": self.stats.sum_sojourn,
        }

"""LP 3: Station 3 M/M/c3 connection pool returning profiles and waking Dispatcher."""
class ProfileStoreLP(_BaseOtpLP):

    def __init__(
        self,
        lp_id: int,
        cfg: NetworkConfig,
        rng: random.Random,
        dispatcher_id: int = 2,
    ):
        super().__init__(lp_id, cfg, rng)
        self.dispatcher_id = dispatcher_id
        self.queue: Deque[Req] = deque()
        self.busy_conns: Dict[int, tuple[Req, float]] = {}
        self.stats = StationStats()

    @property
    def _n_in_station(self) -> int:
        return len(self.busy_conns) + len(self.queue)

    def _reset_for_warmup(self, now: float) -> None:
        self.stats = StationStats(last_area_t=now, initialized_at_warmup=True)

    def _free_conn(self) -> Optional[int]:
        for i in range(self.cfg.c3):
            if i not in self.busy_conns:
                return i
        return None

    def cancel_request(self, req: Req, now: float) -> None:
        self._accumulate_area(self.stats, self._n_in_station, now)
        self.queue = deque(r for r in self.queue if r is not req)
        # expiry at Station 3: cancel the pending lookup and wake the awaiting dispatcher coroutine
        if req.profile_fut is not None and req.profile_fut.cancel() and self.sim is not None:
            self.sim.get_lp(self.dispatcher_id).resume_profile_wait(req)

    def _start_conn(self, conn_idx: int, req: Req, now: float) -> None:
        self.busy_conns[conn_idx] = (req, now)
        done_t = now + self._sample_exp(self.cfg.mu3)
        self.send_event(
            Event(
                timestamp=done_t,
                sender_id=self.lp_id,
                receiver_id=self.lp_id,
                event_type=OtpEventType.PROFILE_QUERY_DONE.value,
                payload={"req": req, "conn_idx": conn_idx},
            )
        )

    def handle_event(self, event: Event) -> None:
        now = event.timestamp
        self.local_virt_time = now
        etype = event.event_type

        if etype == OtpEventType.WARMUP_DONE.value:
            self._apply_warmup_reset(now)
            return

        self._on_virtual_time_tick(now)
        self._accumulate_area(self.stats, self._n_in_station, now)

        if etype == OtpEventType.PROFILE_QUERY.value:
            req: Req = event.payload["req"]
            if not req.is_alive:
                return
            req.loc = self.lp_id
            if req._station_enter_t is None:
                req._station_enter_t = now
            if req.t_arr >= self.cfg.warmup:
                self.stats.n_visit += 1

            c_idx = self._free_conn()
            if c_idx is not None:
                self._start_conn(c_idx, req, now)
            else:
                self.queue.append(req)

        elif etype == OtpEventType.PROFILE_QUERY_DONE.value:
            req = event.payload["req"]
            c_idx = int(event.payload["conn_idx"])
            entry = self.busy_conns.pop(c_idx, None)
            if entry is not None:
                _, start_t = entry
                self._add_busy(self.stats, start_t, now)

            if req.is_alive:
                self._record_sojourn(self.stats, req, now)
                req.loc = self.dispatcher_id
                req.profile_fut.set_result({"rid": req.rid, "ok": True})
                self.send_event(
                    Event(
                        timestamp=now,
                        sender_id=self.lp_id,
                        receiver_id=self.dispatcher_id,
                        event_type=OtpEventType.PROFILE_QUERY_DONE.value,
                        payload={"req": req},
                    )
                )

            while c_idx not in self.busy_conns and self.queue:
                nxt = self.queue.popleft()
                if nxt.is_alive:
                    self._start_conn(c_idx, nxt, now)
                    break

    def finalize(self) -> None:
        end_t = max(self.local_virt_time, self.cfg.end, self.cfg.warmup)
        for _, start_t in self.busy_conns.values():
            self._add_busy(self.stats, start_t, end_t)
        self._accumulate_area(self.stats, self._n_in_station, end_t)

    def get_statistics(self) -> Dict[str, Any]:
        return {
            "lp_id": self.lp_id,
            "busy_time": self.stats.busy_time,
            "area_n": self.stats.area_n,
            "n_visit": self.stats.n_visit,
            "sum_sojourn": self.stats.sum_sojourn,
        }

"""LP 4: Station 4 M/M/c4 delivery channels with failure q, retry, n_done, and tresp."""
class DeliveryLP(_BaseOtpLP):

    def __init__(self, lp_id: int, cfg: NetworkConfig, rng: random.Random):
        super().__init__(lp_id, cfg, rng)
        self.queue: Deque[Req] = deque()
        self.busy_chs: Dict[int, tuple[Req, float]] = {}
        self.stats = StationStats()
        self.n_done: int = 0
        self.tresp: List[float] = []

    @property
    def _n_in_station(self) -> int:
        return len(self.busy_chs) + len(self.queue)

    def _reset_for_warmup(self, now: float) -> None:
        self.stats = StationStats(last_area_t=now, initialized_at_warmup=True)
        self.n_done = 0
        self.tresp = []

    def _free_ch(self) -> Optional[int]:
        for i in range(self.cfg.c4):
            if i not in self.busy_chs:
                return i
        return None

    def cancel_request(self, req: Req, now: float) -> None:
        self._accumulate_area(self.stats, self._n_in_station, now)
        self.queue = deque(r for r in self.queue if r is not req)

    def _start_ch(self, ch_idx: int, req: Req, now: float) -> None:
        req.attempts += 1
        self.busy_chs[ch_idx] = (req, now)
        done_t = now + self._sample_exp(self.cfg.mu4)
        self.send_event(
            Event(
                timestamp=done_t,
                sender_id=self.lp_id,
                receiver_id=self.lp_id,
                event_type=OtpEventType.DELIVERY_SERVICE_DONE.value,
                payload={"req": req, "ch_idx": ch_idx},
            )
        )

    def handle_event(self, event: Event) -> None:
        now = event.timestamp
        self.local_virt_time = now
        etype = event.event_type

        if etype == OtpEventType.WARMUP_DONE.value:
            self._apply_warmup_reset(now)
            return

        self._on_virtual_time_tick(now)
        self._accumulate_area(self.stats, self._n_in_station, now)

        if etype in (OtpEventType.ARRIVAL.value, OtpEventType.DELIVERY_RETRY.value):
            req: Req = event.payload["req"]
            if not req.is_alive:
                return
            req.loc = self.lp_id
            if req._station_enter_t is None:
                req._station_enter_t = now
            if etype == OtpEventType.ARRIVAL.value and req.t_arr >= self.cfg.warmup:
                self.stats.n_visit += 1

            ch_idx = self._free_ch()
            if ch_idx is not None:
                self._start_ch(ch_idx, req, now)
            else:
                self.queue.append(req)

        elif etype == OtpEventType.DELIVERY_SERVICE_DONE.value:
            req = event.payload["req"]
            ch_idx = int(event.payload["ch_idx"])
            entry = self.busy_chs.pop(ch_idx, None)
            if entry is not None:
                _, start_t = entry
                self._add_busy(self.stats, start_t, now)

            if req.is_alive:
                if self.cfg.use_ttl and req.deadline is not None and now >= req.deadline:
                    pass
                elif self._sample_bernoulli(self.cfg.q):
                    self.send_event(
                        Event(
                            timestamp=now,
                            sender_id=self.lp_id,
                            receiver_id=self.lp_id,
                            event_type=OtpEventType.DELIVERY_RETRY.value,
                            payload={"req": req},
                        )
                    )
                else:
                    req.state = RequestState.DONE
                    req.t_end = now
                    self._record_sojourn(self.stats, req, now)
                    if req.t_arr >= self.cfg.warmup:
                        self.n_done += 1
                        if req.t_acc is not None:
                            self.tresp.append(now - req.t_acc)

            while ch_idx not in self.busy_chs and self.queue:
                nxt = self.queue.popleft()
                if nxt.is_alive:
                    self._start_ch(ch_idx, nxt, now)
                    break

    def finalize(self) -> None:
        end_t = max(self.local_virt_time, self.cfg.end, self.cfg.warmup)
        for _, start_t in self.busy_chs.values():
            self._add_busy(self.stats, start_t, end_t)
        self._accumulate_area(self.stats, self._n_in_station, end_t)

    def get_statistics(self) -> Dict[str, Any]:
        return {
            "lp_id": self.lp_id,
            "busy_time": self.stats.busy_time,
            "area_n": self.stats.area_n,
            "n_visit": self.stats.n_visit,
            "sum_sojourn": self.stats.sum_sojourn,
            "n_done": self.n_done,
            "tresp": list(self.tresp),
        }


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] * (c - k) + s[c] * (k - f)


def run_network(cfg: Optional[NetworkConfig] = None) -> Dict[str, Any]:
    """Run one simulation experiment with LP IDs 0..4 and return summary + detailed dicts."""
    config = cfg or NetworkConfig()
    #rng = random.Random(config.seed)
    obs_w = max(0.0, config.end - config.warmup)
    bucket_w = max(1e-6, config.end / 1000.0) if config.end > 0 else 1.0

    # No arrivals after `end`; run on until end + tau_dl so every accepted request of the window
    # is either done or expired (then Psucc = (1 - Ploss)(1 - Pexp) holds exactly).
    sim_end = config.end + (config.tau_dl if config.use_ttl else 0.0)
    opts = SimulationOptions(
        end_time=sim_end,
        dispatcher="sequential",
        bucket_width=bucket_w,
    )
    sim = Simulation(
        options=opts,
        models={
            "SourceLP": SourceLP,
            "GatewayLP": GatewayLP,
            "DispatcherLP": DispatcherLP,
            "ProfileStoreLP": ProfileStoreLP,
            "DeliveryLP": DeliveryLP,
        },
    )

    src: SourceLP = sim.create_lp(0, "SourceLP", cfg=config, rng=random.Random(config.seed * 1000), gateway_id=1)
    gw: GatewayLP = sim.create_lp(1, "GatewayLP", cfg=config, rng=random.Random(config.seed * 1000 + 1), source_id=0, dispatcher_id=2)
    disp: DispatcherLP = sim.create_lp(
        2, "DispatcherLP", cfg=config, rng=random.Random(config.seed * 1000 + 2), profile_id=3, delivery_id=4
    )
    prof: ProfileStoreLP = sim.create_lp(3, "ProfileStoreLP", cfg=config, rng=random.Random(config.seed * 1000 + 3), dispatcher_id=2)
    deliv: DeliveryLP = sim.create_lp(4, "DeliveryLP", cfg=config, rng=random.Random(config.seed * 1000 + 4))

    lps = (src, gw, disp, prof, deliv)
    for lp in lps:
        lp.sim = sim

    # DispatcherLP is a BkSysCoLogicalProcess, which would make Simulation pick BkSysCoEventLoop;
    # keep the sequential dispatcher because the other LPs are plain event handlers.
    sim.dispatcher = SequentialEventDispatcher(end_time=sim_end, bucket_width=bucket_w)
    sim.run()

    s_src = src.get_statistics()
    s_gw = gw.get_statistics()
    s_disp = disp.get_statistics()
    s_prof = prof.get_statistics()
    s_deliv = deliv.get_statistics()

    n_arr = s_src["n_arr"]
    n_rej = s_src["n_rej"]
    n_exp = s_src["n_exp"]
    n_done = s_deliv["n_done"]
    n_acc = max(0, n_arr - n_rej)

    n_in_sys = sum(1 for r in src.all_reqs if r.state == RequestState.ALIVE)

    ploss = (n_rej / n_arr) if n_arr > 0 else 0.0
    pexp = (n_exp / n_acc) if n_acc > 0 else 0.0
    psucc = (n_done / n_arr) if n_arr > 0 else 0.0
    xeff = (n_done / obs_w) if obs_w > 0 else 0.0

    rt = s_deliv["tresp"]
    t_mean = (sum(rt) / len(rt)) if rt else 0.0
    t_std = math.sqrt(sum((x - t_mean) ** 2 for x in rt) / (len(rt) - 1)) if len(rt) > 1 else 0.0
    t_p95 = _percentile(rt, 95.0)

    u1 = (s_gw["busy_time"] / obs_w) if obs_w > 0 else 0.0
    u2 = (s_disp["busy_time"] / (config.c2 * obs_w)) if obs_w > 0 else 0.0
    u3 = (s_prof["busy_time"] / (config.c3 * obs_w)) if obs_w > 0 else 0.0
    u4 = (s_deliv["busy_time"] / (config.c4 * obs_w)) if obs_w > 0 else 0.0

    stations_map = {1: s_gw, 2: s_disp, 3: s_prof, 4: s_deliv}
    reqs_list = [
        {
            "rid": r.rid,
            "t_arr": r.t_arr,
            "outcome": r.state.value,
            "t_end": r.t_end,
            "n_query": r.query_count,
            "n_dispatch": r.dispatch_count,
            "n_delivery": r.attempts,
        }
        for r in src.all_reqs
    ]
    lps_dict = {0: s_src, 1: s_gw, 2: s_disp, 3: s_prof, 4: s_deliv}

    return {
        "n_arr": n_arr,
        "n_rej": n_rej,
        "n_exp": n_exp,
        "n_done": n_done,
        "n_in_sys": n_in_sys,
        "tresp": rt,
        "stations": stations_map,
        "reqs": reqs_list,
        "lps": lps_dict,
        "Ploss": ploss,
        "Pexp": pexp,
        "Psucc": psucc,
        "Xeff": xeff,
        "U1": u1,
        "U2": u2,
        "U3": u3,
        "U4": u4,
        "Tresp": {
            "mean": t_mean,
            "std": t_std,
            "p95": t_p95,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="OTP / Notification queueing simulation.")
    parser.add_argument("--seed", type=int, default=202601)
    parser.add_argument("--memoryless", action="store_true", help="use r = p/(1+p) routing")
    parser.add_argument("--no-ttl", action="store_true", help="disable lifetime expiration")
    parser.add_argument("--deterministic", action="store_true", help="use deterministic 1/rate")
    parser.add_argument("--warmup", type=float, default=5.0)
    parser.add_argument("--end", type=float, default=50.0)
    args = parser.parse_args()

    cfg = NetworkConfig(
        seed=args.seed,
        memoryless_routing=args.memoryless,
        use_ttl=not args.no_ttl,
        deterministic=args.deterministic,
        warmup=args.warmup,
        end=args.end,
    )
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    res = run_network(cfg)
    for k in ("n_arr", "n_rej", "n_exp", "n_done", "n_in_sys", "Ploss", "Pexp", "Psucc", "Xeff", "U1", "U2", "U3", "U4", "Tresp"):
        print(f"  {k}: {res[k]}")


if __name__ == "__main__":
    main()

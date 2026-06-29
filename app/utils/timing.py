from __future__ import annotations

from time import perf_counter


def current_timer() -> float:
    return perf_counter()


def elapsed_seconds(start_time: float) -> float:
    return round(perf_counter() - start_time, 4)

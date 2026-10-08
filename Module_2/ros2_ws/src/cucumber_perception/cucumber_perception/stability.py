"""Temporal-settle stability gate (PLAN.md — Week 2).

Tracks a single detection frame-to-frame and reports "settled" only once its
centroid displacement **and** mask-area change have stayed below their
thresholds for ``required_frames`` consecutive updates.

* Any centroid jump or area change above the thresholds resets the counter.
* A ``timeout_s`` fallback settles anyway after the track has lived that long
  (PLAN.md risk: "stability gate never settles → fall back to latest frame").
* :meth:`reset` is called on detection loss / after a grade so a new cucumber
  must re-stabilise.

This module is deliberately ROS-free so it can be unit-tested in isolation.
"""
from __future__ import annotations

import math


class StabilityGate:
    """Consecutive-still-frame gate over ``(centroid, area)`` observations."""

    def __init__(
        self,
        required_frames: int = 5,
        eps_centroid_px: float = 5.0,
        eps_area_frac: float = 0.05,
        timeout_s: float = 3.0,
    ) -> None:
        if required_frames < 1:
            raise ValueError("required_frames must be >= 1")
        self.required_frames = int(required_frames)
        self.eps_centroid_px = float(eps_centroid_px)
        self.eps_area_frac = float(eps_area_frac)
        self.timeout_s = float(timeout_s)

        self._prev: tuple[tuple[float, float], int] | None = None
        self._count = 0
        self._track_start: float | None = None

    @property
    def count(self) -> int:
        """Number of consecutive still frames currently accumulated."""
        return self._count

    @property
    def tracking(self) -> bool:
        return self._prev is not None

    def reset(self) -> None:
        self._prev = None
        self._count = 0
        self._track_start = None

    def update(self, centroid: tuple[float, float], area: int, now: float) -> bool:
        """Feed one observation; return ``True`` when the gate settles.

        Args:
            centroid: ``(x, y)`` pixel centroid of the detection this frame.
            area: mask pixel area of the detection this frame.
            now: monotonic timestamp in seconds.
        """
        if self._prev is None:
            # First observation of a fresh track — never settles immediately.
            self._prev = (centroid, area)
            self._count = 1
            self._track_start = now
            return False

        prev_centroid, prev_area = self._prev
        disp = math.hypot(centroid[0] - prev_centroid[0], centroid[1] - prev_centroid[1])
        area_frac = abs(area - prev_area) / max(prev_area, 1)

        if disp <= self.eps_centroid_px and area_frac <= self.eps_area_frac:
            self._count += 1
        else:
            self._count = 1

        self._prev = (centroid, area)

        if self._count >= self.required_frames:
            return True

        if self._track_start is not None and self.timeout_s > 0.0:
            if (now - self._track_start) >= self.timeout_s:
                return True

        return False

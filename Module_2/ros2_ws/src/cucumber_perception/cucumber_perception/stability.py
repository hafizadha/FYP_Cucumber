from __future__ import annotations
import math


class StabilityGate:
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

        self.prev: tuple[tuple[float, float], int] | None = None
        self._count = 0
        self.track_start: float | None = None

    @property
    def count(self) -> int:
        return self._count

    @property
    def tracking(self) -> bool:
        return self.prev is not None

    def reset(self) -> None:
        self.prev = None
        self._count = 0
        self.track_start = None

    def update(self, centroid: tuple[float, float], area: int, now: float) -> bool:
        if self.prev is None:
            # Start a new track and wait for more frames.
            self.prev = (centroid, area)
            self._count = 1
            self.track_start = now
            return False

        previous_centroid, previous_area = self.prev  # Last observed position and area.
        centroid_distance = math.hypot(centroid[0] - previous_centroid[0], centroid[1] - previous_centroid[1])
        area_change = abs(area - previous_area) / max(previous_area, 1)

        # Count consecutive frames with little movement.
        if centroid_distance <= self.eps_centroid_px and area_change <= self.eps_area_frac:
            self._count += 1
        else:
            self._count = 1

        # Update the previous observation for the next frame
        self.prev = (centroid, area)

        # The cucumber is stable after enough still frames.
        if self._count >= self.required_frames:
            return True


        # Allow analysis after the configured timeout as well.
        if self.track_start is not None and self.timeout_s > 0.0:
            if (now - self.track_start) >= self.timeout_s:
                return True

        return False

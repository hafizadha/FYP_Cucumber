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
            # First observation of a cucumber, dont settles immediately
            self.prev = (centroid, area)
            self._count = 1
            self.track_start = now
            return False

        prev_centroid, prev_area = self.prev # get  previous observation
        disp = math.hypot(centroid[0] - prev_centroid[0], centroid[1] - prev_centroid[1]) # calculate displacement  
        area_frac = abs(area - prev_area) / max(prev_area, 1) # calculate area change

        # Update  consecutive still-frame count based on thresholds.
        if disp <= self.eps_centroid_px and area_frac <= self.eps_area_frac:
            self._count += 1
        else:
            self._count = 1

        # Update the previous observation for the next frame
        self.prev = (centroid, area)

        # Check if the gate has settled based on the count
        if self._count >= self.required_frames:
            return True


        # Check if the gate has settled based on the timeout
        if self.track_start is not None and self.timeout_s > 0.0:
            if (now - self.track_start) >= self.timeout_s:
                return True

        return False

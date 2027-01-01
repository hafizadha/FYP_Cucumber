from __future__ import annotations
import math


class StabilityGate:
    def __init__(
        self,
        requiredFrames: int = 5,
        epsCentroidPx: float = 5.0,
        epsAreaFrac: float = 0.05,
        timeoutS: float = 3.0,
    ) -> None:
        if requiredFrames < 1:
            raise ValueError("required_frames must be >= 1")
        self.requiredFrames = int(requiredFrames)
        self.epsCentroidPx = float(epsCentroidPx)
        self.epsAreaFrac = float(epsAreaFrac)
        self.timeoutS = float(timeoutS)

        self.prev: tuple[tuple[float, float], int] | None = None
        self._count = 0
        self.trackStart: float | None = None

    @property
    def count(self) -> int:
        return self._count

    @property
    def tracking(self) -> bool:
        return self.prev is not None

    def reset(self) -> None:
        self.prev = None
        self._count = 0
        self.trackStart = None

    def update(self, centroid: tuple[float, float], area: int, now: float) -> bool:
        if self.prev is None:
            # Start a new track and wait for more frames.
            self.prev = (centroid, area)
            self._count = 1
            self.trackStart = now
            return False

        previousCentroid, previousArea = self.prev  # Last observed position and area.
        centroidDistance = math.hypot(centroid[0] - previousCentroid[0], centroid[1] - previousCentroid[1])
        areaChange = abs(area - previousArea) / max(previousArea, 1)

        # Count consecutive frames with little movement.
        if centroidDistance <= self.epsCentroidPx and areaChange <= self.epsAreaFrac:
            self._count += 1
        else:
            self._count = 1

        # Update the previous observation for the next frame
        self.prev = (centroid, area)

        # The cucumber is stable after enough still frames.
        if self._count >= self.requiredFrames:
            return True


        # Allow analysis after the configured timeout as well.
        if self.trackStart is not None and self.timeoutS > 0.0:
            if (now - self.trackStart) >= self.timeoutS:
                return True

        return False

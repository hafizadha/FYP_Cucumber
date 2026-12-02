"""Current curvature categories and compatibility with historical records."""
from datetime import datetime, timezone

from cucumber_telemetry import analytics


def test_curvature_distribution_keeps_legacy_records_as_unknown():
    rows = [
        (datetime.now(timezone.utc), {"curvature_category": category})
        for category in ("STRAIGHT", "CROOKED", "SLIGHTLY_CROOKED", "UNKNOWN")
    ]
    assert analytics._counts(rows, "curvature_category", analytics.CURVATURE_KEYS) == {
        "STRAIGHT": 1, "CROOKED": 1, "UNKNOWN": 2,
    }

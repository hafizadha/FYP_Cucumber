from __future__ import annotations

from .config import load_settings
from .db import RecordStore
from .images import decode, is_masked_roi
from .inference import CucumberInferencer, InferenceUnavailable

DERIVED_KINDS = ["annotated", "colorOverlay", "curvatureOverlay", "defects"]


def main() -> None:
    settings = load_settings()
    store = RecordStore(settings.db_path)
    inferencer = CucumberInferencer(settings.fyp_root)

    for record_id in store.all_record_ids():
        record = store.get_record(record_id, settings.public_base_url) or {}
        roi = store.get_image(record_id, "roi")
        if roi is None or not is_masked_roi(roi[0]):
            store.delete_images(record_id)
            print(f"{record_id}: removed because no masked ROI exists")
            continue

        roi_bgra = decode(roi[0])
        if roi_bgra is None:
            store.delete_images(record_id)
            print(f"{record_id}: removed because the ROI could not be decoded")
            continue

        try:
            _, images = inferencer.render_roi(
                roi_bgra, float(record.get("confidence", 1.0))
            )
            store.replace_images(record_id, images)
            print(f"{record_id}: regenerated {', '.join(sorted(images))}")
        except InferenceUnavailable as exc:
            store.delete_images(record_id, DERIVED_KINDS)
            print(f"{record_id}: kept ROI only ({exc})")
        except Exception as exc:
            store.delete_images(record_id, DERIVED_KINDS)
            print(f"{record_id}: kept ROI only ({exc})")


if __name__ == "__main__":
    main()

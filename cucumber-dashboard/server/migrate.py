from __future__ import annotations

from .config import loadSettings
from .db import RecordStore
from .images import decode, isMaskedRoi
from .inference import CucumberInferencer, InferenceUnavailable

DERIVED_KINDS = ["annotated", "colorOverlay", "curvatureOverlay", "defects"]


def main() -> None:
    settings = loadSettings()
    store = RecordStore(settings.databasePath)
    inferencer = CucumberInferencer(settings.projectRoot)

    for recordId in store.allRecordIds():
        record = store.getRecord(recordId, settings.publicBaseUrl) or {}
        maskedRegion = store.getImage(recordId, "roi")
        if maskedRegion is None or not isMaskedRoi(maskedRegion[0]):
            store.deleteImages(recordId)
            print(f"{recordId}: removed because no masked ROI exists")
            continue

        maskedRegionBgra = decode(maskedRegion[0])
        if maskedRegionBgra is None:
            store.deleteImages(recordId)
            print(f"{recordId}: removed because the ROI could not be decoded")
            continue

        try:
            _, images = inferencer.renderRoi(
                maskedRegionBgra, float(record.get("confidence", 1.0))
            )
            store.replaceImages(recordId, images)
            print(f"{recordId}: regenerated {', '.join(sorted(images))}")
        except InferenceUnavailable as error:
            store.deleteImages(recordId, DERIVED_KINDS)
            print(f"{recordId}: kept ROI only ({error})")
        except Exception as error:
            store.deleteImages(recordId, DERIVED_KINDS)
            print(f"{recordId}: kept ROI only ({error})")


if __name__ == "__main__":
    main()

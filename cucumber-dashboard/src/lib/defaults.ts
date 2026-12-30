import type { ConnectionSettings, ThresholdSettings } from '../types'

export const DEFAULT_THRESHOLDS: ThresholdSettings = {
  inference: { imgsz: 1024, conf: 0.8, iou: 0.7, retinaMasks: true },
  curvature: { crookedThreshold: 0.2, smoothWindow: 9 },
  colour: {
    glareSatMax: 40,
    glareValMin: 150,
    yellowHMin: 12,
    yellowCoreHMax: 40,
    yellowCoreSMin: 50,
    yellowBorderHMax: 55,
    yellowBorderSMin: 100,
    yellowBMin: 20,
    edgeErode: 1,
    gradeAYellowPct: 5.0,
    gradeBYellowPct: 33.0,
    glareRejectPct: 40.0,
  },
  defects: {
    imgsz: 1024,
    conf: 0.25,
    iou: 0.7,
    rotGradeAPct: 5.0,
    rotSeverePct: 10.0,
    scarMajorPct: 5.0,
    scarSeverePct: 33.0,
  },
  grading: { confidenceFloor: 0.5 },
}

export const DEFAULT_CONNECTION: ConnectionSettings = {
  apiBaseUrl: import.meta.env.DEV ? 'http://localhost:8000' : window.location.origin,
  liveRefreshMs: 1000,
}

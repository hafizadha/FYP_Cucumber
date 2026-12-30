export type Grade = 'A' | 'B' | 'C'
export type CurvatureCategory = 'STRAIGHT' | 'CROOKED' | 'UNKNOWN'
export type DefectCategory = Grade | 'NONE' | 'MINOR' | 'MAJOR' | 'SEVERE' | 'UNKNOWN'
export type ColourGrade = 'A' | 'B' | 'C' | 'UNKNOWN'

/** Analysis flags raised by the fusion node. */
export type AnalysisFlag = 'low_confidence' | 'incomplete_analysis' | 'no_grasp'

export interface CurvatureResult {
  ratio: number
  category: CurvatureCategory
  spineLengthPx: number
  /** 1 - ratio */
  straightness: number
}

export interface ColourResult {
  grade: ColourGrade
  greenPct: number
  yellowPct: number
  glarePct: number
}

export interface DefectResult {
  category: DefectCategory
  rotPct: number
  scarPct: number
}

export interface PickPose {
  x: number
  y: number
  z: number
  angleRad: number
}

export interface RecordImages {
  roi?: string
  colorOverlay?: string
  curvatureOverlay?: string
  defects?: string
}

/**
 * One cucumber analysis record. Mirrors the fused output of Module 1
 * (summary.csv) plus the Module 2 GradeResult (pick pose / arm status).
 */
export interface CucumberRecord {
  id: string
  timestamp: string
  grade: Grade
  confidence: number
  flags: AnalysisFlag[]
  curvature: CurvatureResult
  colour: ColourResult
  defects: DefectResult
  pick?: PickPose
  armStatus?: string
  images: RecordImages
}

export type ArmStatus = 'IDLE' | 'GRADING' | 'SORTING' | 'ERROR'

export interface LiveFrame {
  url: string | null
  /** Detected cucumber instance ids currently in frame. */
  instanceIds: string[]
  /** Segmentation bounds in fractions of the source image, from the top left. */
  detectionBox?: { x: number; y: number; width: number; height: number } | null
}

export interface LiveState {
  connected: boolean
  armStatus: ArmStatus
  /** Latest fully-graded result (drives the analytics panel). */
  current: CucumberRecord | null
  frame: LiveFrame
}

export interface InferenceSettings {
  imgsz: number
  conf: number
  iou: number
  retinaMasks: boolean
}

export interface CurvatureSettings {
  crookedThreshold: number
  smoothWindow: number
}

export interface ColourSettings {
  glareSatMax: number
  glareValMin: number
  yellowHMin: number
  yellowCoreHMax: number
  yellowCoreSMin: number
  yellowBorderHMax: number
  yellowBorderSMin: number
  yellowBMin: number
  edgeErode: number
  gradeAYellowPct: number
  gradeBYellowPct: number
  glareRejectPct: number
}

export interface DefectSettings {
  imgsz: number
  conf: number
  iou: number
  rotGradeAPct: number
  rotSeverePct: number
  scarMajorPct: number
  scarSeverePct: number
}

export interface GradingSettings {
  confidenceFloor: number
}

/**
 * All tunable thresholds for the grading pipeline.
 * Values mirror `Module_1/config.yaml` (single source of truth in the backend).
 */
export interface ThresholdSettings {
  inference: InferenceSettings
  curvature: CurvatureSettings
  colour: ColourSettings
  defects: DefectSettings
  grading: GradingSettings
}

export interface AnalyticsTotals {
  records: number
  gradeCounts: Record<Grade, number>
  averageConfidence: number
  lowConfidence: number
  incomplete: number
  withPick: number
  defects: number
}

export interface AnalyticsAverages {
  confidence: number
  curvatureRatio: number
  straightness: number
  greenPct: number
  yellowPct: number
  glarePct: number
  rotPct: number
  scarPct: number
}

export interface AnalyticsTimelinePoint {
  date: string
  total: number
  A: number
  B: number
  C: number
  averageConfidence: number
}

export interface AnalyticsBucket {
  bucket: string
  count: number
}

export interface Analytics {
  rangeDays: number
  generatedAt: string
  totals: AnalyticsTotals
  averages: AnalyticsAverages
  distributions: {
    curvature: Record<string, number>
    colour: Record<string, number>
    defects: Record<string, number>
  }
  timeline: AnalyticsTimelinePoint[]
  confidenceHistogram: AnalyticsBucket[]
}

export interface ConnectionSettings {
  /** REST base URL for records / settings (Future: FastAPI backend). */
  apiBaseUrl: string
  /** Refresh interval (ms) for the live analytics panel. */
  liveRefreshMs: number
}

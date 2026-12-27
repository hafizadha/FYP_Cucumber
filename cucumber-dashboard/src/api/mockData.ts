import type {
  CurvatureResult,
  CucumberRecord,
  DefectResult,
  ColourResult,
  Grade,
} from '../types'

const NOW = Date.now()
const M = 60_000

interface Row {
  id: string
  minsAgo: number
  confidence: number
  grade: Grade
  flags: string[]
  curvature: CurvatureResult
  colour: ColourResult
  defects: DefectResult
  roi: string
  vis: string
  color: string
  curvaturePng?: string
}

const S = '/samples'

// Seed data derived from Module_1/images/output/summary.csv.
const ROWS: Row[] = [
  {
    id: 'cuke_0020',
    minsAgo: 1,
    confidence: 0.9342,
    grade: 'A',
    flags: [],
    curvature: { ratio: 0.0217, category: 'STRAIGHT', spineLengthPx: 888.5, straightness: 0.9783 },
    colour: { grade: 'A', greenPct: 97.983, yellowPct: 2.017, glarePct: 1.954 },
    defects: { category: 'NONE', rotPct: 0.0, scarPct: 0.68 },
    roi: 'Untitled_cuke00_conf0.93.png',
    vis: 'Untitled_vis.jpg',
    color: 'Untitled_cuke00_color.png',
  },
  {
    id: 'cuke_0019',
    minsAgo: 4,
    confidence: 0.954,
    grade: 'A',
    flags: [],
    curvature: { ratio: 0.0373, category: 'STRAIGHT', spineLengthPx: 311.1, straightness: 0.9627 },
    colour: { grade: 'A', greenPct: 99.976, yellowPct: 0.024, glarePct: 1.355 },
    defects: { category: 'NONE', rotPct: 0.0, scarPct: 0.0 },
    roi: 'sample2_cuke00_conf0.95.png',
    vis: 'sample2_vis.jpg',
    color: 'sample2_cuke00_color.png',
    curvaturePng: 'sample2_cuke00_curvature.png',
  },
  {
    id: 'cuke_0018',
    minsAgo: 7,
    confidence: 0.95,
    grade: 'B',
    flags: [],
    curvature: { ratio: 0.0073, category: 'STRAIGHT', spineLengthPx: 392.4, straightness: 0.9927 },
    colour: { grade: 'B', greenPct: 92.426, yellowPct: 7.574, glarePct: 0.508 },
    defects: { category: 'NONE', rotPct: 0.0, scarPct: 0.0 },
    roi: 'cuke_cuke00_conf0.95.png',
    vis: 'cuke_vis.jpg',
    color: 'cuke_cuke00_color.png',
    curvaturePng: 'cuke_cuke00_curvature.png',
  },
  {
    id: 'cuke_0017',
    minsAgo: 11,
    confidence: 0.9234,
    grade: 'A',
    flags: [],
    curvature: { ratio: 0.0712, category: 'STRAIGHT', spineLengthPx: 288.0, straightness: 0.9288 },
    colour: { grade: 'A', greenPct: 100.0, yellowPct: 0.0, glarePct: 0.11 },
    defects: { category: 'NONE', rotPct: 0.0, scarPct: 0.0 },
    roi: 'sample_cuke00_conf0.92.png',
    vis: 'sample_vis.jpg',
    color: 'sample_cuke00_color.png',
    curvaturePng: 'sample_cuke00_curvature.png',
  },
  {
    id: 'cuke_0016',
    minsAgo: 14,
    confidence: 0.9608,
    grade: 'A',
    flags: [],
    curvature: { ratio: 0.1275, category: 'STRAIGHT', spineLengthPx: 360.1, straightness: 0.8725 },
    colour: { grade: 'A', greenPct: 99.996, yellowPct: 0.004, glarePct: 0.938 },
    defects: { category: 'NONE', rotPct: 0.0, scarPct: 0.0 },
    roi: 'crooked_cuke00_conf0.96.png',
    vis: 'crooked_vis.jpg',
    color: 'crooked_cuke00_color.png',
    curvaturePng: 'crooked_cuke00_curvature.png',
  },
  {
    id: 'cuke_0015',
    minsAgo: 19,
    confidence: 0.945,
    grade: 'C',
    flags: [],
    curvature: { ratio: 0.2817, category: 'CROOKED', spineLengthPx: 444.3, straightness: 0.7183 },
    colour: { grade: 'A', greenPct: 100.0, yellowPct: 0.0, glarePct: 0.204 },
    defects: { category: 'NONE', rotPct: 0.0, scarPct: 0.0 },
    roi: 'jshaped_cuke00_conf0.95.png',
    vis: 'jshaped_vis.jpg',
    color: 'jshaped_cuke00_color.png',
  },
  {
    id: 'cuke_0014',
    minsAgo: 23,
    confidence: 0.9697,
    grade: 'C',
    flags: [],
    curvature: { ratio: 0.3094, category: 'CROOKED', spineLengthPx: 578.6, straightness: 0.6906 },
    colour: { grade: 'C', greenPct: 11.03, yellowPct: 88.97, glarePct: 0.0 },
    defects: { category: 'NONE', rotPct: 0.0, scarPct: 0.0 },
    roi: 'new_cuke00_conf0.97.png',
    vis: 'new_vis.jpg',
    color: 'new_cuke00_color.png',
  },
  {
    id: 'cuke_0013',
    minsAgo: 28,
    confidence: 0.9644,
    grade: 'C',
    flags: [],
    curvature: { ratio: 0.4251, category: 'CROOKED', spineLengthPx: 372.8, straightness: 0.5749 },
    colour: { grade: 'A', greenPct: 99.894, yellowPct: 0.106, glarePct: 0.078 },
    defects: { category: 'SEVERE', rotPct: 16.602, scarPct: 0.0 },
    roi: 'crooked2_cuke00_conf0.96.png',
    vis: 'crooked2_vis.jpg',
    color: 'crooked2_cuke00_color.png',
    curvaturePng: 'crooked2_cuke00_curvature.png',
  },
]

const PICK_POSES = [
  { x: 0.32, y: 0.15, z: 0.08, angleRad: 0.21 },
  { x: 0.28, y: -0.12, z: 0.08, angleRad: -0.33 },
  { x: 0.35, y: 0.2, z: 0.08, angleRad: 0.05 },
  { x: 0.3, y: 0.05, z: 0.08, angleRad: 0.4 },
]

export const MOCK_RECORDS: CucumberRecord[] = ROWS.map((row, i) => ({
  id: row.id,
  timestamp: new Date(NOW - row.minsAgo * M).toISOString(),
  grade: row.grade,
  confidence: row.confidence,
  flags: row.flags as CucumberRecord['flags'],
  curvature: row.curvature,
  colour: row.colour,
  defects: row.defects,
  pick: PICK_POSES[i % PICK_POSES.length],
  armStatus: 'SORTED',
  images: {
    roi: `${S}/roi/${row.roi}`,
    colorOverlay: `${S}/color/${row.color}`,
    curvatureOverlay: row.curvaturePng ? `${S}/curvature/${row.curvaturePng}` : undefined,
  },
}))

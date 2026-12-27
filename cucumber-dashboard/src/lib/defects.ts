import type { DefectResult, Grade } from '../types'
import { DEFAULT_THRESHOLDS } from './defaults'

export type DefectGrade = Grade | 'UNKNOWN'

/** Grade measured surface coverage using the current FYP defect rules. */
export function defectGrade(defects: DefectResult): DefectGrade {
  const { category, rotPct, scarPct } = defects
  if (category === 'UNKNOWN' || !Number.isFinite(rotPct) || !Number.isFinite(scarPct)
      || rotPct < 0 || scarPct < 0) return 'UNKNOWN'
  const thresholds = DEFAULT_THRESHOLDS.defects
  if (rotPct >= thresholds.rotSeverePct || scarPct > thresholds.scarSeverePct) return 'C'
  if (rotPct > 0 || scarPct > thresholds.scarMajorPct) return 'B'
  return 'A'
}

export function defectGradeLabel(defects: DefectResult): string {
  const grade = defectGrade(defects)
  return grade === 'UNKNOWN' ? 'Unknown' : `Grade ${grade}`
}

/** Existing APIs retain categories for historical records; combine them by grade. */
export function defectGradeDistribution(counts: Record<string, number>): Record<DefectGrade, number> {
  const result = { A: 0, B: 0, C: 0, UNKNOWN: 0 }
  for (const [category, count] of Object.entries(counts)) {
    if (category === 'NONE' || category === 'A') result.A += count
    else if (category === 'MINOR' || category === 'MAJOR' || category === 'B') result.B += count
    else if (category === 'SEVERE' || category === 'C') result.C += count
    else result.UNKNOWN += count
  }
  return result
}

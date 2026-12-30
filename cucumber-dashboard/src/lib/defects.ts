import type { DefectResult, Grade } from '../types'

export type DefectGrade = Grade | 'UNKNOWN'

function normalizeDefectGrade(category: string): DefectGrade {
  switch (category) {
    case 'A':
    case 'NONE':
      return 'A'
    case 'B':
    case 'MINOR':
    case 'MAJOR':
      return 'B'
    case 'C':
    case 'SEVERE':
      return 'C'
    default:
      return 'UNKNOWN'
  }
}

export function defectGradeLabel(defects: DefectResult): string {
  const grade = normalizeDefectGrade(defects.category)
  return grade === 'UNKNOWN' ? 'Unknown' : `Grade ${grade}`
}

/** Existing APIs retain categories for historical records; combine them by grade. */
export function defectGradeDistribution(counts: Record<string, number>): Record<DefectGrade, number> {
  const result = { A: 0, B: 0, C: 0, UNKNOWN: 0 }
  for (const [category, count] of Object.entries(counts)) {
    result[normalizeDefectGrade(category)] += count
  }
  return result
}

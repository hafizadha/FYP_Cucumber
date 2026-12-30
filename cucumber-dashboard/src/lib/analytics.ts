import type { Analytics, CucumberRecord, Grade } from '../types'
import { normalizeCurvatureCategory } from './format'

const GRADE_KEYS: Grade[] = ['A', 'B', 'C']
const CURVATURE_KEYS = ['STRAIGHT', 'CROOKED']
const COLOUR_KEYS = ['A', 'B', 'C', 'UNKNOWN']
const DEFECT_KEYS = ['A', 'B', 'C', 'UNKNOWN']

const DAY_MS = 86_400_000

function dayKey(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '' : date.toISOString().slice(0, 10)
}

function round(value: number, digits = 2): number {
  const factor = 10 ** digits
  return Math.round(value * factor) / factor
}

function average(values: number[]): number {
  if (values.length === 0) return 0
  return values.reduce((sum, value) => sum + value, 0) / values.length
}

function countBy(
  records: CucumberRecord[],
  get: (record: CucumberRecord) => string,
  keys: string[],
): Record<string, number> {
  const counts = Object.fromEntries(keys.map((key) => [key, 0]))
  for (const record of records) {
    const key = (get(record) || 'UNKNOWN').toUpperCase()
    counts[key] = (counts[key] ?? 0) + 1
  }
  return counts
}

/** Client-side mirror of the backend aggregation, used by the mock API. */
export function buildAnalytics(records: CucumberRecord[], days: number): Analytics {
  const rangeDays = Math.max(0, Math.min(days, 3650))
  const now = new Date()
  const today = new Date(
    Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()),
  )
  const start = new Date(today.getTime() - (rangeDays - 1) * DAY_MS)
  const cutoff = rangeDays > 0 ? start.getTime() : Number.NEGATIVE_INFINITY

  const filtered = records.filter((record) => {
    const time = new Date(record.timestamp).getTime()
    return !Number.isNaN(time) && time >= cutoff
  })

  const dates: string[] = []
  if (rangeDays > 0) {
    for (let i = 0; i < rangeDays; i += 1) {
      dates.push(new Date(start.getTime() + i * DAY_MS).toISOString().slice(0, 10))
    }
  } else {
    dates.push(
      ...Array.from(new Set(filtered.map((record) => dayKey(record.timestamp)))).sort(),
    )
  }

  const timeline = new Map(
    dates.map((date) => [
      date,
      { total: 0, A: 0, B: 0, C: 0, confidence: 0 },
    ]),
  )
  for (const record of filtered) {
    const entry = timeline.get(dayKey(record.timestamp))
    if (!entry) continue
    entry.total += 1
    if (record.grade in entry) entry[record.grade] += 1
    entry.confidence += record.confidence
  }

  const gradeCounts = Object.fromEntries(GRADE_KEYS.map((key) => [key, 0])) as Record<
    Grade,
    number
  >
  let lowConfidence = 0
  let incomplete = 0
  let withPick = 0
  let defects = 0
  const histogram = Array.from({ length: 10 }, (_, index) => ({
    bucket: `${index * 10}-${index * 10 + 10}%`,
    count: 0,
  }))

  for (const record of filtered) {
    if (record.grade in gradeCounts) gradeCounts[record.grade] += 1
    if (record.flags.includes('low_confidence')) lowConfidence += 1
    if (record.flags.includes('incomplete_analysis')) incomplete += 1
    if (record.pick) withPick += 1
    if (record.defects.rotPct > 0 || record.defects.scarPct > 0) defects += 1
    const bucket = Math.min(Math.max(Math.floor(record.confidence * 10), 0), 9)
    histogram[bucket].count += 1
  }

  const confidence = round(average(filtered.map((record) => record.confidence)), 4)

  return {
    rangeDays,
    generatedAt: now.toISOString(),
    totals: {
      records: filtered.length,
      gradeCounts,
      averageConfidence: confidence,
      lowConfidence,
      incomplete,
      withPick,
      defects,
    },
    averages: {
      confidence,
      curvatureRatio: round(
        average(filtered.map((record) => record.curvature.ratio)),
        4,
      ),
      straightness: round(
        average(filtered.map((record) => record.curvature.straightness)),
        4,
      ),
      greenPct: round(average(filtered.map((record) => record.colour.greenPct))),
      yellowPct: round(average(filtered.map((record) => record.colour.yellowPct))),
      glarePct: round(average(filtered.map((record) => record.colour.glarePct))),
      rotPct: round(average(filtered.map((record) => record.defects.rotPct))),
      scarPct: round(average(filtered.map((record) => record.defects.scarPct))),
    },
    distributions: {
      curvature: countBy(filtered, (record) => normalizeCurvatureCategory(record.curvature.category), CURVATURE_KEYS),
      colour: countBy(filtered, (record) => record.colour.grade, COLOUR_KEYS),
      defects: countBy(filtered, (record) => record.defects.category, DEFECT_KEYS),
    },
    timeline: dates.map((date) => {
      const entry = timeline.get(date) ?? {
        total: 0,
        A: 0,
        B: 0,
        C: 0,
        confidence: 0,
      }
      return {
        date,
        total: entry.total,
        A: entry.A,
        B: entry.B,
        C: entry.C,
        averageConfidence: entry.total
          ? round(entry.confidence / entry.total, 4)
          : 0,
      }
    }),
    confidenceHistogram: histogram,
  }
}

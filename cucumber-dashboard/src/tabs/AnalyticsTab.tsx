import { useEffect, useState } from 'react'
import {
  Activity,
  BarChart3,
  LoaderCircle,
  RefreshCw,
  ScanLine,
  ShieldCheck,
  Target,
  TrendingUp,
} from 'lucide-react'
import { defectGradeDistribution } from '../lib/defects'
import type { Analytics, Grade } from '../types'
import { getApi } from '../api/client'
import { Card, EmptyState, MetricBar, Stat } from '../components/ui'
import {
  DistributionRows,
  DonutChart,
  StackedBars,
} from '../components/charts'
import { formatConfidence, formatPct } from '../lib/format'

const RANGES: { value: number; label: string }[] = [
  { value: 7, label: '7 days' },
  { value: 30, label: '30 days' },
  { value: 90, label: '90 days' },
  { value: 0, label: 'All time' },
]

const GRADE_COLORS: Record<Grade, string> = {
  A: 'var(--color-grade-a)',
  B: 'var(--color-grade-b)',
  C: 'var(--color-grade-c)',
}

const CURVATURE_COLORS: Record<string, string> = {
  STRAIGHT: 'var(--color-grade-a)',
  UNKNOWN: 'var(--color-faint)',
  CROOKED: 'var(--color-grade-c)',
}

const COLOUR_COLORS: Record<string, string> = {
  A: 'var(--color-grade-a)',
  B: 'var(--color-grade-b)',
  C: 'var(--color-grade-c)',
  UNKNOWN: 'var(--color-faint)',
}

const DEFECT_COLORS: Record<string, string> = {
  A: 'var(--color-grade-a)',
  B: 'var(--color-grade-b)',
  C: 'var(--color-grade-c)',
  UNKNOWN: 'var(--color-faint)',
}

function percentage(value: number, total: number): number {
  return total > 0 ? (value / total) * 100 : 0
}

export function AnalyticsTab() {
  const [days, setDays] = useState(0)
  const [data, setData] = useState<Analytics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let active = true
    getApi()
      .getAnalytics(days)
      .then((result) => {
        if (!active) return
        setData(result)
        setLoading(false)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load analytics.')
        setLoading(false)
      })
    return () => {
      active = false
    }
  }, [days, reload])

  const selectRange = (value: number) => {
    if (value === days) return
    setDays(value)
    setLoading(true)
    setError(null)
  }

  const refresh = () => {
    setLoading(true)
    setError(null)
    setReload((value) => value + 1)
  }

  const totals = data?.totals
  const total = totals?.records ?? 0
  const gradeShare = totals ? percentage(totals.gradeCounts.A, total) : 0
  const defectRate = totals ? percentage(totals.defects, total) : 0
  const flaggedRate = totals ? percentage(totals.lowConfidence, total) : 0

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-fg">Analytics</h2>
          <p className="text-xs text-muted">
            Aggregated grading insights from the stored record database.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1 rounded-lg border border-line bg-surface p-1">
            {RANGES.map((range) => (
              <button
                key={range.value}
                type="button"
                onClick={() => selectRange(range.value)}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                  days === range.value
                    ? 'bg-accent text-bg'
                    : 'text-muted hover:bg-surface-3 hover:text-fg'
                }`}
              >
                {range.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={refresh}
            disabled={loading}
            aria-label="Refresh analytics"
            title="Refresh analytics"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-surface text-muted transition hover:text-fg disabled:opacity-40"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {error ? (
        <Card title="Analytics unavailable" icon={<Activity className="h-4 w-4 text-grade-c" />}>
          <div className="flex flex-col items-center gap-3 py-8 text-center">
            <p className="text-sm text-muted">{error}</p>
            <button
              type="button"
              onClick={refresh}
              className="rounded-md bg-accent px-3 py-1.5 text-xs font-semibold text-bg transition hover:bg-accent-strong"
            >
              Try again
            </button>
          </div>
        </Card>
      ) : !data ? (
        <Card>
          <EmptyState
            icon={<LoaderCircle className="h-8 w-8 animate-spin" />}
            title="Loading analytics…"
            hint="Aggregating grades, quality metrics and throughput."
          />
        </Card>
      ) : total === 0 ? (
        <Card>
          <EmptyState
            icon={<BarChart3 className="h-8 w-8" />}
            title="No records in this range"
            hint={days > 0
              ? 'Your records may be older than this range. Select All time to include historical records.'
              : 'Run a live grading session or upload a cucumber image to populate analytics.'}
          />
          {days > 0 && (
            <div className="flex justify-center pb-4">
              <button type="button" onClick={() => selectRange(0)} className="rounded-md bg-accent px-3 py-1.5 text-xs font-semibold text-bg">
                Show all time
              </button>
            </div>
          )}
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <Stat
              label="Total graded"
              value={total}
              sub={days > 0 ? `last ${days} days` : 'all time'}
            />
            <Stat
              label="Grade A share"
              value={formatPct(gradeShare)}
              sub={`${totals?.gradeCounts.A ?? 0} premium cucumbers`}
            />
            <Stat
              label="Avg confidence"
              value={formatConfidence(data.averages.confidence)}
              sub={`${totals?.lowConfidence ?? 0} low-confidence`}
            />
            <Stat
              label="Defect rate"
              value={formatPct(defectRate)}
              sub={`${totals?.defects ?? 0} with defects`}
            />
            <Stat
              label="Flagged"
              value={formatPct(flaggedRate)}
              sub={`${totals?.incomplete ?? 0} incomplete analyses`}
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Card title="Grade Distribution" icon={<Target className="h-4 w-4 text-accent" />}>
              <DonutChart
                centerLabel="graded"
                centerValue={String(total)}
                segments={(['A', 'B', 'C'] as Grade[]).map((grade) => ({
                  label: `Grade ${grade}`,
                  value: totals?.gradeCounts[grade] ?? 0,
                  color: GRADE_COLORS[grade],
                }))}
              />
            </Card>

            <Card
              title="Throughput"
              icon={<TrendingUp className="h-4 w-4 text-accent" />}
              className="lg:col-span-2"
            >
              <StackedBars
                points={data.timeline.map((point) => ({
                  label: point.date,
                  values: { A: point.A, B: point.B, C: point.C },
                }))}
                series={[
                  { key: 'A', label: 'Grade A', color: GRADE_COLORS.A },
                  { key: 'B', label: 'Grade B', color: GRADE_COLORS.B },
                  { key: 'C', label: 'Grade C', color: GRADE_COLORS.C },
                ]}
              />
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Card
              title="Grade C by Criterion"
              icon={<ScanLine className="h-4 w-4 text-accent" />}
              className="lg:col-span-2"
            >
              <p className="mb-4 text-xs text-muted">See which criteria produce Grade C results. A cucumber can appear under more than one criterion.</p>
              <div className="space-y-4">
                {[
                  { label: 'Crooked curvature', count: data.distributions.curvature.CROOKED ?? 0 },
                  { label: 'Colour grade C', count: data.distributions.colour.C ?? 0 },
                  { label: 'Defect grade C', count: defectGradeDistribution(data.distributions.defects).C },
                ].map(({ label, count }) => (
                  <MetricBar key={label} label={label} value={percentage(count, total)} tone="rot" display={`${count} records · ${formatPct(percentage(count, total))}`} />
                ))}
              </div>
            </Card>

            <Card
              title="Analysis Coverage"
              icon={<ShieldCheck className="h-4 w-4 text-accent" />}
            >
              <div className="space-y-4">
                <MetricBar label="Complete analyses" value={percentage(total - data.totals.incomplete, total)} tone="green" display={`${total - data.totals.incomplete} / ${total}`} />
                <MetricBar label="Incomplete analyses" value={percentage(data.totals.incomplete, total)} tone="yellow" display={`${data.totals.incomplete} / ${total}`} />
              </div>
              <p className="mt-4 text-xs text-muted">Completeness is based on analysis flags.</p>
            </Card>
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            <Card title="Curvature" icon={<ScanLine className="h-4 w-4 text-accent" />}>
              <DistributionRows
                items={Object.entries(data.distributions.curvature).map(
                  ([label, value]) => ({
                    label,
                    value,
                    color: CURVATURE_COLORS[label] ?? 'var(--color-faint)',
                  }),
                )}
              />
            </Card>
            <Card title="Colour" icon={<ShieldCheck className="h-4 w-4 text-accent" />}>
              <DistributionRows
                items={Object.entries(data.distributions.colour).map(
                  ([label, value]) => ({
                    label: label === 'UNKNOWN' ? 'Unknown' : `Grade ${label}`,
                    value,
                    color: COLOUR_COLORS[label] ?? 'var(--color-faint)',
                  }),
                )}
              />
            </Card>
            <Card title="Defects" icon={<BarChart3 className="h-4 w-4 text-accent" />}>
              <DistributionRows
                items={Object.entries(defectGradeDistribution(data.distributions.defects)).map(
                  ([label, value]) => ({
                    label: label === 'UNKNOWN' ? 'Unknown' : `Grade ${label}`,
                    value,
                    color: DEFECT_COLORS[label] ?? 'var(--color-faint)',
                  }),
                )}
              />
            </Card>
          </div>
        </>
      )}
    </div>
  )
}

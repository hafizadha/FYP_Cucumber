import { defectGradeLabel } from '../lib/defects'
import { Activity, Armchair, TrendingUp } from 'lucide-react'
import { useLiveStore } from '../store/live'
import { Card, EmptyState, GradeBadge, MetricBar, Pill, Stat } from './ui'
import { formatConfidence, formatCurvatureCategory, formatPct, formatRatio, formatClock } from '../lib/format'

function ConfidenceLabel(conf: number) {
  if (conf >= 0.8) return 'High'
  if (conf >= 0.5) return 'Medium'
  return 'Low'
}

export function LiveAnalytics() {
  const current = useLiveStore((s) => s.current)
  const armStatus = useLiveStore((s) => s.armStatus)
  const history = useLiveStore((s) => s.history)

  return (
    <div className="flex h-full flex-col gap-4">
      <Card title="Current Grade" icon={<TrendingUp className="h-4 w-4 text-accent" />}>
        {current ? (
          <div>
            <div className="flex items-center gap-4">
              <GradeBadge grade={current.grade} size="lg" />
              <div className="min-w-0">
                <div className="truncate text-xs text-muted">#{current.id}</div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-fg">
                    {formatConfidence(current.confidence)} conf
                  </span>
                  <span className="text-xs text-faint">
                    · {ConfidenceLabel(current.confidence)}
                  </span>
                  {current.flags.filter((flag) => flag !== 'no_grasp').map((f) => (
                    <Pill key={f} label={f.toUpperCase()} />
                  ))}
                </div>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-3 gap-2">
              <Stat label="Curvature" value={formatCurvatureCategory(current.curvature.category)} />
              <Stat label="Colour" value={current.colour.grade} />
              <Stat label="Defects" value={defectGradeLabel(current.defects)} />
            </div>

            <div className="mt-4 space-y-3">
              <div>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="text-muted">Curvature ratio (RMS / chord)</span>
                  <span className="font-medium text-fg">{formatRatio(current.curvature.ratio)}</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-surface-3">
                  <div
                    className="h-full rounded-full bg-grade-a"
                    style={{ width: `${Math.min(100, current.curvature.ratio * 250)}%` }}
                  />
                </div>
              </div>
              <MetricBar label="Green" value={current.colour.greenPct} tone="green" display={formatPct(current.colour.greenPct)} />
              <MetricBar label="Yellow" value={current.colour.yellowPct} tone="yellow" display={formatPct(current.colour.yellowPct)} />
              <MetricBar label="Rot" value={current.defects.rotPct} tone="rot" max={5} display={formatPct(current.defects.rotPct)} />
              <MetricBar label="Scar" value={current.defects.scarPct} tone="scar" max={33} display={formatPct(current.defects.scarPct)} />
            </div>
            {current.images.defects && (
              <figure className="mt-4">
                <img src={current.images.defects} alt="Detected rot and scars" className="max-h-48 w-full object-contain" />
                <figcaption className="text-xs text-muted">Defect segmentation</figcaption>
              </figure>
            )}
          </div>
        ) : (
          <EmptyState
            icon={<Activity className="h-8 w-8" />}
            title="Waiting for a cucumber"
            hint="Place a cucumber in frame. The latest grade result will appear here in real time."
          />
        )}
      </Card>

      <Card title="Arm Status" icon={<Armchair className="h-4 w-4 text-accent" />}>
        <div className="flex items-center justify-between">
          <Pill label={armStatus} />
          <span className="text-xs text-muted">topic /arm/sort_status</span>
        </div>
      </Card>

      <Card title="Recent Results" className="min-h-0 flex-1">
        {history.length === 0 ? (
          <p className="py-6 text-center text-xs text-faint">No results yet.</p>
        ) : (
          <ul className="max-h-64 space-y-1 overflow-auto pr-1">
            {history.map((r, i) => (
              <li
                key={`${r.id}-${i}`}
                className="flex items-center justify-between rounded-lg border border-line bg-surface-2 px-3 py-2"
              >
                <div className="flex items-center gap-2.5">
                  <GradeBadge grade={r.grade} size="sm" />
                  <span className="text-xs font-medium text-fg">#{r.id}</span>
                </div>
                <span className="text-[11px] text-faint">{formatClock(r.timestamp)}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}

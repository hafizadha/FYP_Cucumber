import { defectGradeLabel } from '../lib/defects'
import { useState } from 'react'
import { LoaderCircle, Trash2, X } from 'lucide-react'
import type { CucumberRecord } from '../types'
import { Card, GradeBadge, MetricBar, Pill, Stat } from './ui'
import {
  formatConfidence,
  formatCurvatureCategory,
  formatPct,
  formatRatio,
  formatTimestamp,
} from '../lib/format'

const IMAGES: { key: keyof CucumberRecord['images']; label: string }[] = [
  { key: 'roi', label: 'ROI · Segmentation Mask' },
  { key: 'colorOverlay', label: 'Colour Segmentation' },
  { key: 'curvatureOverlay', label: 'Curvature Summary' },
  { key: 'defects', label: 'Defect Segmentation' },
]

export function RecordDetail({
  record,
  onClose,
  onDelete,
}: {
  record: CucumberRecord
  onClose: () => void
  onDelete: () => Promise<void>
}) {
  const [confirming, setConfirming] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const remove = async () => {
    setDeleting(true)
    setError(null)
    try {
      await onDelete()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete record.')
      setDeleting(false)
    }
  }

  const available = IMAGES.filter((i) => record.images[i.key])
  const curvatureLabel = formatCurvatureCategory(record.curvature.category)

  return (
    <div className="flex h-full flex-col gap-4">
      <Card
        title={
          <span className="flex items-center gap-2">
            Analysis · <span className="text-muted">#{record.id}</span>
          </span>
        }
        actions={
          <div className="flex items-center gap-1">
            {confirming ? (
              <>
                <span className="text-xs text-muted">Delete this record?</span>
                <button
                  type="button"
                  onClick={() => setConfirming(false)}
                  disabled={deleting}
                  className="rounded-md border border-line bg-surface px-2 py-1 text-xs font-medium text-muted transition hover:text-fg disabled:opacity-40"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={remove}
                  disabled={deleting}
                  className="inline-flex items-center gap-1 rounded-md bg-grade-c px-2 py-1 text-xs font-semibold text-bg transition hover:opacity-90 disabled:opacity-40"
                >
                  {deleting && <LoaderCircle className="h-3 w-3 animate-spin" />}
                  {deleting ? 'Deleting…' : 'Delete'}
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => setConfirming(true)}
                className="rounded-md p-1 text-muted transition hover:bg-surface-3 hover:text-grade-c"
                aria-label="Delete record"
                title="Delete record"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="rounded-md p-1 text-muted transition hover:bg-surface-3 hover:text-fg"
              aria-label="Close detail"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        }
      >
        {error && <p className="mb-3 text-xs font-medium text-grade-c">{error}</p>}
        <div className="flex items-center gap-4">
          <GradeBadge grade={record.grade} size="lg" />
          <div>
            <div className="text-xs text-muted">{formatTimestamp(record.timestamp)}</div>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-fg">
                {formatConfidence(record.confidence)} confidence
              </span>
              {record.flags.filter((flag) => flag !== 'no_grasp').map((f) => (
                <Pill key={f} label={f.toUpperCase()} />
              ))}
              {record.armStatus && <Pill label={record.armStatus} />}
            </div>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-3 gap-2">
          <Stat label="Curvature" value={curvatureLabel} sub={`ratio ${formatRatio(record.curvature.ratio)}`} />
          <Stat label="Colour" value={record.colour.grade} sub={`yellow ${formatPct(record.colour.yellowPct)}`} />
          <Stat
            label="Defects"
            value={defectGradeLabel(record.defects)}
            sub={`rot ${formatPct(record.defects.rotPct)} · scar ${formatPct(record.defects.scarPct)}`}
          />
        </div>

        <div className="mt-4 space-y-3">
          <MetricBar label="Curvature ratio (RMS / chord)" value={record.curvature.ratio * 100} tone="green" display={formatRatio(record.curvature.ratio)} />
          <MetricBar label="Green" value={record.colour.greenPct} tone="green" display={formatPct(record.colour.greenPct)} />
          <MetricBar label="Yellow" value={record.colour.yellowPct} tone="yellow" display={formatPct(record.colour.yellowPct)} />
          <MetricBar label="Rot" value={record.defects.rotPct} tone="rot" max={5} display={formatPct(record.defects.rotPct)} />
          <MetricBar label="Scar" value={record.defects.scarPct} tone="scar" max={33} display={formatPct(record.defects.scarPct)} />
        </div>

      </Card>

      {available.length > 0 && (
        <div className="grid grid-cols-2 gap-4">
          {available.map(({ key, label }) => (
            <figure key={key} className="overflow-hidden rounded-xl border border-line bg-surface">
              <img
                src={record.images[key]}
                alt={label}
                className="h-44 w-full object-contain bg-black"
              />
              <figcaption className="border-t border-line px-3 py-2 text-xs text-muted">
                {label}
              </figcaption>
            </figure>
          ))}
        </div>
      )}
    </div>
  )
}

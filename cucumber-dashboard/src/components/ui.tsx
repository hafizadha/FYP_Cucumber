import type { ReactNode } from 'react'
import type { Grade } from '../types'

export function Card({
  title,
  icon,
  actions,
  children,
  className = '',
}: {
  title?: ReactNode
  icon?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section
      className={`rounded-xl border border-line bg-surface ${className}`}
    >
      {(title || actions) && (
        <header className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-fg">
            {icon}
            {title}
          </h2>
          {actions}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  )
}

export function Stat({
  label,
  value,
  sub,
}: {
  label: string
  value: ReactNode
  sub?: ReactNode
}) {
  return (
    <div className="rounded-lg border border-line bg-surface-2 px-3 py-2.5">
      <div className="text-[11px] font-medium uppercase tracking-wide text-faint">
        {label}
      </div>
      <div className="mt-0.5 text-lg font-semibold leading-tight text-fg">
        {value}
      </div>
      {sub && <div className="text-[11px] text-muted">{sub}</div>}
    </div>
  )
}

const GRADE_STYLES: Record<Grade, string> = {
  A: 'bg-grade-a/15 text-grade-a ring-grade-a/40',
  B: 'bg-grade-b/15 text-grade-b ring-grade-b/40',
  C: 'bg-grade-c/15 text-grade-c ring-grade-c/40',
}

export function GradeBadge({ grade, size = 'md' }: { grade: Grade; size?: 'sm' | 'md' | 'lg' }) {
  const dims =
    size === 'lg'
      ? 'h-16 w-16 text-3xl'
      : size === 'sm'
        ? 'h-7 w-7 text-sm'
        : 'h-9 w-9 text-lg'
  return (
    <span
      className={`inline-flex items-center justify-center rounded-lg font-bold ring-1 ${dims} ${GRADE_STYLES[grade]}`}
      title={`Grade ${grade}`}
    >
      {grade}
    </span>
  )
}

const PILL_TONES: Record<string, string> = {
  STRAIGHT: 'bg-grade-a/10 text-grade-a ring-grade-a/30',
  CROOKED: 'bg-grade-c/10 text-grade-c ring-grade-c/30',
  NONE: 'bg-grade-a/10 text-grade-a ring-grade-a/30',
  MINOR: 'bg-grade-b/10 text-grade-b ring-grade-b/30',
  MAJOR: 'bg-grade-b/10 text-grade-b ring-grade-b/30',
  SEVERE: 'bg-grade-c/10 text-grade-c ring-grade-c/30',
  UNKNOWN: 'bg-faint/10 text-muted ring-faint/30',
  IDLE: 'bg-faint/10 text-muted ring-faint/30',
  GRADING: 'bg-accent/10 text-accent ring-accent/30',
  SORTING: 'bg-grade-b/10 text-grade-b ring-grade-b/30',
  SORTED: 'bg-grade-a/10 text-grade-a ring-grade-a/30',
  ERROR: 'bg-grade-c/10 text-grade-c ring-grade-c/30',
}

export function Pill({ label }: { label: string }) {
  const tone = PILL_TONES[label] ?? 'bg-faint/10 text-muted ring-faint/30'
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ${tone}`}
    >
      {label.replaceAll('_', ' ')}
    </span>
  )
}

const BAR_TONES: Record<string, string> = {
  green: 'bg-grade-a',
  yellow: 'bg-grade-b',
  glare: 'bg-faint',
  rot: 'bg-grade-c',
  scar: 'bg-grade-b',
}

export function MetricBar({
  label,
  value,
  display,
  tone = 'green',
  max = 100,
}: {
  label: string
  value: number
  display?: string
  tone?: keyof typeof BAR_TONES
  max?: number
}) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100))
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-xs">
        <span className="text-muted">{label}</span>
        <span className="font-medium text-fg">{display ?? `${value.toFixed(1)}`}</span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-surface-3">
        <div
          className={`h-full rounded-full transition-all ${BAR_TONES[tone]}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}

export function EmptyState({
  icon,
  title,
  hint,
}: {
  icon?: ReactNode
  title: string
  hint?: string
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-16 text-center">
      {icon && <div className="text-faint">{icon}</div>}
      <p className="text-sm font-medium text-muted">{title}</p>
      {hint && <p className="max-w-xs text-xs text-faint">{hint}</p>}
    </div>
  )
}

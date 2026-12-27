export interface DonutSegment {
  label: string
  value: number
  color: string
}

export function DonutChart({
  segments,
  centerLabel,
  centerValue,
}: {
  segments: DonutSegment[]
  centerLabel: string
  centerValue: string
}) {
  const total = segments.reduce((sum, segment) => sum + segment.value, 0)
  const radius = 60
  const circumference = 2 * Math.PI * radius
  let offset = 0

  return (
    <div className="flex flex-col items-center gap-4 sm:flex-row sm:justify-center">
      <div className="relative h-40 w-40 shrink-0">
        <svg viewBox="0 0 160 160" className="h-full w-full -rotate-90">
          <circle
            cx="80"
            cy="80"
            r={radius}
            fill="none"
            stroke="var(--color-surface-3)"
            strokeWidth="16"
          />
          {total > 0 &&
            segments.map((segment) => {
              const fraction = segment.value / total
              const dash = fraction * circumference
              const element = (
                <circle
                  key={segment.label}
                  cx="80"
                  cy="80"
                  r={radius}
                  fill="none"
                  stroke={segment.color}
                  strokeWidth="16"
                  strokeDasharray={`${dash} ${circumference - dash}`}
                  strokeDashoffset={-offset * circumference}
                >
                  <title>
                    {segment.label}: {segment.value} (
                    {(fraction * 100).toFixed(1)}%)
                  </title>
                </circle>
              )
              offset += fraction
              return element
            })}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold text-fg">{centerValue}</span>
          <span className="text-[10px] uppercase tracking-wide text-faint">
            {centerLabel}
          </span>
        </div>
      </div>
      <ul className="grid w-full max-w-[180px] gap-1.5">
        {segments.map((segment) => (
          <li
            key={segment.label}
            className="flex items-center justify-between gap-2 text-xs"
          >
            <span className="flex items-center gap-2 text-muted">
              <span
                className="h-2.5 w-2.5 rounded-sm"
                style={{ backgroundColor: segment.color }}
              />
              {segment.label}
            </span>
            <span className="font-medium text-fg">{segment.value}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export interface ChartSeries {
  key: string
  label: string
  color: string
}

export interface StackedPoint {
  label: string
  values: Record<string, number>
}

export function StackedBars({
  points,
  series,
  height = 180,
  emptyLabel = 'No data for this range',
}: {
  points: StackedPoint[]
  series: ChartSeries[]
  height?: number
  emptyLabel?: string
}) {
  const totals = points.map((point) =>
    series.reduce((sum, item) => sum + (point.values[item.key] ?? 0), 0),
  )
  const max = Math.max(1, ...totals)

  if (points.length === 0) {
    return (
      <div
        className="flex items-center justify-center text-xs text-faint"
        style={{ height }}
      >
        {emptyLabel}
      </div>
    )
  }

  const labelStep = Math.max(1, Math.ceil(points.length / 8))

  return (
    <div>
      <div className="flex items-end gap-[3px]" style={{ height }}>
        {points.map((point, index) => {
          const total = totals[index]
          return (
            <div
              key={point.label}
              className="group relative flex h-full flex-1 flex-col-reverse justify-start"
              title={`${point.label}: ${total} total · ${series
                .map((item) => `${item.label} ${point.values[item.key] ?? 0}`)
                .join(' · ')}`}
            >
              <div
                className="flex w-full flex-col-reverse overflow-hidden rounded-t-sm transition-[height]"
                style={{
                  height: `${(total / max) * 100}%`,
                  minHeight: total > 0 ? 3 : 0,
                }}
              >
                {series.map((item) => {
                  const value = point.values[item.key] ?? 0
                  if (value === 0) return null
                  return (
                    <div
                      key={item.key}
                      className="w-full opacity-80 transition group-hover:opacity-100"
                      style={{
                        height: `${(value / total) * 100}%`,
                        backgroundColor: item.color,
                      }}
                    />
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>
      <div className="mt-2 flex items-center justify-between text-[10px] text-faint">
        {points
          .filter(
            (_, index) =>
              index % labelStep === 0 || index === points.length - 1,
          )
          .map((point) => (
            <span key={point.label}>{point.label.slice(5)}</span>
          ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-3">
        {series.map((item) => (
          <span key={item.key} className="flex items-center gap-1.5 text-[11px] text-muted">
            <span
              className="h-2 w-2 rounded-sm"
              style={{ backgroundColor: item.color }}
            />
            {item.label}
          </span>
        ))}
      </div>
    </div>
  )
}

export interface ColumnPoint {
  label: string
  value: number
}

export function ColumnChart({
  data,
  color = 'var(--color-accent)',
  height = 160,
  emptyLabel = 'No data for this range',
}: {
  data: ColumnPoint[]
  color?: string
  height?: number
  emptyLabel?: string
}) {
  const max = Math.max(1, ...data.map((point) => point.value))
  if (data.every((point) => point.value === 0)) {
    return (
      <div
        className="flex items-center justify-center text-xs text-faint"
        style={{ height }}
      >
        {emptyLabel}
      </div>
    )
  }

  return (
    <div>
      <div className="flex items-end gap-1.5" style={{ height }}>
        {data.map((point) => (
          <div
            key={point.label}
            className="group flex h-full flex-1 flex-col justify-end"
            title={`${point.label}: ${point.value}`}
          >
            <div
              className="w-full rounded-t-sm opacity-80 transition group-hover:opacity-100"
              style={{
                height: `${(point.value / max) * 100}%`,
                minHeight: point.value > 0 ? 3 : 0,
                backgroundColor: color,
              }}
            />
          </div>
        ))}
      </div>
      <div className="mt-2 flex items-center gap-1.5">
        {data.map((point) => (
          <span
            key={point.label}
            className="flex-1 text-center text-[9px] leading-tight text-faint"
          >
            {point.label.replace('%', '')}
          </span>
        ))}
      </div>
    </div>
  )
}

export interface DistributionItem {
  label: string
  value: number
  color: string
}

export function DistributionRows({
  items,
  emptyLabel = 'No data for this range',
}: {
  items: DistributionItem[]
  emptyLabel?: string
}) {
  const total = items.reduce((sum, item) => sum + item.value, 0)
  if (total === 0) {
    return <p className="py-6 text-center text-xs text-faint">{emptyLabel}</p>
  }

  return (
    <ul className="space-y-3">
      {items.map((item) => {
        const pct = (item.value / total) * 100
        return (
          <li key={item.label}>
            <div className="mb-1 flex items-center justify-between text-xs">
              <span className="flex items-center gap-2 text-muted">
                <span
                  className="h-2.5 w-2.5 rounded-sm"
                  style={{ backgroundColor: item.color }}
                />
                {item.label.replaceAll('_', ' ')}
              </span>
              <span className="font-medium text-fg">
                {item.value}
                <span className="ml-1 text-faint">({pct.toFixed(0)}%)</span>
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-3">
              <div
                className="h-full rounded-full transition-all"
                style={{ width: `${pct}%`, backgroundColor: item.color }}
              />
            </div>
          </li>
        )
      })}
    </ul>
  )
}

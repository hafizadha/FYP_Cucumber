import { useEffect, useMemo, useState } from 'react'
import { Database, Download, LoaderCircle, Search, Trash2, Upload } from 'lucide-react'
import { defectGradeLabel } from '../lib/defects'
import type { Grade } from '../types'
import { useRecordsStore } from '../store/records'
import { RecordDetail } from '../components/RecordDetail'
import { UploadInferenceDialog } from '../components/UploadInferenceDialog'
import { EmptyState, GradeBadge, Pill } from '../components/ui'
import { formatConfidence, formatTimestamp, normalizeCurvatureCategory } from '../lib/format'

const FILTERS: { value: Grade | 'ALL'; label: string }[] = [
  { value: 'ALL', label: 'All' },
  { value: 'A', label: 'A' },
  { value: 'B', label: 'B' },
  { value: 'C', label: 'C' },
]

export function RecordsTab() {
  const records = useRecordsStore((s) => s.records)
  const loading = useRecordsStore((s) => s.loading)
  const selectedId = useRecordsStore((s) => s.selectedId)
  const filterGrade = useRecordsStore((s) => s.filterGrade)
  const search = useRecordsStore((s) => s.search)
  const load = useRecordsStore((s) => s.load)
  const deleteRecord = useRecordsStore((s) => s.deleteRecord)
  const select = useRecordsStore((s) => s.select)
  const setFilterGrade = useRecordsStore((s) => s.setFilterGrade)
  const setSearch = useRecordsStore((s) => s.setSearch)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [checkedIds, setCheckedIds] = useState<Set<string>>(new Set())
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.ctrlKey && event.shiftKey && event.key.toLowerCase() === 'u') {
        event.preventDefault()
        setUploadOpen(true)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  const selected = records.find((r) => r.id === selectedId) ?? null

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return records.filter((r) => {
      if (filterGrade !== 'ALL' && r.grade !== filterGrade) return false
      if (q && !r.id.toLowerCase().includes(q)) return false
      return true
    })
  }, [records, filterGrade, search])

  const exportReport = () => {
    const rows = [
      [
        'Timestamp', 'Curvature', 'Curvature ratio', 'Colour grade', 'Green %',
        'Yellow %', 'Glare %', 'Defect grade', 'Rot %', 'Scar %', 'Confidence',
        'Assigned grade',
      ],
      ...filtered.map(({ timestamp, curvature, colour, defects, confidence, grade }) => [
        timestamp, normalizeCurvatureCategory(curvature.category), curvature.ratio,
        colour.grade, colour.greenPct, colour.yellowPct, colour.glarePct,
        defects.category, defects.rotPct, defects.scarPct, confidence, grade,
      ]),
    ]
    const csv = rows.map((row) => row.map((value) => {
      const text = String(value ?? '')
      const safeText = typeof value === 'string' && /^[\s]*[=+@-]/.test(text) ? `'${text}` : text
      return `"${safeText.replaceAll('"', '""')}"`
    }).join(',')).join('\r\n')

    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'grading-report.csv'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  const checkedRecords = records.filter((record) => checkedIds.has(record.id))
  const hiddenCheckedCount = checkedRecords.length - filtered.filter((record) => checkedIds.has(record.id)).length
  const allFilteredChecked = filtered.length > 0 && filtered.every((record) => checkedIds.has(record.id))

  const toggleRecord = (id: string) => {
    setConfirmDelete(false)
    setDeleteError(null)
    setCheckedIds((previous) => {
      const next = new Set(previous)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const toggleFiltered = () => {
    setConfirmDelete(false)
    setDeleteError(null)
    setCheckedIds((previous) => {
      const next = new Set(previous)
      for (const record of filtered) {
        if (allFilteredChecked) next.delete(record.id)
        else next.add(record.id)
      }
      return next
    })
  }

  const deleteSelected = async () => {
    setDeleting(true)
    setDeleteError(null)
    const failed = new Set<string>()
    // Use the existing API so deletion also works when connected to the ROS bridge.
    for (const record of checkedRecords) {
      try {
        await deleteRecord(record.id)
      } catch {
        failed.add(record.id)
      }
    }
    setCheckedIds(failed)
    setDeleting(false)
    setConfirmDelete(false)
    if (failed.size) {
      setDeleteError(`${failed.size} record(s) could not be deleted. They remain selected; please retry.`)
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[360px_1fr]">
      <div className="flex flex-col gap-3">
        <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3">
          <Search className="h-4 w-4 text-faint" />
          <input
            value={search}
            disabled={deleting}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by ID…"
            className="w-full bg-transparent py-2.5 text-sm text-fg outline-none placeholder:text-faint"
          />
        </div>

        <div className="flex items-center gap-1.5">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              type="button"
              disabled={deleting}
              onClick={() => setFilterGrade(f.value)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                filterGrade === f.value
                  ? 'bg-accent text-bg'
                  : 'bg-surface text-muted hover:bg-surface-3 hover:text-fg'
              }`}
            >
              {f.label}
            </button>
          ))}
          <button
            type="button"
            disabled={loading || deleting || filtered.length === 0}
            onClick={exportReport}
            title="Download the filtered records as CSV"
            className="ml-auto inline-flex items-center gap-1 whitespace-nowrap rounded-md border border-line px-2 py-1.5 text-xs font-medium text-muted transition hover:bg-surface-3 hover:text-fg disabled:opacity-40"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
          <button
            type="button"
            onClick={() => setUploadOpen(true)}
            aria-label="Upload a cucumber image for inference"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md text-faint opacity-0 transition hover:bg-surface-3 hover:text-accent hover:opacity-100 focus-visible:opacity-100"
          >
            <Upload className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="space-y-2 rounded-lg border border-line bg-surface p-3">
          <div className="flex items-center justify-between gap-2">
            <label className="flex items-center gap-2 text-xs text-muted">
              <input
                type="checkbox"
                aria-label="Select all filtered records"
                checked={allFilteredChecked}
                ref={(element) => {
                  if (element) element.indeterminate = !allFilteredChecked && filtered.some((record) => checkedIds.has(record.id))
                }}
                onChange={toggleFiltered}
                disabled={deleting || loading || filtered.length === 0}
                className="accent-accent"
              />
              Select all filtered ({filtered.length})
            </label>
            <span className="text-xs text-muted" aria-live="polite">{checkedRecords.length} selected</span>
          </div>
          {checkedRecords.length > 0 && (
            <>
              {hiddenCheckedCount > 0 && <p className="text-xs text-faint">{hiddenCheckedCount} selected record(s) are hidden by the current filters.</p>}
              {confirmDelete ? (
                <div role="alertdialog" aria-label="Confirm bulk deletion" className="space-y-2">
                  <p className="text-xs text-fg">Delete {checkedRecords.length} selected records and their images? This cannot be undone in the dashboard.</p>
                  <div className="flex gap-2">
                    <button type="button" disabled={deleting} onClick={deleteSelected} className="inline-flex items-center gap-1 rounded-md bg-grade-c px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50">
                      {deleting ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
                      {deleting ? 'Deleting…' : `Confirm delete ${checkedRecords.length}`}
                    </button>
                    <button type="button" disabled={deleting} onClick={() => setConfirmDelete(false)} className="rounded-md border border-line px-3 py-1.5 text-xs text-muted disabled:opacity-50">Cancel</button>
                  </div>
                </div>
              ) : (
                <div className="flex gap-2">
                  <button type="button" onClick={() => setConfirmDelete(true)} className="inline-flex items-center gap-1 rounded-md border border-grade-c/30 px-3 py-1.5 text-xs text-grade-c">
                    <Trash2 className="h-3.5 w-3.5" /> Delete selected ({checkedRecords.length})
                  </button>
                  <button type="button" onClick={() => { setCheckedIds(new Set()); setDeleteError(null) }} className="rounded-md px-3 py-1.5 text-xs text-muted">Clear selection</button>
                </div>
              )}
            </>
          )}
          {deleteError && <p role="alert" className="text-xs text-grade-c">{deleteError}</p>}
        </div>

        <div className="max-h-[calc(100vh-220px)] overflow-auto rounded-xl border border-line bg-surface">
          {loading ? (
            <EmptyState icon={<Database className="h-8 w-8" />} title="Loading records…" />
          ) : filtered.length === 0 ? (
            <EmptyState title="No records found" hint="Adjust filters or run an analysis to populate records." />
          ) : (
            <ul className="divide-y divide-line">
              {filtered.map((r) => (
                <li key={r.id} className="flex items-center pl-3">
                  <input
                    type="checkbox"
                    aria-label={`Select record ${r.id}`}
                    checked={checkedIds.has(r.id)}
                    onChange={() => toggleRecord(r.id)}
                    disabled={deleting}
                    className="shrink-0 accent-accent"
                  />
                  <button
                    type="button"
                    onClick={() => select(r.id)}
                    className={`flex w-full items-center gap-3 px-3 py-2.5 text-left transition hover:bg-surface-2 ${
                      selectedId === r.id ? 'bg-surface-2' : ''
                    }`}
                  >
                    {r.images.roi ? (
                      <img
                        src={r.images.roi}
                        alt=""
                        className="h-11 w-11 shrink-0 rounded-md bg-black object-contain"
                      />
                    ) : (
                      <div className="h-11 w-11 shrink-0 rounded-md bg-surface-3" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-sm font-semibold text-fg">#{r.id}</span>
                        <GradeBadge grade={r.grade} size="sm" />
                      </div>
                      <div className="mt-0.5 flex items-center gap-2 text-[11px] text-faint">
                        <span>{formatTimestamp(r.timestamp)}</span>
                        <span>· {formatConfidence(r.confidence)}</span>
                      </div>
                      <div className="mt-1 flex flex-wrap gap-1">
                        <Pill label={normalizeCurvatureCategory(r.curvature.category)} />
                        <Pill label={`Defects: ${defectGradeLabel(r.defects)}`} />
                      </div>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div>
        {selected ? (
          <RecordDetail
            key={selected.id}
            record={selected}
            onClose={() => select(null)}
            onDelete={() => deleteRecord(selected.id)}
          />
        ) : (
          <EmptyState
            icon={<Database className="h-8 w-8" />}
            title="Select a record"
            hint="Click a record on the left to view its full analysis and images."
          />
        )}
      </div>

      <UploadInferenceDialog open={uploadOpen} onClose={() => setUploadOpen(false)} />
    </div>
  )
}

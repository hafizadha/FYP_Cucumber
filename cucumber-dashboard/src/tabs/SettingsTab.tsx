import { useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { RotateCcw, Save, Settings2, SlidersHorizontal } from 'lucide-react'
import type { ThresholdSettings } from '../types'
import { useSettingsStore } from '../store/settings'
import { getApi } from '../api/client'
import { DEFAULT_THRESHOLDS } from '../lib/defaults'
import { Card } from '../components/ui'

function Num({
  label,
  value,
  onChange,
  step = 0.01,
  min,
  max,
  hint,
}: {
  label: string
  value: number
  onChange: (v: number) => void
  step?: number
  min?: number
  max?: number
  hint?: string
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-xs font-medium text-muted">{label}</span>
      <input
        type="number"
        value={value}
        step={step}
        min={min}
        max={max}
        onChange={(e) => {
          const v = e.target.valueAsNumber
          if (!Number.isNaN(v)) onChange(v)
        }}
        className="rounded-md border border-line bg-surface-2 px-2.5 py-2 text-sm text-fg outline-none transition focus:border-accent"
      />
      {hint && <span className="text-[10px] text-faint">{hint}</span>}
    </label>
  )
}

function Toggle({
  label,
  checked,
  onChange,
}: {
  label: string
  checked: boolean
  onChange: (v: boolean) => void
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="flex items-center justify-between gap-3 rounded-md border border-line bg-surface-2 px-3 py-2.5 text-left"
    >
      <span className="text-xs font-medium text-muted">{label}</span>
      <span
        className={`relative h-5 w-9 shrink-0 rounded-full transition ${checked ? 'bg-accent' : 'bg-surface-3'}`}
      >
        <span
          className={`absolute top-0.5 h-4 w-4 rounded-full bg-white transition-all ${
            checked ? 'left-[18px]' : 'left-0.5'
          }`}
        />
      </span>
    </button>
  )
}

function Section({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: ReactNode
}) {
  return (
    <Card title={title}>
      {description && <p className="-mt-1 mb-3 text-xs text-faint">{description}</p>}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">{children}</div>
    </Card>
  )
}

export function SettingsTab() {
  const thresholds = useSettingsStore((s) => s.thresholds)
  const connection = useSettingsStore((s) => s.connection)
  const saveThresholds = useSettingsStore((s) => s.saveThresholds)
  const updateThresholds = useSettingsStore((s) => s.updateThresholds)
  const updateConnection = useSettingsStore((s) => s.updateConnection)
  const resetThresholds = useSettingsStore((s) => s.resetThresholds)

  const [draft, setDraft] = useState<ThresholdSettings>(thresholds)
  const [saved, setSaved] = useState(false)

  // Pull the live values from Module_1/config.yaml so the form never shows a
  // stale localStorage copy and "Save changes" cannot silently revert newer
  // defaults (e.g. the widened yellow band) with old values.
  useEffect(() => {
    let cancelled = false
    getApi()
      .getThresholds()
      .then((loaded) => {
        if (cancelled) return
        updateThresholds(loaded)
        setDraft(loaded)
      })
      .catch(() => {
        // Backend offline: keep the last persisted/local values.
      })
    return () => {
      cancelled = true
    }
  }, [updateThresholds])

  const dirty = useMemo(
    () => JSON.stringify(draft) !== JSON.stringify(thresholds),
    [draft, thresholds],
  )

  const set = <K extends keyof ThresholdSettings>(
    group: K,
    key: keyof ThresholdSettings[K],
    value: number | boolean,
  ) => {
    setDraft((d) => ({
      ...d,
      [group]: { ...d[group], [key]: value },
    }))
  }

  const handleSave = async () => {
    await saveThresholds(draft)
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  const handleRestoreDefaults = () => {
    setDraft(DEFAULT_THRESHOLDS)
    resetThresholds()
  }

  const c = draft.colour
  const cu = draft.curvature
  const def = draft.defects
  const inf = draft.inference

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-fg">Grading Thresholds</h2>
          <p className="text-xs text-muted">
            Mirrors <span className="font-mono">Module_1/config.yaml</span> — synced to the
            backend on save.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {saved && <span className="text-xs font-medium text-grade-a">Saved</span>}
          <button
            type="button"
            onClick={() => setDraft(thresholds)}
            disabled={!dirty}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-3 py-2 text-xs font-medium text-muted transition hover:text-fg disabled:opacity-40"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset
          </button>
          <button
            type="button"
            onClick={handleSave}
            disabled={!dirty}
            className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3 py-2 text-xs font-semibold text-bg transition hover:bg-accent-strong disabled:opacity-40"
          >
            <Save className="h-3.5 w-3.5" /> Save changes
          </button>
        </div>
      </div>

      <Section
        title="Curvature"
        description="ratio = RMS perpendicular deviation / tip-to-tip chord. Grade A at or below the crooked threshold. Grade B above it."
      >
        <Num label="Crooked threshold" value={cu.crookedThreshold} onChange={(v) => set('curvature', 'crookedThreshold', v)} step={0.01} min={0} max={1} />
        <Num label="Smoothing window (px)" value={cu.smoothWindow} onChange={(v) => set('curvature', 'smoothWindow', v)} step={1} min={1} max={51} />
      </Section>

      <Section
        title="Colour"
        description="HSV two-zone gating + CIELAB confirmation. Grade A at or below the A limit. Grade C at or above the C threshold."
      >
        <Num label="Grade A yellow %" value={c.gradeAYellowPct} onChange={(v) => set('colour', 'gradeAYellowPct', v)} step={0.5} min={0} max={100} />
        <Num label="Grade C yellow threshold %" value={c.gradeBYellowPct} onChange={(v) => set('colour', 'gradeBYellowPct', v)} step={0.5} min={0} max={100} />
        <Num label="Glare reject %" value={c.glareRejectPct} onChange={(v) => set('colour', 'glareRejectPct', v)} step={1} min={0} max={100} />
        <Num label="Glare saturation max" value={c.glareSatMax} onChange={(v) => set('colour', 'glareSatMax', v)} step={1} min={0} max={255} />
        <Num label="Glare value min" value={c.glareValMin} onChange={(v) => set('colour', 'glareValMin', v)} step={1} min={0} max={255} />
        <Num label="Yellow hue min" value={c.yellowHMin} onChange={(v) => set('colour', 'yellowHMin', v)} step={1} min={0} max={179} />
        <Num label="Core hue max" value={c.yellowCoreHMax} onChange={(v) => set('colour', 'yellowCoreHMax', v)} step={1} min={0} max={179} />
        <Num label="Core saturation min" value={c.yellowCoreSMin} onChange={(v) => set('colour', 'yellowCoreSMin', v)} step={1} min={0} max={255} />
        <Num label="Border hue max" value={c.yellowBorderHMax} onChange={(v) => set('colour', 'yellowBorderHMax', v)} step={1} min={0} max={179} />
        <Num label="Border saturation min" value={c.yellowBorderSMin} onChange={(v) => set('colour', 'yellowBorderSMin', v)} step={1} min={0} max={255} />
        <Num label="Yellow b* floor" value={c.yellowBMin} onChange={(v) => set('colour', 'yellowBMin', v)} step={1} min={0} max={127} />
        <Num label="Edge erode (px)" value={c.edgeErode} onChange={(v) => set('colour', 'edgeErode', v)} step={1} min={0} max={10} />
      </Section>

      <Section
        title="Defects"
        description="Grade A when rot and scar are both within their A limits. Grade C when either exceeds its C limit. Grade B otherwise."
      >
        <Num label="Rot grade A limit %" value={def.rotGradeAPct} onChange={(v) => set('defects', 'rotGradeAPct', v)} step={0.5} min={0} max={100} />
        <Num label="Rot grade C limit %" value={def.rotSeverePct} onChange={(v) => set('defects', 'rotSeverePct', v)} step={0.5} min={0} max={100} />
        <Num label="Scar A/B limit %" value={def.scarMajorPct} onChange={(v) => set('defects', 'scarMajorPct', v)} step={0.5} min={0} max={100} />
        <Num label="Scar grade C limit %" value={def.scarSeverePct} onChange={(v) => set('defects', 'scarSeverePct', v)} step={0.5} min={0} max={100} />
        <Num label="Confidence" value={def.conf} onChange={(v) => set('defects', 'conf', v)} step={0.05} min={0} max={1} />
        <Num label="IoU" value={def.iou} onChange={(v) => set('defects', 'iou', v)} step={0.05} min={0} max={1} />
        <Num label="Image size" value={def.imgsz} onChange={(v) => set('defects', 'imgsz', v)} step={32} min={320} max={2048} />
      </Section>

      <Section title="Inference" description="Cucumber segmentation model parameters.">
        <Num label="Confidence" value={inf.conf} onChange={(v) => set('inference', 'conf', v)} step={0.05} min={0} max={1} />
        <Num label="IoU" value={inf.iou} onChange={(v) => set('inference', 'iou', v)} step={0.05} min={0} max={1} />
        <Num label="Image size" value={inf.imgsz} onChange={(v) => set('inference', 'imgsz', v)} step={32} min={320} max={2048} />
        <Toggle label="Retina masks" checked={inf.retinaMasks} onChange={(v) => set('inference', 'retinaMasks', v)} />
      </Section>

      <Section title="Grading" description="Confidence floor below which a low_confidence flag is raised.">
        <Num label="Confidence floor" value={draft.grading.confidenceFloor} onChange={(v) => set('grading', 'confidenceFloor', v)} step={0.05} min={0} max={1} />
      </Section>

      <Card title="Backend Connection" icon={<Settings2 className="h-4 w-4 text-accent" />}>
        <p className="-mt-1 mb-3 text-xs text-faint">
          Robot dashboard HTTP endpoint. Changes are saved
          locally and used for the next request.
        </p>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          <label className="flex flex-col gap-1">
            <span className="text-xs font-medium text-muted">API base URL</span>
            <input
              value={connection.apiBaseUrl}
              onChange={(e) => updateConnection({ ...connection, apiBaseUrl: e.target.value })}
              className="rounded-md border border-line bg-surface-2 px-2.5 py-2 text-sm text-fg outline-none transition focus:border-accent"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-xs font-medium text-muted">Live refresh (ms)</span>
            <input
              type="number"
              value={connection.liveRefreshMs}
              onChange={(e) =>
                updateConnection({ ...connection, liveRefreshMs: e.target.valueAsNumber })
              }
              className="rounded-md border border-line bg-surface-2 px-2.5 py-2 text-sm text-fg outline-none transition focus:border-accent"
            />
          </label>
        </div>
      </Card>

      <div className="flex justify-end">
        <button
          type="button"
          onClick={handleRestoreDefaults}
          className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-3 py-2 text-xs font-medium text-muted transition hover:text-fg"
        >
          <SlidersHorizontal className="h-3.5 w-3.5" /> Restore defaults
        </button>
      </div>
    </div>
  )
}

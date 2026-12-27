import { useEffect, useRef, useState } from 'react'
import { ImageUp, LoaderCircle, Sparkles, Upload, X } from 'lucide-react'
import { useRecordsStore } from '../store/records'

export function UploadInferenceDialog({
  open,
  onClose,
}: {
  open: boolean
  onClose: () => void
}) {
  const inferImage = useRecordsStore((s) => s.inferImage)
  const inferring = useRecordsStore((s) => s.inferring)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const previewRef = useRef<string | null>(null)

  useEffect(() => {
    return () => {
      if (previewRef.current) URL.revokeObjectURL(previewRef.current)
    }
  }, [])

  const close = () => {
    if (previewRef.current) URL.revokeObjectURL(previewRef.current)
    previewRef.current = null
    setPreview(null)
    setFile(null)
    setDragging(false)
    setError(null)
    onClose()
  }

  useEffect(() => {
    if (!open) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !inferring) close()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  })

  const acceptFile = (next: File | undefined) => {
    if (!next) return
    if (!next.type.startsWith('image/')) {
      setError('Please choose an image file.')
      return
    }
    if (previewRef.current) URL.revokeObjectURL(previewRef.current)
    const url = URL.createObjectURL(next)
    previewRef.current = url
    setPreview(url)
    setFile(next)
    setError(null)
  }

  const run = async () => {
    if (!file || inferring) return
    setError(null)
    try {
      await inferImage(file)
      close()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Inference failed.')
    }
  }

  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-bg/80 p-4 backdrop-blur-sm"
      onMouseDown={() => {
        if (!inferring) close()
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="upload-inference-title"
        onMouseDown={(event) => event.stopPropagation()}
        className="w-full max-w-md overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl"
      >
        <header className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
          <div>
            <h2
              id="upload-inference-title"
              className="flex items-center gap-2 text-sm font-semibold text-fg"
            >
              <Sparkles className="h-4 w-4 text-accent" />
              Upload &amp; infer
            </h2>
            <p className="mt-0.5 text-xs text-faint">
              Drop a cucumber image and run it through the grading model.
            </p>
          </div>
          <button
            type="button"
            onClick={close}
            disabled={inferring}
            aria-label="Close upload dialog"
            className="rounded-md p-1 text-muted transition hover:bg-surface-3 hover:text-fg disabled:opacity-40"
          >
            <X className="h-4 w-4" />
          </button>
        </header>

        <div className="space-y-3 p-4">
          <input
            ref={inputRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={(event) => {
              acceptFile(event.target.files?.[0])
              event.target.value = ''
            }}
          />

          <div
            onDragOver={(event) => {
              event.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault()
              setDragging(false)
              acceptFile(event.dataTransfer.files?.[0])
            }}
            className={`overflow-hidden rounded-xl border border-dashed transition ${
              dragging ? 'border-accent bg-accent/5' : 'border-line bg-surface-2'
            }`}
          >
            {preview ? (
              <div>
                <img
                  src={preview}
                  alt="Selected cucumber"
                  className="h-56 w-full bg-black object-contain"
                />
                <div className="flex items-center justify-between gap-2 border-t border-line px-3 py-2">
                  <span className="min-w-0 truncate text-xs text-muted">{file?.name}</span>
                  <button
                    type="button"
                    onClick={() => inputRef.current?.click()}
                    className="shrink-0 text-xs font-medium text-accent hover:text-accent-strong"
                  >
                    Change
                  </button>
                </div>
              </div>
            ) : (
              <div className="flex h-56 flex-col items-center justify-center gap-2 px-4 text-center">
                <ImageUp className="h-8 w-8 text-faint" />
                <p className="text-sm font-medium text-muted">Drop a cucumber image here</p>
                <p className="text-xs text-faint">PNG, JPG, or WEBP</p>
                <button
                  type="button"
                  onClick={() => inputRef.current?.click()}
                  className="mt-1 inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-3 py-1.5 text-xs font-medium text-muted transition hover:text-fg"
                >
                  <Upload className="h-3.5 w-3.5" /> Browse files
                </button>
              </div>
            )}
          </div>

          {error && <p className="text-xs font-medium text-grade-c">{error}</p>}
        </div>

        <footer className="flex items-center justify-end gap-2 border-t border-line px-4 py-3">
          <button
            type="button"
            onClick={close}
            disabled={inferring}
            className="rounded-md border border-line bg-surface px-3 py-2 text-xs font-medium text-muted transition hover:text-fg disabled:opacity-40"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={run}
            disabled={!file || inferring}
            className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3 py-2 text-xs font-semibold text-bg transition hover:bg-accent-strong disabled:opacity-40"
          >
            {inferring ? (
              <LoaderCircle className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" />
            )}
            {inferring ? 'Running inference…' : 'Run inference'}
          </button>
        </footer>
      </div>
    </div>
  )
}

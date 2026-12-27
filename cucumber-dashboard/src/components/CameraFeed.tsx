import { Camera, VideoOff } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useLiveStore } from '../store/live'
import type { LiveFrame } from '../types'

const FRAME_TIMEOUT_MS = 2500
const CAMERA_STALE_MS = 4000

export function CameraFeed() {
  const instanceCount = useLiveStore((s) => s.frame.instanceIds.length)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [hasSignal, setHasSignal] = useState(false)

  useEffect(() => {
    const canvas = canvasRef.current
    const context = canvas?.getContext('2d')
    if (!canvas || !context) return

    let active = true
    let latestFrame: LiveFrame | null = null
    let requestedUrl: string | null = null
    let request: AbortController | null = null
    let staleTimer: number | undefined

    const drawLatest = async () => {
      const frame = latestFrame
      const url = frame?.url
      if (!active || request || !url || url === requestedUrl) return
      const controller = new AbortController()
      request = controller
      requestedUrl = url
      const timeout = window.setTimeout(() => controller.abort(), FRAME_TIMEOUT_MS)
      try {
        const response = await fetch(url, { signal: controller.signal })
        if (!response.ok) return
        const bitmap = await createImageBitmap(await response.blob())
        try {
          if (!active || controller.signal.aborted) return
          if (canvas.width !== bitmap.width) canvas.width = bitmap.width
          if (canvas.height !== bitmap.height) canvas.height = bitmap.height
          context.drawImage(bitmap, 0, 0)
          setHasSignal(true)
          window.clearTimeout(staleTimer)
          staleTimer = window.setTimeout(() => setHasSignal(false), CAMERA_STALE_MS)
        } finally {
          bitmap.close()
        }
      } catch {
        // Keep the last good image during a transient download or decode error.
      } finally {
        window.clearTimeout(timeout)
        request = null
        void drawLatest()
      }
    }

    const update = (state: ReturnType<typeof useLiveStore.getState>) => {
      latestFrame = state.connected ? state.frame : null
      if (!latestFrame?.url) {
        request?.abort()
        requestedUrl = null
        window.clearTimeout(staleTimer)
        setHasSignal(false)
      }
      void drawLatest()
    }
    const unsubscribe = useLiveStore.subscribe(update)
    update(useLiveStore.getState())
    return () => {
      active = false
      unsubscribe()
      request?.abort()
      window.clearTimeout(staleTimer)
    }
  }, [])

  return (
    <div className="relative flex h-full min-h-[360px] flex-col overflow-hidden rounded-xl border border-line bg-black">
      <div className="absolute left-3 top-3 z-10 flex items-center gap-2">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-black/60 px-2.5 py-1 text-[11px] font-semibold text-white backdrop-blur">
          <span
            className={`h-2 w-2 rounded-full ${
              hasSignal ? 'animate-pulse bg-grade-c' : 'bg-faint'
            }`}
          />
          {hasSignal ? 'LIVE' : 'OFFLINE'}
        </span>
      </div>

      <div className="absolute right-3 top-3 z-10 flex items-center gap-1.5 rounded-full bg-black/60 px-2.5 py-1 text-[11px] font-medium text-white/80 backdrop-blur">
        <Camera className="h-3 w-3" />
        Asta Pro · RGB
      </div>

      <canvas
        ref={canvasRef}
        role="img"
        aria-label="Robot camera feed"
        className={hasSignal ? 'h-full w-full object-contain' : 'hidden'}
      />
      {!hasSignal && (
        <div className="live-grid flex flex-1 flex-col items-center justify-center gap-3 text-faint">
          <VideoOff className="h-10 w-10" />
          <p className="text-sm">No camera signal</p>
          <p className="max-w-xs text-center text-xs">
            Connect the robot camera or start the perception node to begin the
            live feed.
          </p>
        </div>
      )}

      <div className="absolute bottom-3 left-3 z-10 text-[11px] text-white/70">
        <span className="rounded bg-black/60 px-2 py-0.5 backdrop-blur">
          {hasSignal && instanceCount > 0
            ? `${instanceCount} cucumber${instanceCount > 1 ? 's' : ''} in frame`
            : 'scanning…'}
        </span>
      </div>
    </div>
  )
}

import { useEffect } from 'react'
import { CameraFeed } from '../components/CameraFeed'
import { LiveAnalytics } from '../components/LiveAnalytics'
import { useLiveStore } from '../store/live'

export function LiveTab() {
  const start = useLiveStore((s) => s.start)
  const stop = useLiveStore((s) => s.stop)

  useEffect(() => {
    start()
    return () => stop()
  }, [start, stop])

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <CameraFeed />
      </div>
      <div className="lg:col-span-1">
        <LiveAnalytics />
      </div>
    </div>
  )
}

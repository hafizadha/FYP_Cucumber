import { useState } from 'react'
import { BarChart3, Cpu, Database, Radio, Settings2 } from 'lucide-react'
import { AnalyticsTab } from './tabs/AnalyticsTab'
import { LiveTab } from './tabs/LiveTab'
import { RecordsTab } from './tabs/RecordsTab'
import { SettingsTab } from './tabs/SettingsTab'
import { useLiveStore } from './store/live'

type Tab = 'live' | 'records' | 'analytics' | 'settings'

const TABS: { id: Tab; label: string; icon: typeof Radio }[] = [
  { id: 'live', label: 'Live', icon: Radio },
  { id: 'records', label: 'Records', icon: Database },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'settings', label: 'Settings', icon: Settings2 },
]

export default function App() {
  const [tab, setTab] = useState<Tab>('live')
  const connected = useLiveStore((s) => s.connected)
  const armStatus = useLiveStore((s) => s.armStatus)

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b border-line bg-surface px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent/15 text-accent">
            <Cpu className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-sm font-bold leading-tight text-fg">
              AgroBot · Cucumber Grading
            </h1>
            <p className="text-[11px] text-muted">Multi-criteria grading & sorting system</p>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <div className="hidden items-center gap-2 sm:flex">
            <span
              className={`h-2 w-2 rounded-full ${
                connected ? 'animate-pulse bg-grade-a' : 'bg-faint'
              }`}
            />
            <span className="text-xs text-muted">
              {connected ? `Connected · ${armStatus.toLowerCase()}` : 'Disconnected'}
            </span>
          </div>
          <nav className="flex items-center gap-1 rounded-lg border border-line bg-surface-2 p-1">
            {TABS.map((t) => {
              const Icon = t.icon
              const active = tab === t.id
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTab(t.id)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
                    active
                      ? 'bg-accent text-bg'
                      : 'text-muted hover:bg-surface-3 hover:text-fg'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {t.label}
                </button>
              )
            })}
          </nav>
        </div>
      </header>

      <main className="flex-1 overflow-auto p-4">
        {tab === 'live' && <LiveTab />}
        {tab === 'records' && <RecordsTab />}
        {tab === 'analytics' && <AnalyticsTab />}
        {tab === 'settings' && <SettingsTab />}
      </main>
    </div>
  )
}

import type {
  Analytics,
  ArmStatus,
  ConnectionSettings,
  CucumberRecord,
  LiveFrame,
  ThresholdSettings,
} from '../types'
import { DEFAULT_CONNECTION } from '../lib/defaults'

export type LiveEvent =
  | { type: 'connect' }
  | { type: 'disconnect' }
  | { type: 'frame'; frame: LiveFrame }
  | { type: 'grade'; record: CucumberRecord }
  | { type: 'arm'; status: ArmStatus }

export interface CucumberApi {
  listRecords(): Promise<CucumberRecord[]>
  getAnalytics(days: number): Promise<Analytics>
  deleteRecord(id: string): Promise<void>
  inferImage(image: File): Promise<CucumberRecord[]>
  getThresholds(): Promise<ThresholdSettings>
  updateThresholds(settings: ThresholdSettings): Promise<void>
  subscribeLive(cb: (event: LiveEvent) => void): () => void
}

function httpBase(value: string): string {
  return value.trim().replace(/\/+$/, '')
}

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url)
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`)
  }
  return (await response.json()) as T
}

async function responseError(response: Response): Promise<Error> {
  let detail = ''
  try {
    const payload = (await response.json()) as { detail?: unknown }
    if (typeof payload.detail === 'string') detail = payload.detail
  } catch {
    detail = ''
  }
  return new Error(detail || `${response.status} ${response.statusText}`)
}

export function createHttpApi(connection: ConnectionSettings): CucumberApi {
  const base = httpBase(connection.apiBaseUrl)
  const interval = Math.max(100, connection.liveRefreshMs || 1000)

  return {
    listRecords: () => getJson<CucumberRecord[]>(`${base}/records`),
    getAnalytics: (days) =>
      getJson<Analytics>(`${base}/analytics?days=${encodeURIComponent(days)}`),
    async deleteRecord(id) {
      const response = await fetch(`${base}/records/${encodeURIComponent(id)}`, {
        method: 'DELETE',
      })
      if (!response.ok) {
        throw await responseError(response)
      }
    },
    async inferImage(image) {
      const body = new FormData()
      body.append('image', image, image.name)
      const response = await fetch(`${base}/infer`, {
        method: 'POST',
        body,
      })
      if (!response.ok) {
        throw await responseError(response)
      }
      return (await response.json()) as CucumberRecord[]
    },
    getThresholds: () => getJson<ThresholdSettings>(`${base}/settings/thresholds`),
    async updateThresholds(settings) {
      const response = await fetch(`${base}/settings/thresholds`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settings),
      })
      if (!response.ok) {
        throw new Error(`${response.status} ${response.statusText}`)
      }
    },
    subscribeLive(cb) {
      const controller = new AbortController()
      let timer: number | undefined
      let connected = false
      let lastGrade: string | null = null
      let arm: ArmStatus | undefined

      const poll = async () => {
        const request = new AbortController()
        const abort = () => request.abort()
        controller.signal.addEventListener('abort', abort)
        const timeout = window.setTimeout(abort, 10000)
        try {
          const options = { signal: request.signal, cache: 'no-store' } as const
          const response = await fetch(`${base}/health?include_records=false`, options)
          if (!response.ok) throw new Error('Health request failed')
          const state = await response.json() as {
            robotConnected?: boolean
            armStatus: ArmStatus
            frame: LiveFrame | null
            latestGradeId?: string | null
          }
          if (state.robotConnected === false) throw new Error('Robot offline')
          if (!connected) {
            cb({ type: 'connect' })
            connected = true
            arm = undefined
            if (state.armStatus === 'IDLE') lastGrade = state.latestGradeId ?? null
          }
          cb({ type: 'frame', frame: state.frame ?? { url: null, instanceIds: [] } })

          
          let graded = false
          if (!state.latestGradeId) lastGrade = null
          if (state.latestGradeId && state.latestGradeId !== lastGrade) {
            const record = await fetch(`${base}/records/${encodeURIComponent(state.latestGradeId)}`, options)
            if (record.ok) {
              cb({ type: 'grade', record: await record.json() as CucumberRecord })
              lastGrade = state.latestGradeId
              graded = true
            }
          }
          if (arm !== state.armStatus || graded) {
            arm = state.armStatus
            cb({ type: 'arm', status: arm })
          }
        } catch {
          if (connected && !controller.signal.aborted) cb({ type: 'disconnect' })
          connected = false
        } finally {
          window.clearTimeout(timeout)
          controller.signal.removeEventListener('abort', abort)
          if (!controller.signal.aborted) timer = window.setTimeout(poll, interval)
        }
      }
      void poll()
      return () => {
        controller.abort()
        window.clearTimeout(timer)
      }
    },
  }
}

let api = createHttpApi(DEFAULT_CONNECTION)

export function configureApi(connection: ConnectionSettings): void {
  api = createHttpApi(connection)
}

export function getApi(): CucumberApi {
  return api
}

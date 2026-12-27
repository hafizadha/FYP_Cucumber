import type {
  Analytics,
  ArmStatus,
  ConnectionSettings,
  CucumberRecord,
  LiveFrame,
  ThresholdSettings,
} from '../types'
import { buildAnalytics } from '../lib/analytics'
import { DEFAULT_CONNECTION, DEFAULT_THRESHOLDS } from '../lib/defaults'
import { MOCK_RECORDS } from './mockData'

export type LiveEvent =
  | { type: 'connect' }
  | { type: 'disconnect' }
  | { type: 'frame'; frame: LiveFrame }
  | { type: 'grade'; record: CucumberRecord }
  | { type: 'arm'; status: ArmStatus }

export interface CucumberApi {
  listRecords(): Promise<CucumberRecord[]>
  getAnalytics(days: number): Promise<Analytics>
  getRecord(id: string): Promise<CucumberRecord | null>
  deleteRecord(id: string): Promise<void>
  inferImage(image: File): Promise<CucumberRecord[]>
  getThresholds(): Promise<ThresholdSettings>
  updateThresholds(settings: ThresholdSettings): Promise<void>
  subscribeLive(cb: (event: LiveEvent) => void): () => void
}

const delay = (ms: number) => new Promise((r) => setTimeout(r, ms))

function readFileAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(reader.error ?? new Error('Could not read image'))
    reader.readAsDataURL(file)
  })
}

function hashString(value: string): number {
  let hash = 0
  for (let i = 0; i < value.length; i += 1) {
    hash = (hash * 31 + value.charCodeAt(i)) >>> 0
  }
  return hash
}

let uploadCounter = 0

async function inferLocally(image: File): Promise<CucumberRecord[]> {
  const dataUrl = await readFileAsDataUrl(image)
  await delay(1400)
  const base =
    MOCK_RECORDS[hashString(`${image.name}:${image.size}`) % MOCK_RECORDS.length]
  uploadCounter += 1
  return [
    {
      ...base,
      id: `cuke_up_${Date.now().toString(36)}_${uploadCounter.toString(36)}`,
      timestamp: new Date().toISOString(),
      pick: undefined,
      armStatus: undefined,
      images: { roi: dataUrl },
    },
  ]
}

export function createMockApi(): CucumberApi {
  let thresholds: ThresholdSettings = DEFAULT_THRESHOLDS
  const deleted = new Set<string>()

  return {
    async listRecords() {
      await delay(350)
      return MOCK_RECORDS.filter((r) => !deleted.has(r.id))
    },
    async getAnalytics(days) {
      await delay(250)
      return buildAnalytics(
        MOCK_RECORDS.filter((r) => !deleted.has(r.id)),
        days,
      )
    },
    async getRecord(id) {
      await delay(150)
      if (deleted.has(id)) return null
      return MOCK_RECORDS.find((r) => r.id === id) ?? null
    },
    async deleteRecord(id) {
      await delay(120)
      deleted.add(id)
    },
    inferImage: inferLocally,
    async getThresholds() {
      await delay(120)
      return { ...thresholds }
    },
    async updateThresholds(settings) {
      await delay(120)
      thresholds = { ...settings }
    },
    subscribeLive(cb) {
      cb({ type: 'connect' })
      cb({ type: 'arm', status: 'IDLE' })

      // Rotate through the mock records to simulate freshly-graded cucumbers.
      let i = 0
      const gradeTimer = window.setInterval(() => {
        const record = MOCK_RECORDS[i % MOCK_RECORDS.length]
        i += 1
        cb({
          type: 'grade',
          record: { ...record, timestamp: new Date().toISOString() },
        })
        cb({ type: 'arm', status: 'SORTING' })
      }, 4000)

      const armTimer = window.setInterval(() => {
        cb({ type: 'arm', status: 'GRADING' })
      }, 4000)

      return () => {
        window.clearInterval(gradeTimer)
        window.clearInterval(armTimer)
      }
    },
  }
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
    async     getRecord(id) {
      const response = await fetch(`${base}/records/${encodeURIComponent(id)}`)
      if (response.status === 404) return null
      if (!response.ok) {
        throw new Error(`${response.status} ${response.statusText}`)
      }
      return (await response.json()) as CucumberRecord
    },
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

let _config: ConnectionSettings = DEFAULT_CONNECTION
let _api: CucumberApi | null = null

export function configureApi(connection: ConnectionSettings): void {
  _config = { ...connection }
  _api =
    import.meta.env.VITE_USE_MOCK === 'true'
      ? createMockApi()
      : createHttpApi(_config)
}

export function getApi(): CucumberApi {
  if (!_api) {
    _api =
      import.meta.env.VITE_USE_MOCK === 'true'
        ? createMockApi()
        : createHttpApi(_config)
  }
  return _api
}

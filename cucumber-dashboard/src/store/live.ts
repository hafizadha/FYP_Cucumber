import { create } from 'zustand'
import type { ArmStatus, CucumberRecord, LiveFrame } from '../types'
import { getApi } from '../api/client'

interface LiveStore {
  connected: boolean
  armStatus: ArmStatus
  current: CucumberRecord | null
  frame: LiveFrame
  /** Rolling log of recent grade results (newest first). */
  history: CucumberRecord[]
  start: () => void
  stop: () => void
}

let unsubscribe: (() => void) | null = null

const HISTORY_MAX = 20

export const useLiveStore = create<LiveStore>((set, get) => ({
  connected: false,
  armStatus: 'IDLE',
  current: null,
  frame: { url: null, instanceIds: [] },
  history: [],

  start: () => {
    if (unsubscribe) return
    unsubscribe = getApi().subscribeLive((event) => {
      switch (event.type) {
        case 'connect':
          set({ connected: true, current: null, frame: { url: null, instanceIds: [] } })
          break
        case 'disconnect':
          set({ connected: false, current: null, frame: { url: null, instanceIds: [] } })
          break
        case 'frame':
          set({ frame: event.frame })
          break
        case 'arm': {
          // The arm reports IDLE when it returns to the scanning pose after a
          // sort. Clear the "Current Grade" card so the next cucumber starts
          // fresh; the result stays in the Recent Results history.
          set({
            armStatus: event.status,
            ...(event.status === 'IDLE' ? { current: null } : {}),
          })
          break
        }
        case 'grade': {
          const { history } = get()
          set({
            current: event.record,
            history: [event.record, ...history.filter((record) => record.id !== event.record.id)].slice(0, HISTORY_MAX),
          })
          break
        }
      }
    })
  },

  stop: () => {
    unsubscribe?.()
    unsubscribe = null
    set({ connected: false, current: null, frame: { url: null, instanceIds: [] } })
  },
}))

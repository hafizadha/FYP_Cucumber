import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { ConnectionSettings, ThresholdSettings } from '../types'
import { DEFAULT_CONNECTION, DEFAULT_THRESHOLDS } from '../lib/defaults'
import { configureApi, getApi } from '../api/client'

interface SettingsState {
  thresholds: ThresholdSettings
  connection: ConnectionSettings
  /** Publish thresholds to the backend and persist locally. */
  saveThresholds: (next: ThresholdSettings) => Promise<void>
  updateThresholds: (next: ThresholdSettings) => void
  updateConnection: (next: ConnectionSettings) => void
  resetThresholds: () => void
}

/**
 * Older builds talked to the robot bridge directly. The split laptop/robot
 * setup now runs the bridge on the laptop, so a persisted robot address makes
 * the UI look permanently offline. Reset only those legacy/quarantined hosts.
 */
const LEGACY_ROBOT_HOSTS = new Set(['192.168.50.10', '192.168.68.50'])

function isLegacyRobotConnection(connection: ConnectionSettings): boolean {
  try {
    return LEGACY_ROBOT_HOSTS.has(new URL(connection.apiBaseUrl).hostname)
  } catch {
    return false
  }
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      thresholds: DEFAULT_THRESHOLDS,
      connection: DEFAULT_CONNECTION,

      updateThresholds: (next) => set({ thresholds: next }),
      updateConnection: (next) => {
        configureApi(next)
        set({ connection: next })
      },
      resetThresholds: () => set({ thresholds: DEFAULT_THRESHOLDS }),

      saveThresholds: async (next) => {
        set({ thresholds: next })
        await getApi().updateThresholds(next)
      },
    }),
    {
      name: 'cucumber-dashboard-settings',
      version: 2,
      partialize: (s) => ({
        thresholds: s.thresholds,
        connection: s.connection,
      }),
      migrate: (persisted, version) => {
        const state = persisted as Partial<SettingsState>
        if (
          version < 1 &&
          state.connection &&
          isLegacyRobotConnection(state.connection)
        ) {
          state.connection = DEFAULT_CONNECTION
        }
        if (version < 2 && state.thresholds) {
          const previous = state.thresholds
          state.thresholds = {
            ...previous,
            colour: { ...previous.colour, gradeBYellowPct: DEFAULT_THRESHOLDS.colour.gradeBYellowPct },
            defects: {
              ...DEFAULT_THRESHOLDS.defects,
              imgsz: previous.defects.imgsz,
              conf: previous.defects.conf,
              iou: previous.defects.iou,
            },
          }
        }
        return state as SettingsState
      },
      onRehydrateStorage: () => (state) => {
        if (state) configureApi(state.connection)
      },
    },
  ),
)

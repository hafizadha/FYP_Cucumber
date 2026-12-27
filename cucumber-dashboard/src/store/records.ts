import { create } from 'zustand'
import type { CucumberRecord, Grade } from '../types'
import { getApi } from '../api/client'

export type GradeFilter = Grade | 'ALL'

interface RecordsState {
  records: CucumberRecord[]
  loading: boolean
  inferring: boolean
  selectedId: string | null
  filterGrade: GradeFilter
  search: string
  load: () => Promise<void>
  inferImage: (file: File) => Promise<CucumberRecord[]>
  deleteRecord: (id: string) => Promise<void>
  select: (id: string | null) => void
  setFilterGrade: (g: GradeFilter) => void
  setSearch: (s: string) => void
}

export const useRecordsStore = create<RecordsState>((set) => ({
  records: [],
  loading: false,
  inferring: false,
  selectedId: null,
  filterGrade: 'ALL',
  search: '',

  load: async () => {
    set({ loading: true })
    try {
      const records = await getApi().listRecords()
      set({ records, loading: false })
    } catch {
      set({ loading: false })
    }
  },
  inferImage: async (file) => {
    set({ inferring: true })
    try {
      const inferred = await getApi().inferImage(file)
      set((s) => ({
        records: [...inferred, ...s.records],
        selectedId: inferred[0]?.id ?? s.selectedId,
        filterGrade: 'ALL',
        search: '',
        inferring: false,
      }))
      return inferred
    } catch (error) {
      set({ inferring: false })
      throw error
    }
  },
  select: (id) => set({ selectedId: id }),
  deleteRecord: async (id) => {
    await getApi().deleteRecord(id)
    set((s) => ({
      records: s.records.filter((r) => r.id !== id),
      selectedId: s.selectedId === id ? null : s.selectedId,
    }))
  },
  setFilterGrade: (filterGrade) => set({ filterGrade }),
  setSearch: (search) => set({ search }),
}))

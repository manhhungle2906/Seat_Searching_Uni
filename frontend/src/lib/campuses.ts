import { useQuery } from '@tanstack/react-query'
import { api, type Campus } from './api'

/** Every campus comes from the backend - nothing is hard-coded in the UI. */
export function useCampuses() {
  return useQuery({
    queryKey: ['campuses'],
    staleTime: 5 * 60_000,
    queryFn: async () => (await api.get<Campus[]>('/campuses')).data,
  })
}

export function campusLabel(c: Campus) {
  return c.city
}

import axios from 'axios'

export const api = axios.create({ baseURL: '/api' })

export const TOKEN_KEY = 'campusreserve.token'

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (r) => r,
  (error) => {
    if (error.response?.status === 401 && !error.config?.url?.includes('/auth/')) {
      localStorage.removeItem(TOKEN_KEY)
      window.location.href = '/login'
    }
    return Promise.reject(error)
  },
)

export function apiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) return detail.map((d) => d.msg).join('; ')
    return error.message
  }
  return String(error)
}

export type Campus = {
  campus_id: number
  key: string
  campus_name: string
  city: string
  university_name: string
  replicated: boolean
}

export type User = {
  user_id: number
  full_name: string
  university_email: string
  role: 'student' | 'lecturer' | 'scheduler' | 'admin'
  home_campus_id: number
  is_active: boolean
}

export type Resource = {
  resource_id: number
  campus_id: number
  resource_type_id: number
  resource_name: string
  description: string
  capacity: number
  location: string
  status: string
  campus_key: string
  campus_name: string
}

export type ResourceSearch = {
  results: Resource[]
  searched_campuses: number
  failed_campuses: string[]
  partial_failure: boolean
}

/** Envelope returned by the multi-campus list endpoints. */
export type CampusList<T> = {
  results: T[]
  searched_campuses: number
  failed_campuses: string[]
  partial_failure: boolean
}

export type Reservation = {
  reservation_id: number
  user_id: number
  resource_id: number
  campus_id: number
  reservation_date: string
  start_time: string
  end_time: string
  status: string
  purpose: string
  campus_key: string
}

export type BookingRequest = {
  request_id: number
  user_id: number
  resource_id: number
  campus_id: number
  requested_date: string
  start_time: string
  end_time: string
  purpose: string
  status: string
  expected_attendees: number
  reviewed_by: number | null
  campus_key: string
}

export type ResourceType = { resource_type_id: number; name: string; category: string }

export type DbCampus = {
  campus_id: number
  key: string
  campus: string
  city: string
  university: string
  database: string
  replicated: boolean
  primary: { status: string; in_recovery: boolean; error?: string }
  replica: { status: string; in_recovery: boolean; error?: string } | null
}

export type ReplicationEntry = {
  campus: string
  key: string
  replicated: boolean
  primary: string
  replica: string
  state: string | null
  sync_state: string | null
  replay_lag_seconds: number | null
  error?: string
}

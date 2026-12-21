import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function fmtTime(t: string) {
  return t.slice(0, 5)
}

export function fmtDate(d: string) {
  return new Date(d + 'T00:00:00').toLocaleDateString('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

export function titleCase(s: string) {
  return s.replace(/(^|[\s_-])\w/g, (m) => m.toUpperCase()).replace(/[_-]/g, ' ')
}

export const campusClass = (key: string) => `campus-${key}`

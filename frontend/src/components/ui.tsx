import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from 'react'
import { cn } from '../lib/utils'

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
  size?: 'sm' | 'md'
}

export function Button({ variant = 'primary', size = 'md', className, ...props }: ButtonProps) {
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50',
        size === 'sm' ? 'h-8 px-3 text-sm' : 'h-10 px-4 text-sm',
        variant === 'primary' && 'bg-fjord text-white hover:bg-fjord-soft',
        variant === 'secondary' && 'border border-line bg-white text-ink hover:bg-ice',
        variant === 'ghost' && 'text-fjord hover:bg-ice',
        variant === 'danger' && 'bg-clay text-white hover:brightness-110',
        className,
      )}
      {...props}
    />
  )
}

export function Card({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cn('rounded-lg border border-line bg-white', className)}>{children}</div>
}

export function Field({
  label,
  hint,
  error,
  children,
}: {
  label: string
  hint?: string
  error?: string
  children: ReactNode
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium text-ink">{label}</span>
      {children}
      {hint && !error && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
      {error && (
        <span role="alert" className="mt-1 block text-xs text-clay">
          {error}
        </span>
      )}
    </label>
  )
}

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        'h-10 w-full rounded-md border border-line bg-white px-3 text-sm text-ink placeholder:text-slate-400',
        'focus:border-fjord focus:outline-none focus-visible:ring-2 focus-visible:ring-fjord/30',
        className,
      )}
      {...props}
    />
  )
}

export function Select({ className, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        'h-10 w-full rounded-md border border-line bg-white px-3 text-sm text-ink',
        'focus:border-fjord focus:outline-none focus-visible:ring-2 focus-visible:ring-fjord/30',
        className,
      )}
      {...props}
    />
  )
}

export function CampusChip({ campusKey, label }: { campusKey: string; label: string }) {
  return (
    <span className={cn('campus-chip inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium', `campus-${campusKey}`)}>
      <span className="size-1.5 rounded-full bg-current" aria-hidden="true" />
      {label}
    </span>
  )
}

export function StatusPill({ status }: { status: string }) {
  const tone =
    status === 'confirmed' || status === 'approved' || status === 'available' || status === 'up'
      ? 'bg-moss/10 text-moss border-moss/20'
      : status === 'pending' || status === 'scheduled' || status === 'in_progress'
        ? 'bg-birch/15 text-[#8a6410] border-birch/30'
        : status === 'cancelled' || status === 'rejected' || status === 'down' || status === 'inactive'
          ? 'bg-clay/10 text-clay border-clay/20'
          : 'bg-ice text-fjord border-line'
  return (
    <span className={cn('inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize', tone)}>
      {status.replace('_', ' ')}
    </span>
  )
}

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-line bg-white/60 px-6 py-14 text-center">
      <p className="font-display text-lg text-ink">{title}</p>
      <p className="max-w-sm text-sm text-slate-500">{body}</p>
      {action}
    </div>
  )
}

export function PartialWarning({ failed, noun = 'campuses' }: { failed: string[]; noun?: string }) {
  if (failed.length === 0) return null
  return (
    <p role="status" className="rounded-md border border-birch/50 bg-birch/10 p-3 text-sm text-ink">
      Partial result: {failed.length} {noun} could not be reached ({failed.join(', ')}).
      What you see below is complete for the other databases, but not for those.
    </p>
  )
}

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 py-8 text-sm text-slate-500" aria-live="polite">
      <span className="size-4 animate-spin rounded-full border-2 border-line border-t-fjord" aria-hidden="true" />
      {label}
    </div>
  )
}

export function SectionTitle({ children, kicker }: { children: ReactNode; kicker?: string }) {
  return (
    <div className="mb-3">
      {kicker && <p className="text-xs font-medium tracking-wide text-slate-500">{kicker}</p>}
      <h2 className="text-xl text-ink">{children}</h2>
    </div>
  )
}

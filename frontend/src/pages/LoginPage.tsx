import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Building2, Eye, EyeOff } from 'lucide-react'
import { api, apiError, type User } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Button, Field, Input } from '../components/ui'

const CAMPUS_CARDS = [
  { name: 'Helsinki', detail: 'primary + replica' },
  { name: 'Tampere', detail: 'primary + replica' },
  { name: 'Turku', detail: 'primary + replica' },
  { name: 'Espoo', detail: 'Aalto · primary' },
  { name: 'Jyväskylä', detail: 'primary' },
  { name: 'Oulu', detail: 'primary' },
  { name: 'Lappeenranta', detail: 'LUT · primary' },
  { name: 'Vaasa', detail: 'primary' },
  { name: 'Joensuu', detail: 'UEF · primary' },
  { name: 'Rovaniemi', detail: 'Lapland UAS · primary' },
]

const DEMO_PASSWORD = 'demo1234'

const DEMO_ACCOUNTS = [
  { role: 'Student', email: 'student@campus.ac.fi', can: 'Search all campuses, book rooms, cancel own reservations' },
  { role: 'Lecturer', email: 'lecturer@campus.ac.fi', can: 'Everything a student can do, plus request lecture rooms' },
  { role: 'Scheduling', email: 'scheduler@campus.ac.fi', can: 'Approve or reject lecture-room requests across campuses' },
  { role: 'Admin', email: 'admin@campus.ac.fi', can: 'Manage resources and maintenance on the home campus' },
]

const schema = z.object({
  email: z.string().email('Enter a valid university email'),
  password: z.string().min(1, 'Password is required'),
})
type FormValues = z.infer<typeof schema>

export function LoginPage() {
  const [showPassword, setShowPassword] = useState(false)
  const [serverError, setServerError] = useState<string | null>(null)
  const { login } = useAuth()
  const navigate = useNavigate()
  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: { email: '', password: '' } })

  function useDemo(email: string) {
    setValue('email', email, { shouldValidate: true })
    setValue('password', DEMO_PASSWORD, { shouldValidate: true })
    setServerError(null)
  }

  async function onSubmit(values: FormValues) {
    setServerError(null)
    try {
      const { data } = await api.post<{ access_token: string; user: User }>('/auth/login', values)
      login(data.access_token, data.user)
      navigate('/')
    } catch (e) {
      setServerError(apiError(e))
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <section className="relative hidden overflow-hidden bg-fjord p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="flex items-center gap-2.5">
          <span className="grid size-8 place-items-center rounded-md bg-white/15">
            <Building2 className="size-4" aria-hidden="true" />
          </span>
          <span className="font-display text-lg">CampusReserve</span>
        </div>
        <div className="max-w-md">
          <h1 className="font-display text-4xl leading-tight text-white">
            Every room, every campus, one booking.
          </h1>
          <p className="mt-4 text-white/70">
            Ten Finnish universities and universities of applied sciences, each owning its own
            database. Your reservation is always stored on the campus that owns the room.
          </p>
        </div>
        <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3 lg:grid-cols-5">
          {CAMPUS_CARDS.map((c) => (
            <div key={c.name} className="rounded-md border border-white/15 p-2.5">
              <p className="font-medium leading-tight">{c.name}</p>
              <p className="text-[11px] text-white/50">{c.detail}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden">
            <span className="grid size-8 place-items-center rounded-md bg-fjord text-white">
              <Building2 className="size-4" aria-hidden="true" />
            </span>
            <span className="font-display text-lg">CampusReserve</span>
          </div>
          <h2 className="text-3xl text-ink">Sign in</h2>
          <p className="mt-1 mb-6 text-sm text-slate-500">Use your university account to continue.</p>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <Field label="University email" error={errors.email?.message}>
              <Input
                type="email"
                autoComplete="email"
                placeholder="name@campus.ac.fi"
                spellCheck={false}
                {...register('email')}
              />
            </Field>
            <Field label="Password" error={errors.password?.message}>
              <div className="relative">
                <Input
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  className="pr-10"
                  {...register('password')}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  className="absolute inset-y-0 right-0 grid w-10 place-items-center text-slate-500 hover:text-ink"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="size-4" aria-hidden="true" /> : <Eye className="size-4" aria-hidden="true" />}
                </button>
              </div>
            </Field>
            {serverError && (
              <p role="alert" className="rounded-md border border-clay/20 bg-clay/5 p-3 text-sm text-clay">
                {serverError}
              </p>
            )}
            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? 'Signing in…' : 'Sign in'}
            </Button>
          </form>
          <div className="mt-6 rounded-lg border border-line bg-white p-4">
            <div className="mb-3 flex items-baseline justify-between gap-2">
              <p className="text-sm font-medium text-ink">Demo accounts</p>
              <p className="text-xs text-slate-500">
                password <code className="rounded bg-ice px-1.5 py-0.5 font-mono text-ink">{DEMO_PASSWORD}</code>
              </p>
            </div>
            <ul className="space-y-1.5">
              {DEMO_ACCOUNTS.map((a) => (
                <li key={a.email}>
                  <button
                    type="button"
                    onClick={() => useDemo(a.email)}
                    className="group w-full rounded-md border border-transparent px-2 py-1.5 text-left transition-colors hover:border-line hover:bg-ice focus-visible:border-fjord focus-visible:outline-none"
                  >
                    <span className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold uppercase tracking-wide text-fjord">{a.role}</span>
                      <span className="font-mono text-[11px] text-slate-500 group-hover:text-ink">{a.email}</span>
                    </span>
                    <span className="mt-0.5 block text-[11px] leading-snug text-slate-500">{a.can}</span>
                  </button>
                </li>
              ))}
            </ul>
            <p className="mt-2 text-[11px] text-slate-400">Click an account to fill the form.</p>
          </div>
        </div>
      </section>
    </div>
  )
}

import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarPlus, Filter, Users } from 'lucide-react'
import { api, apiError, type Resource, type ResourceSearch, type ResourceType } from '../lib/api'
import { Button, CampusChip, Card, EmptyState, Field, Input, PartialWarning, Select, Spinner } from '../components/ui'
import { cn, fmtTime } from '../lib/utils'
import { useCampuses } from '../lib/campuses'

const SLOTS = ['08:00', '09:00', '10:00', '11:00', '12:00', '13:00', '14:00', '15:00', '16:00', '17:00']

export function SearchPage() {
  const [campus, setCampus] = useState('all')
  const [typeId, setTypeId] = useState('')
  const [minCapacity, setMinCapacity] = useState('')
  const [selected, setSelected] = useState<Resource | null>(null)
  const [date, setDate] = useState(new Date(Date.now() + 86400000).toISOString().slice(0, 10))
  const [start, setStart] = useState('10:00')
  const [end, setEnd] = useState('11:00')
  const [purpose, setPurpose] = useState('')
  const [attendees, setAttendees] = useState('4')
  const [feedback, setFeedback] = useState<{ kind: 'ok' | 'err'; msg: string } | null>(null)
  const qc = useQueryClient()
  const campuses = useCampuses()

  const types = useQuery({
    queryKey: ['resource-types', campus === 'all' ? 'helsinki' : campus],
    queryFn: async () =>
      (await api.get<ResourceType[]>(`/resource-types?campus=${campus === 'all' ? 'helsinki' : campus}`)).data,
  })

  const params = new URLSearchParams({ campus })
  if (typeId) params.set('resource_type_id', typeId)
  if (minCapacity) params.set('min_capacity', minCapacity)

  const resources = useQuery({
    queryKey: ['resources', params.toString()],
    queryFn: async () => (await api.get<ResourceSearch>(`/resources/search?${params.toString()}`)).data,
  })

  const book = useMutation({
    mutationFn: async () => {
      if (!selected) throw new Error('Select a resource')
      return api.post('/reservations', {
        resource_ref: `${selected.campus_key}:${selected.resource_id}`,
        reservation_date: date,
        start_time: `${start}:00`,
        end_time: `${end}:00`,
        purpose,
        expected_attendees: Number(attendees) || 0,
      })
    },
    onSuccess: () => {
      setFeedback({ kind: 'ok', msg: `Reservation confirmed on ${selected?.campus_name} primary database.` })
      qc.invalidateQueries({ queryKey: ['reservations'] })
    },
    onError: (e) => setFeedback({ kind: 'err', msg: apiError(e) }),
  })

  const grouped = useMemo(() => {
    const g: Record<string, Resource[]> = {}
    for (const r of resources.data?.results ?? []) (g[r.campus_key] ??= []).push(r)
    return g
  }, [resources.data])

  const endOptions = SLOTS.filter((s) => s > start)

  const availability = useQuery({
    queryKey: ['availability', selected?.campus_key, selected?.resource_id, date, start, end],
    enabled: !!selected && end > start,
    queryFn: async () =>
      (
        await api.get<{ available: boolean; reason: string | null; checked_on: string }>(
          `/resources/${selected!.campus_key}/${selected!.resource_id}/availability`,
          { params: { reservation_date: date, start_time: `${start}:00`, end_time: `${end}:00` } },
        )
      ).data,
  })

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl text-ink">Find a space</h1>
        <p className="text-sm text-slate-500">Search every campus database, or narrow to one campus.</p>
      </header>

      <Card className="flex flex-wrap items-end gap-3 p-4">
        <div className="flex items-center gap-1.5 text-sm font-medium text-slate-600"><Filter className="size-4" aria-hidden="true" /> Filters</div>
        <div className="w-40">
          <Field label="Campus">
            <Select value={campus} onChange={(e) => setCampus(e.target.value)}>
              <option value="all">All campuses</option>
              {(campuses.data ?? []).map((c) => (
                <option key={c.key} value={c.key}>{c.city}</option>
              ))}
            </Select>
          </Field>
        </div>
        <div className="w-44">
          <Field label="Resource type">
            <Select value={typeId} onChange={(e) => setTypeId(e.target.value)}>
              <option value="">Any type</option>
              {(types.data ?? []).map((t) => (
                <option key={t.resource_type_id} value={t.resource_type_id}>{t.name}</option>
              ))}
            </Select>
          </Field>
        </div>
        <div className="w-36">
          <Field label="Min capacity">
            <Input type="number" min={0} value={minCapacity} onChange={(e) => setMinCapacity(e.target.value)} placeholder="Any" />
          </Field>
        </div>
      </Card>

      <div className="grid gap-5 lg:grid-cols-[1.5fr_1fr]">
        <div className="space-y-4">
          {resources.data?.partial_failure && <PartialWarning failed={resources.data.failed_campuses} />}
          {resources.isLoading ? (
            <Spinner label="Querying campus databases…" />
          ) : (resources.data?.results ?? []).length === 0 ? (
            <EmptyState title="No spaces match those filters" body="Try a different campus, type or capacity." />
          ) : (
            Object.entries(grouped).map(([key, list]) => (
              <section key={key}>
                <div className="mb-2 flex items-center gap-2">
                  <CampusChip campusKey={key} label={key} />
                  <span className="num text-xs text-slate-500">{list.length} resources from this database</span>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {list.map((r) => (
                    <button
                      key={r.resource_id}
                      onClick={() => { setSelected(r); setFeedback(null) }}
                      className={cn(
                        'rounded-lg border bg-white p-3.5 text-left transition-colors hover:border-fjord/40',
                        selected?.resource_id === r.resource_id && selected.campus_key === r.campus_key
                          ? 'border-fjord ring-1 ring-fjord/20'
                          : 'border-line',
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-sm font-medium">{r.resource_name}</p>
                        <span className={cn('rounded-full px-2 py-0.5 text-[11px] capitalize', r.status === 'available' ? 'bg-moss/10 text-moss' : 'bg-clay/10 text-clay')}>{r.status}</span>
                      </div>
                      <p className="mt-1 flex items-center gap-2 text-xs text-slate-500">
                        <Users className="size-3" aria-hidden="true" /> {r.capacity} seats · {r.location}
                      </p>
                    </button>
                  ))}
                </div>
              </section>
            ))
          )}
        </div>

        <Card className="h-fit p-5 lg:sticky lg:top-4">
          <h2 className="mb-4 flex items-center gap-1.5 text-xl"><CalendarPlus className="size-4 text-fjord" aria-hidden="true" /> Book</h2>
          {!selected ? (
            <p className="text-sm text-slate-500">Pick a space on the left to start a reservation.</p>
          ) : (
            <form
              className="space-y-3"
              onSubmit={(e) => { e.preventDefault(); book.mutate() }}
            >
              <div className="rounded-md bg-ice p-3">
                <p className="text-sm font-medium">{selected.resource_name}</p>
                <p className="num text-xs text-slate-500">{selected.campus_name} · Resource #{selected.resource_id}</p>
              </div>
              <Field label="Date">
                <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Start">
                  <Select value={start} onChange={(e) => { setStart(e.target.value); if (end <= e.target.value) setEnd(SLOTS[SLOTS.indexOf(e.target.value) + 1] ?? '17:00') }}>
                    {SLOTS.slice(0, -1).map((s) => <option key={s}>{s}</option>)}
                  </Select>
                </Field>
                <Field label="End">
                  <Select value={end} onChange={(e) => setEnd(e.target.value)}>
                    {endOptions.map((s) => <option key={s}>{s}</option>)}
                  </Select>
                </Field>
              </div>
              <Field label="Purpose" hint="Optional, shown in your booking history.">
                <Input value={purpose} onChange={(e) => setPurpose(e.target.value)} placeholder="Study group…" />
              </Field>
              <Field label="Attendees" hint={selected ? `This room seats ${selected.capacity}.` : 'How many people will attend.'}>
                <Input type="number" min={0} value={attendees} onChange={(e) => setAttendees(e.target.value)} />
              </Field>
              {availability.data && (
                <p
                  role="status"
                  className={cn(
                    'rounded-md border p-2.5 text-sm',
                    availability.data.available
                      ? 'border-moss/20 bg-moss/5 text-moss'
                      : 'border-birch/40 bg-birch/10 text-[#8a6410]',
                  )}
                >
                  {availability.data.available
                    ? 'Available for this slot (checked on the campus primary).'
                    : availability.data.reason === 'maintenance'
                      ? 'Under maintenance on this date.'
                      : 'Already booked for this time slot.'}
                </p>
              )}
              {feedback && (
                <p role="status" className={cn('rounded-md border p-2.5 text-sm', feedback.kind === 'ok' ? 'border-moss/20 bg-moss/5 text-moss' : 'border-clay/20 bg-clay/5 text-clay')}>
                  {feedback.msg}
                </p>
              )}
              <Button type="submit" className="w-full" disabled={book.isPending}>
                {book.isPending ? 'Checking availability…' : `Book ${fmtTime(start + ':00')}–${fmtTime(end + ':00')}`}
              </Button>
              <p className="text-center text-[11px] text-slate-400">Availability is re-checked on the campus primary.</p>
            </form>
          )}
        </Card>
      </div>
    </div>
  )
}

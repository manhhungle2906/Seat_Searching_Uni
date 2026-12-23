import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Wrench } from 'lucide-react'
import { api, apiError, type Resource, type ResourceSearch, type ResourceType } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useCampuses } from '../lib/campuses'
import { Button, CampusChip, Card, Field, Input, Select, Spinner, StatusPill } from '../components/ui'

export function AdminPage() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const homeCampus = useCampuses().data?.find((c) => c.campus_id === user?.home_campus_id)?.key ?? 'helsinki'
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Resource | null>(null)
  const [maintFor, setMaintFor] = useState<Resource | null>(null)
  const [form, setForm] = useState({ resource_name: '', resource_type_id: '', capacity: '10', location: '' })
  const [maintForm, setMaintForm] = useState({ start_date: new Date().toISOString().slice(0, 10), end_date: new Date().toISOString().slice(0, 10), description: '' })
  const [feedback, setFeedback] = useState<{ kind: 'ok' | 'err'; msg: string } | null>(null)

  const types = useQuery({
    queryKey: ['resource-types', homeCampus],
    queryFn: async () => (await api.get<ResourceType[]>(`/resource-types?campus=${homeCampus}`)).data,
  })
  const resources = useQuery({
    queryKey: ['resources', homeCampus],
    queryFn: async () => (await api.get<ResourceSearch>(`/resources/search?campus=${homeCampus}`)).data.results,
  })

  const create = useMutation({
    mutationFn: async () =>
      api.post(`/admin/resources?campus_key=${homeCampus}`, {
        resource_type_id: Number(form.resource_type_id),
        resource_name: form.resource_name,
        capacity: Number(form.capacity),
        location: form.location,
      }),
    onSuccess: () => {
      setFeedback({ kind: 'ok', msg: 'Resource created on the campus primary.' })
      setShowForm(false)
      setForm({ resource_name: '', resource_type_id: '', capacity: '10', location: '' })
      qc.invalidateQueries({ queryKey: ['resources', homeCampus] })
    },
    onError: (e) => setFeedback({ kind: 'err', msg: apiError(e) }),
  })

  const deactivate = useMutation({
    mutationFn: async (id: number) => api.delete(`/admin/resources/${homeCampus}/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['resources', homeCampus] }),
  })

  const update = useMutation({
    mutationFn: async () =>
      api.patch(`/admin/resources/${homeCampus}/${editing?.resource_id}`, {
        resource_name: form.resource_name,
        capacity: Number(form.capacity),
        location: form.location,
      }),
    onSuccess: () => {
      setFeedback({ kind: 'ok', msg: 'Resource updated on the campus primary.' })
      setEditing(null)
      qc.invalidateQueries({ queryKey: ['resources', homeCampus] })
    },
    onError: (e) => setFeedback({ kind: 'err', msg: apiError(e) }),
  })

  const scheduleMaintenance = useMutation({
    mutationFn: async () =>
      api.post('/maintenance', {
        resource_ref: `${homeCampus}:${maintFor?.resource_id}`,
        start_date: maintForm.start_date,
        end_date: maintForm.end_date,
        description: maintForm.description,
      }),
    onSuccess: () => {
      setFeedback({ kind: 'ok', msg: 'Maintenance scheduled - bookings are blocked for that period.' })
      setMaintFor(null)
    },
    onError: (e) => setFeedback({ kind: 'err', msg: apiError(e) }),
  })

  const counts = {
    total: resources.data?.length ?? 0,
    available: resources.data?.filter((r) => r.status === 'available').length ?? 0,
    inactive: resources.data?.filter((r) => r.status !== 'available').length ?? 0,
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl text-ink">Resources</h1>
          <p className="flex items-center gap-2 text-sm text-slate-500">Managing <CampusChip campusKey={homeCampus} label={`${homeCampus} campus`} /> only.</p>
        </div>
        <Button onClick={() => setShowForm((s) => !s)}><Plus className="size-4" aria-hidden="true" /> Add resource</Button>
      </header>

      <div className="grid gap-3 sm:grid-cols-3">
        {[['Total', counts.total], ['Available', counts.available], ['Not available', counts.inactive]].map(([label, n]) => (
          <Card key={label as string} className="p-4">
            <p className="text-xs text-slate-500">{label}</p>
            <p className="num font-display text-3xl text-ink">{n as number}</p>
          </Card>
        ))}
      </div>

      {feedback && (
        <p role="status" className={feedback.kind === 'ok' ? 'rounded-md border border-moss/20 bg-moss/5 p-3 text-sm text-moss' : 'rounded-md border border-clay/20 bg-clay/5 p-3 text-sm text-clay'}>
          {feedback.msg}
        </p>
      )}

      {showForm && (
        <Card className="p-4">
          <form
            className="grid gap-3 sm:grid-cols-4"
            onSubmit={(e) => { e.preventDefault(); create.mutate() }}
          >
            <Field label="Name"><Input required value={form.resource_name} onChange={(e) => setForm({ ...form, resource_name: e.target.value })} /></Field>
            <Field label="Type">
              <Select required value={form.resource_type_id} onChange={(e) => setForm({ ...form, resource_type_id: e.target.value })}>
                <option value="">Select…</option>
                {(types.data ?? []).map((t) => <option key={t.resource_type_id} value={t.resource_type_id}>{t.name}</option>)}
              </Select>
            </Field>
            <Field label="Capacity"><Input type="number" min={0} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} /></Field>
            <Field label="Location"><Input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} /></Field>
            <div className="sm:col-span-4">
              <Button type="submit" disabled={create.isPending}>{create.isPending ? 'Saving…' : 'Save resource'}</Button>
            </div>
          </form>
        </Card>
      )}

      {editing && (
        <Card className="p-4">
          <form className="grid gap-3 sm:grid-cols-4" onSubmit={(e) => { e.preventDefault(); update.mutate() }}>
            <Field label="Name"><Input required value={form.resource_name} onChange={(e) => setForm({ ...form, resource_name: e.target.value })} /></Field>
            <Field label="Capacity"><Input type="number" min={0} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} /></Field>
            <Field label="Location"><Input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} /></Field>
            <div className="flex items-end gap-2">
              <Button type="submit" disabled={update.isPending}>Save changes</Button>
              <Button type="button" variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
            </div>
          </form>
        </Card>
      )}

      {maintFor && (
        <Card className="p-4">
          <p className="mb-3 text-sm font-medium">Schedule maintenance for {maintFor.resource_name}</p>
          <form className="grid gap-3 sm:grid-cols-4" onSubmit={(e) => { e.preventDefault(); scheduleMaintenance.mutate() }}>
            <Field label="Start"><Input type="date" value={maintForm.start_date} onChange={(e) => setMaintForm({ ...maintForm, start_date: e.target.value })} required /></Field>
            <Field label="End"><Input type="date" value={maintForm.end_date} onChange={(e) => setMaintForm({ ...maintForm, end_date: e.target.value })} required /></Field>
            <Field label="Description"><Input value={maintForm.description} onChange={(e) => setMaintForm({ ...maintForm, description: e.target.value })} /></Field>
            <div className="flex items-end gap-2">
              <Button type="submit" disabled={scheduleMaintenance.isPending}>Schedule</Button>
              <Button type="button" variant="secondary" onClick={() => setMaintFor(null)}>Cancel</Button>
            </div>
          </form>
        </Card>
      )}

      {resources.isLoading ? (
        <Spinner />
      ) : (
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line bg-ice/60 text-left text-xs font-medium text-slate-500">
                <th className="px-4 py-2.5">Name</th>
                <th className="px-4 py-2.5">Capacity</th>
                <th className="px-4 py-2.5">Location</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {(resources.data ?? []).map((r) => (
                <tr key={r.resource_id} className="hover:bg-ice/30">
                  <td className="px-4 py-3 font-medium">{r.resource_name}</td>
                  <td className="num px-4 py-3">{r.capacity}</td>
                  <td className="px-4 py-3 text-slate-600">{r.location || '—'}</td>
                  <td className="px-4 py-3"><StatusPill status={r.status} /></td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex justify-end gap-1">
                      <Button size="sm" variant="ghost" onClick={() => { setEditing(r); setForm({ resource_name: r.resource_name, resource_type_id: String(r.resource_type_id), capacity: String(r.capacity), location: r.location }) }}>
                        Edit
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => { setMaintFor(r); setFeedback(null) }}>
                        <Wrench className="size-3.5" aria-hidden="true" /> Maintenance
                      </Button>
                      {r.status === 'available' && (
                        <Button size="sm" variant="ghost" onClick={() => deactivate.mutate(r.resource_id)}>
                          Deactivate
                        </Button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}

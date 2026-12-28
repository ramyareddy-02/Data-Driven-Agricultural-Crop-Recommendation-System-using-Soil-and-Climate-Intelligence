import { type FormEvent, useRef, useState } from 'react'
import { ApiError, type Advisory, FEATURES, type Feature, type Inputs, type Metadata, percent, recommend, type Recommendation, type Regions, titleCase, useApi } from '../api'
import { Button, Card, control, linkButton, Loading, Notice, Page, Select, Sources } from '../ui'

type Form = Record<Feature | 'zone' | 'landscape' | 'district' | 'season' | 'irrigation', string>
const EMPTY: Form = { N: '', P: '', K: '', temperature: '', humidity: '', ph: '', rainfall: '', zone: '', landscape: '', district: '', season: '', irrigation: '' }

const demo = (label: string, v: number[], district: string, landscape: string, season: string, irrigation: string): [string, Form] => [label, {
  ...EMPTY, ...Object.fromEntries(FEATURES.map((f, i) => [f, String(v[i])])), district, landscape, season, irrigation,
}]
const DEMOS = [
  demo('Wet plains, Khammam', [90, 42, 43, 21, 82, 6.5, 203], 'Khammam', 'plains', 'kharif', 'assured'),
  demo('Dry plateau, Vikarabad', [20, 68, 20, 30, 65, 7.1, 65], 'Vikarabad', 'plateau', 'kharif', 'rainfed'),
  demo('High nitrogen, Karimnagar', [118, 45, 20, 25, 80, 7, 80], 'Karimnagar', 'plains', 'kharif', 'limited'),
  demo('No clear winner', [80, 45, 40, 28, 70, 6.5, 100], 'Siddipet', 'plateau', 'kharif', 'limited'),
  demo('Refused: annual rainfall', [90, 42, 43, 25, 80, 6.5, 900], 'Nalgonda', 'plains', 'kharif', 'assured'),
]

const toForm = (i: Inputs): Form => Object.fromEntries(Object.keys(EMPTY).map((k) => [k, String(i[k as keyof Inputs] ?? '')])) as Form
const toInputs = (f: Form) => Object.fromEntries(Object.entries(f).map(([k, v]) =>
  [k, v === '' ? null : (FEATURES as readonly string[]).includes(k) ? Number(v) : v])) as unknown as Inputs

export default function Recommend({ result, onResult }: { result: Recommendation | null; onResult: (r: Recommendation | null) => void }) {
  const meta = useApi<Metadata>('/metadata')
  const regions = useApi<Regions>('/regions')
  const [form, setForm] = useState<Form>(result ? toForm(result.inputs) : EMPTY)
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)
  const output = useRef<HTMLDivElement>(null)

  if (!meta.data || !regions.data) return <Loading error={meta.error ?? regions.error} />
  const zones = regions.data.zones
  const zoneOf = (district: string) => zones.find((z) => z.districts.includes(district))?.id ?? ''
  const zone = form.district ? zoneOf(form.district) : form.zone
  const problem = (name: string) => error?.problems.find((p) => p.field === name)?.message

  const set = (name: keyof Form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [name]: e.target.value }))

  async function run(values: Form) {
    setBusy(true)
    setError(null)
    try {
      onResult(await recommend(toInputs({ ...values, zone: values.district ? zoneOf(values.district) : values.zone })))
    } catch (e) {
      onResult(null) // never leave an old result beside inputs it does not belong to
      setError(e instanceof ApiError ? e : new ApiError('Something went wrong in the browser. Reload and try again.'))
    } finally {
      setBusy(false)
      requestAnimationFrame(() => output.current?.focus())
    }
  }
  function submit(e: FormEvent) {
    e.preventDefault()
    void run(form)
  }

  return (
    <Page title="Crop recommendation" intro="All seven measurements are required. Location details are optional and only affect the guidance, not the ranking.">
      <div className="grid items-start gap-6 lg:grid-cols-[22rem_minmax(0,1fr)]">
        <form onSubmit={submit} className="rounded-xl border border-line bg-white p-5">
          <fieldset>
            <legend className="text-sm font-medium">Try an illustrative example</legend>
            <div className="mt-2 flex flex-wrap gap-2">
              {DEMOS.map(([label, values]) => (
                <Button key={label} variant="quiet" className="!px-3 text-sm" disabled={busy} onClick={() => { setForm(values); void run(values) }}>{label}</Button>
              ))}
            </div>
          </fieldset>

          <fieldset className="mt-6">
            <legend className="font-semibold">Soil and climate</legend>
            <div className="mt-3 grid grid-cols-2 gap-4">
              {meta.data.features.map((f) => (
                <label key={f.name} className={`block text-sm font-medium ${f.name === 'rainfall' ? 'col-span-2' : ''}`}>
                  {f.label}{['temperature', 'humidity', 'rainfall'].includes(f.name) && ` (${f.unit.split(' ')[0]})`}
                  <input type="number" step="any" required inputMode="decimal" value={form[f.name]} onChange={set(f.name)}
                    aria-invalid={!!problem(f.name)} aria-describedby={`hint-${f.name}`} className={control} />
                  <span id={`hint-${f.name}`} className={`mt-1 block text-xs font-normal ${problem(f.name) ? 'text-clay' : 'text-muted'}`}>
                    {problem(f.name) ?? `Trained on ${f.train_min.toFixed(0)} to ${f.train_max.toFixed(0)}`}
                  </span>
                </label>
              ))}
            </div>
            <p className="mt-3 text-xs text-muted">N, P and K use the dataset's own scale, so do not enter Soil Health Card kg/ha. The dataset does not state its rainfall period; do not enter an annual total.</p>
          </fieldset>

          <fieldset className="mt-6 grid gap-4">
            <legend className="mb-3 font-semibold">Location and water</legend>
            <Select label="District" value={form.district} onChange={set('district')}
              options={[['', 'Not specified'], ...zones.flatMap((z) => z.districts).sort().map((d): [string, string] => [d, d])]} />
            <Select label="Agro-climatic zone" value={zone} onChange={set('zone')} disabled={!!form.district}
              options={[['', 'Not specified'], ...zones.map((z): [string, string] => [z.id, z.name])]} />
            <Select label="Landscape of your field" value={form.landscape} onChange={set('landscape')}
              options={[['', 'Not specified'], ['plains', 'Plains'], ['plateau', 'Plateau']]} />
            <div className="grid grid-cols-2 gap-4">
              <Select label="Season" value={form.season} onChange={set('season')}
                options={[['', 'Not specified'], ['kharif', 'Kharif'], ['rabi', 'Rabi'], ['summer', 'Summer']]} />
              <Select label="Irrigation" value={form.irrigation} onChange={set('irrigation')}
                options={[['', 'Not specified'], ['rainfed', 'Rainfed'], ['limited', 'Limited'], ['assured', 'Assured']]} />
            </div>
            <p className="text-xs text-muted">A district sets the zone. It does not set the landscape, so choose that yourself.</p>
          </fieldset>
          <Button type="submit" disabled={busy} className="mt-6 w-full">{busy ? 'Working…' : 'Recommend crops'}</Button>
        </form>

        <div ref={output} tabIndex={-1} aria-live="polite" className="min-w-0 space-y-6 outline-none">
          {error && (
            <Notice tone="warn" title={error.message}>
              <ul className="mt-1 list-disc pl-5">{error.problems.map((p) => <li key={p.field}>{p.message}</li>)}</ul>
            </Notice>
          )}
          {!error && !result && (
            <Card title="Your three crops will appear here">
              <p className="text-muted">Fill in the form, or pick an example to see a complete result.</p>
            </Card>
          )}
          {result && <Result result={result} />}
        </div>
      </div>
    </Page>
  )
}

function Result({ result }: { result: Recommendation }) {
  const largest = Math.max(...result.explanation.effects.map((e) => Math.abs(e.probability_change)), 0.01)
  const top = result.candidates[0]
  const field = result.advisories.filter((a) => a.scope === 'field')
  return (
    <>
      <Card title="Three highest-ranked crops" note="Percentages are the classifier's estimated class probabilities. They are not chances of a good harvest.">
        <ol className="space-y-4">
          {result.candidates.map((c) => (
            <li key={c.crop}>
              <div className="flex items-baseline justify-between gap-4">
                <span className={c.rank === 1 ? 'text-xl font-semibold' : 'font-medium'}>{c.rank}. {c.name}</span>
                <span className="font-semibold tabular-nums">{percent(c.probability)}</span>
              </div>
              <div className="mt-1.5 h-2.5 rounded-full bg-ground" aria-hidden="true">
                <div className="h-full rounded-full bg-leaf" style={{ width: percent(c.probability) }} />
              </div>
              {c.weak && <p className="mt-1 text-sm text-clay">Little model support. Shown to complete the list of three, not as a real alternative.</p>}
            </li>
          ))}
        </ol>
        <p className="mt-5 text-sm text-muted">
          {result.model.algorithm} model {result.model.model_version}. With small measurement errors added, {top.name} stayed first
          in {percent(result.sensitivity.same_first_crop, 0)} of 100 trials.
        </p>
      </Card>

      {result.warnings.length > 0 && (
        <Notice tone="warn" title="Treat this result with caution">
          <ul className="mt-1 list-disc space-y-1 pl-5">{result.warnings.map((w) => <li key={w.message}>{w.message}</li>)}</ul>
        </Notice>
      )}

      <Card title={`What moved the model towards ${top.name}`} note={`Change in its probability if one input is replaced by the training median. This describes the model, not cause and effect in a field.`}>
        <ul className="space-y-2">
          {result.explanation.effects.map((e) => (
            <li key={e.feature} className="grid grid-cols-[7rem_minmax(0,1fr)_5rem] items-center gap-3 text-sm">
              <span>{e.name} <span className="text-muted">{e.value}</span></span>
              <span className="relative h-3" aria-hidden="true">
                <span className="absolute inset-y-[-3px] left-1/2 w-px bg-[#8b988f]" />
                <span className="absolute inset-y-0 rounded-sm" style={{
                  background: e.probability_change >= 0 ? '#257de0' : '#ec4647',
                  width: `${(Math.abs(e.probability_change) / largest) * 50}%`,
                  [e.probability_change >= 0 ? 'left' : 'right']: '50%',
                }} />
              </span>
              <span className="text-right tabular-nums">{e.probability_change >= 0 ? '+' : '−'}{Math.abs(e.probability_change * 100).toFixed(1)} pts</span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-muted">Right of the line: your value supported {top.name}. Left: it counted against it.</p>
      </Card>

      <Card title="Guidance for your field" note={result.advisory_note}>
        {!result.inputs.landscape && <p className="mb-4 text-sm text-clay">Choose plains or plateau to get landscape guidance.</p>}
        <AdvisoryList items={field} />
      </Card>
      {result.candidates.map((c) => {
        const items = result.advisories.filter((a) => a.crop === c.crop)
        return items.length > 0 && (
          <Card key={c.crop} title={`Precautions for ${c.name}`}><AdvisoryList items={items} /></Card>
        )
      })}
      <div className="flex flex-wrap gap-3">
        <a href="#compare" className={linkButton}>Compare these crops</a>
        <a href="#report" className="inline-flex min-h-11 items-center rounded-lg border border-line bg-white px-4 font-medium hover:bg-tint">Open the report</a>
      </div>
    </>
  )
}

export function AdvisoryList({ items }: { items: Advisory[] }) {
  return (
    <ul className="divide-y divide-line">
      {items.map((a) => (
        <li key={a.rule_id + a.crop} className="py-4 first:pt-0 last:pb-0">
          <p className="text-xs font-medium text-leaf">{titleCase(a.category)}</p>
          <p className="font-semibold">{a.title}</p>
          <p className="mt-1 max-w-prose text-sm leading-relaxed">{a.guidance}</p>
          <p className="mt-2"><Sources items={a.sources} /></p>
          <p className="text-xs text-muted">
            Rule {a.rule_id} v{a.rule_version}. {Object.keys(a.triggered_by).length
              ? `Shown because: ${Object.entries(a.triggered_by).map(([k, v]) => `${k.replaceAll('_', ' ')} = ${v.replaceAll('_', ' ')}`).join(', ')}`
              : 'Always shown'}
          </p>
        </li>
      ))}
    </ul>
  )
}

import type { Limits, Recommendation } from '../api'
import { percent } from '../api'
import { Card, COLORS, NeedsResult, Page, Sources, Table } from '../ui'

const range = (l: Limits) => `${l.optimal[0]} to ${l.optimal[1]} (tolerates ${l.absolute[0]} to ${l.absolute[1]})`

export default function Compare({ result }: { result: Recommendation | null }) {
  if (!result) return <Page title="Crop comparison"><NeedsResult what="This page then compares its three crops." /></Page>
  const crops = result.candidates
  const constraints = result.advisories.filter((a) => a.scope === 'crop')
  return (
    <Page title="Crop comparison" intro={`${crops.map((c) => c.name).join(', ')}: how each compares with the values you entered.`}>
      <Card title="Your values against each crop's training data" note="Each bar spans the middle 90% of training rows for that crop. The dark line is your value; a line outside the bar means your field differs from that crop's examples.">
        <ul className="mb-5 flex flex-wrap gap-x-6 gap-y-2 text-sm">
          {crops.map((c, i) => (
            <li key={c.crop} className="flex items-center gap-2">
              <span className="size-3 rounded-sm" style={{ background: COLORS.series[i] }} />{c.name} ({percent(c.probability)})
            </li>
          ))}
          <li className="flex items-center gap-2"><span className="h-4 w-0.5 bg-ink" />Your value</li>
        </ul>
        <div className="grid gap-x-10 gap-y-6 md:grid-cols-2">
          {crops[0].feature_comparison.map((f, row) => {
            const all = crops.map((c) => c.feature_comparison[row])
            const low = Math.min(f.value, ...all.map((a) => a.p05))
            const high = Math.max(f.value, ...all.map((a) => a.p95))
            const at = (v: number) => (high === low ? 50 : ((v - low) / (high - low)) * 100)
            return (
              <div key={f.feature}>
                <p className="flex justify-between text-sm"><span className="font-medium">{f.name}</span><span>Yours: {f.value}</span></p>
                <div className="relative mt-2 space-y-1.5 py-1">
                  {all.map((a, i) => (
                    <div key={crops[i].crop} className="relative h-3 rounded-sm bg-ground" title={`${crops[i].name}: ${a.p05.toFixed(1)} to ${a.p95.toFixed(1)}, median ${a.median.toFixed(1)}`}>
                      <div className="absolute inset-y-0 rounded-sm" style={{ background: COLORS.series[i], left: `${at(a.p05)}%`, width: `max(4px, ${at(a.p95) - at(a.p05)}%)` }} />
                    </div>
                  ))}
                  <div className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-ink" style={{ left: `${at(f.value)}%` }} />
                </div>
                <p className="mt-1 flex justify-between text-xs text-muted"><span>{low.toFixed(1)}</span><span>{high.toFixed(1)}</span></p>
              </div>
            )
          })}
        </div>
        <details className="mt-5 text-sm">
          <summary className="cursor-pointer py-1 text-muted">Show values as a table</summary>
          <Table head={['Input', 'Yours', ...crops.map((c) => c.name)]} rows={crops[0].feature_comparison.map((f, row) => [
            f.name, f.value, ...crops.map((c) => {
              const a = c.feature_comparison[row]
              return `${a.p05.toFixed(1)} to ${a.p95.toFixed(1)}${a.position === 'within' ? '' : ` (yours is ${a.position})`}`
            }),
          ])} />
        </details>
      </Card>

      <Card title="Published crop requirements" note="From FAO, independent of the training data. Annual rainfall here is a yearly total, so it cannot be compared with the rainfall you entered.">
        <Table head={['Requirement', ...crops.map((c) => c.name)]} rows={[
          ['Temperature (°C)', ...crops.map((c) => range(c.profile.temperature_c))],
          ['Annual rainfall (mm)', ...crops.map((c) => range(c.profile.annual_rainfall_mm))],
          ['Soil pH', ...crops.map((c) => range(c.profile.ph))],
          ['Soil drainage', ...crops.map((c) => c.profile.drainage ?? 'Not listed')],
          ['Soil depth', ...crops.map((c) => c.profile.soil_depth ?? 'Not listed')],
          ['Sensitivity to water shortage', ...crops.map((c) => c.profile.drought_sensitivity ?? 'Not rated by the source')],
          ['Data sheet', ...crops.map((c) => <a href={c.profile.ecocrop_url} target="_blank" rel="noreferrer">FAO EcoCrop</a>)],
        ]} />
      </Card>

      <Card title="Constraints that shaped the guidance" note={result.advisory_note}>
        {constraints.length === 0 ? <p className="text-muted">No crop-specific rule applied. Add a zone and landscape to check for regional constraints.</p> : (
          <Table head={['Crop', 'Constraint', 'Shown because', 'Source']} rows={constraints.map((a) => [
            crops.find((c) => c.crop === a.crop)!.name, a.title.split(': ').at(-1)!.replace(/^./, (s) => s.toUpperCase()),
            Object.entries(a.triggered_by).map(([k, v]) => `${k.replaceAll('_', ' ')}: ${v.replaceAll('_', ' ')}`).join(', '),
            <Sources items={a.sources} />,
          ])} />
        )}
      </Card>
    </Page>
  )
}

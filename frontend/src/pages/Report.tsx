import type { Recommendation, Source } from '../api'
import { percent, titleCase } from '../api'
import { Button, NeedsResult, Page, Table } from '../ui'

function download(result: Recommendation) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }))
  const link = Object.assign(document.createElement('a'), { href: url, download: `crop-report-${result.generated_at.slice(0, 10)}.json` })
  link.click()
  URL.revokeObjectURL(url)
}

export default function Report({ result }: { result: Recommendation | null }) {
  if (!result) return <Page title="Report"><NeedsResult what="This page then turns it into a printable report." /></Page>
  const { inputs, model } = result
  const sources = [...new Map(result.advisories.flatMap((a) => a.sources).map((s): [string, Source] => [s.url, s])).values()]
  const cite = (s: Source) => sources.findIndex((x) => x.url === s.url) + 1
  const heading = 'mt-8 mb-2 text-lg font-semibold'
  return (
    <div className="space-y-4">
      <div className="no-print flex flex-wrap gap-3">
        <Button onClick={() => window.print()}>Print or save as PDF</Button>
        <Button variant="quiet" onClick={() => download(result)}>Download data (JSON)</Button>
      </div>
      <article className="rounded-xl border border-line bg-white p-6 sm:p-10 print:border-0 print:p-0">
        <h1 className="text-2xl font-semibold">Crop recommendation report</h1>
        <p className="mt-1 text-sm text-muted">
          Telangana Crop Intelligence. {new Date(result.generated_at).toLocaleString('en-IN', { dateStyle: 'long', timeStyle: 'short' })}.
          {' '}{model.algorithm} model {model.model_version}, rule set {result.rules_version}.
        </p>

        <h2 className={heading}>Recommended crops</h2>
        <Table head={['Rank and crop', 'Classifier probability', 'Note']} rows={result.candidates.map((c) => [
          `${c.rank}. ${c.name}`, percent(c.probability), c.weak ? 'Little model support' : '',
        ])} />
        {result.warnings.length > 0 && (
          <div className="mt-4 text-sm">
            <p className="font-semibold text-clay">Warnings</p>
            <ul className="list-disc pl-5">{result.warnings.map((w) => <li key={w.message}>{w.message}</li>)}</ul>
          </div>
        )}

        <h2 className={heading}>Inputs</h2>
        <dl className="grid grid-cols-2 gap-x-8 gap-y-1 text-sm sm:grid-cols-3">
          {([['Nitrogen', inputs.N], ['Phosphorus', inputs.P], ['Potassium', inputs.K], ['Temperature', `${inputs.temperature} °C`],
            ['Humidity', `${inputs.humidity}%`], ['Soil pH', inputs.ph], ['Rainfall', `${inputs.rainfall} mm`], ['District', inputs.district],
            ['Zone', inputs.zone], ['Landscape', inputs.landscape], ['Season', inputs.season], ['Irrigation', inputs.irrigation]] as const).map(([k, v]) => (
            <div key={k} className="flex justify-between gap-3 border-b border-line/60 py-1">
              <dt className="text-muted">{k}</dt><dd>{v === null ? 'Not given' : titleCase(String(v))}</dd>
            </div>
          ))}
        </dl>

        <h2 className={heading}>Guidance</h2>
        <p className="mb-3 text-sm text-muted">{result.advisory_note}</p>
        <ul className="space-y-3 text-sm">
          {result.advisories.map((a) => (
            <li key={a.rule_id + a.crop}>
              <span className="font-semibold">{a.title}.</span> {a.guidance}{' '}
              <span className="text-muted">[{a.sources.map(cite).join(', ')}] ({a.rule_id})</span>
            </li>
          ))}
        </ul>

        <h2 className={heading}>Limitations</h2>
        <p className="text-sm leading-relaxed">{result.disclaimer}</p>
        <p className="mt-2 text-sm leading-relaxed">
          The training data does not state the unit of N, P and K or the period of its rainfall values, and it has no regional,
          seasonal or yield information.
        </p>

        <h2 className={heading}>Sources</h2>
        <ol className="list-decimal space-y-1 pl-5 text-xs">
          {sources.map((s) => <li key={s.url}>{s.publisher}. {s.title}. <a href={s.url} className="break-all text-leaf">{s.url}</a></li>)}
        </ol>
        <p className="mt-3 text-xs text-muted">{result.attribution.join('. ')}.</p>
      </article>
    </div>
  )
}

import type { ReactNode } from 'react'
import { type Regions, titleCase, useApi } from '../api'
import { Card, Loading, Page, Sources, Table } from '../ui'

const Step = ({ title, children }: { title: string; children: ReactNode }) => (
  <li className="rounded-lg border border-line bg-white p-3 text-sm"><p className="font-semibold">{title}</p><p className="mt-0.5 text-muted">{children}</p></li>
)

export default function Methodology() {
  const { data, error } = useApi<Regions>('/regions')
  return (
    <Page title="Methodology" intro="Two separate layers produce a result. They meet only on the results page.">
      <section aria-label="System architecture" className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl bg-tint p-5">
          <h2 className="font-semibold text-forest">Layer A: machine-learning ranking</h2>
          <ol className="mt-3 space-y-2">
            <Step title="1. Seven numbers">N, P, K, temperature, humidity, pH, rainfall. No location.</Step>
            <Step title="2. Input checks">Impossible or far-out values are refused. Unusual ones raise warnings.</Step>
            <Step title="3. Saved classifier">Loaded once at startup after its hash is checked. It is never retrained by a request.</Step>
            <Step title="4. Top three crops">Ranked by class probability, with an explanation and a stability test.</Step>
          </ol>
        </div>
        <div className="rounded-xl bg-clay-tint p-5">
          <h2 className="font-semibold text-clay">Layer B: regional rules</h2>
          <ol className="mt-3 space-y-2">
            <Step title="1. Context">Zone or district, landscape, season, irrigation.</Step>
            <Step title="2. Published facts">University zone data, FAO crop requirements, ICAR-CRIDA practices.</Step>
            <Step title="3. Explicit rules">A rule fires only when every listed condition matches.</Step>
            <Step title="4. Sourced guidance">Drainage, erosion, moisture and irrigation advice, with its source and trigger.</Step>
          </ol>
        </div>
        <p className="max-w-prose text-sm md:col-span-2">
          Layer B cannot change Layer A's ranking. The training data has no regional column, so any claim that the model
          learned regional differences would be false.
        </p>
      </section>

      <Card title="How the model was built">
        <ol className="max-w-prose list-decimal space-y-2 pl-5 leading-relaxed">
          <li>Audit the data. Report unusual rows, but do not remove them.</li>
          <li>Set aside a stratified 20% test set.</li>
          <li>Tune a decision tree, a random forest and a support vector machine by 5-fold cross-validation on the other 80%. Scaling happens inside each fold.</li>
          <li>Choose the winner with a rule fixed in advance, then check whether calibration helps.</li>
          <li>Score every model once on the test set. Save the winner with its data hash, parameters and version.</li>
        </ol>
      </Card>

      {!data ? <Loading error={error} /> : (
        <>
          <Card title="Agro-climatic zones" note={<>Zones describe climate and soils across districts. They are not the same as plains or plateau. <Sources items={[data.source]} /></>}>
            <Table head={['Zone', 'Mean annual rainfall', 'Soils', 'Districts']} rows={data.zones.map((z) => [
              z.name, `${z.annual_rainfall_mm.mean} mm (${z.annual_rainfall_mm.range.join(' to ')})`, z.soils, z.districts.join(', '),
            ])} />
            <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-muted">{data.notes.map((n) => <li key={n}>{n}</li>)}</ul>
          </Card>
          <Card title={`All ${data.rules.length} rules`} note={`Rule set version ${data.rules_version}. Words in braces are filled in for each request.`}>
            <Table head={['Rule', 'Category', 'Applies when', 'Guidance', 'Sources']} rows={data.rules.map((r) => [
              <span className="whitespace-nowrap">{r.id}</span>, titleCase(r.category),
              Object.entries(r.when).map(([k, v]) => `${k.replaceAll('_', ' ')}: ${v.map((x) => x?.replaceAll('_', ' ') ?? 'not given').join(' or ')}`).join('; ') || 'Always',
              <span className="block min-w-64">{r.guidance}</span>,
              <Sources items={data.sources.filter((s) => r.sources.includes(s.id))} />,
            ])} />
          </Card>
        </>
      )}
    </Page>
  )
}

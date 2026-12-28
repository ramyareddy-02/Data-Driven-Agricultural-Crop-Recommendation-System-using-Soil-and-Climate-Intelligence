import { type Metadata, useApi } from '../api'
import { Card, linkButton, Loading, Notice, Table } from '../ui'

export default function Overview() {
  const { data, error } = useApi<Metadata>('/metadata')
  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-forest px-6 py-10 text-white sm:px-10">
        <h1 className="max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">Which crops fit this soil and climate?</h1>
        <p className="mt-4 max-w-2xl leading-relaxed text-white/85">
          Enter seven soil and climate measurements. A trained classifier ranks three crops, and sourced rules add
          guidance for Telangana's zones and for plains or plateau land.
        </p>
        <a href="#recommend" className="mt-6 inline-flex min-h-11 items-center rounded-lg bg-white px-5 font-semibold text-forest hover:bg-tint">
          Get a recommendation
        </a>
      </section>

      <div className="grid gap-6 md:grid-cols-2">
        <Card title="The model ranks crops">
          <p className="leading-relaxed">
            It learned from 2,200 rows covering 22 crops, using only N, P, K, temperature, humidity, pH and rainfall.
            It has never seen a district, a season or a landscape.
          </p>
        </Card>
        <Card title="The rules explain the place">
          <p className="leading-relaxed">
            Your zone, landscape, season and water supply select guidance from published sources. The rules never change
            the ranking. Every piece of guidance shows its source and why it appeared.
          </p>
        </Card>
      </div>

      <Card title="What you need to measure" note="Values outside the training range raise a warning. Values far outside it are refused.">
        {data ? (
          <Table head={['Input', 'Unit', 'Training range']} rows={data.features.map((f) => [
            f.label, f.unit, `${f.train_min.toFixed(1)} to ${f.train_max.toFixed(1)}`,
          ])} />
        ) : <Loading error={error} />}
      </Card>

      <Notice tone="warn" title="What this prototype cannot tell you">
        <ul className="mt-2 list-disc space-y-1 pl-5">
          <li>Yield, profit, or whether a crop will survive. The percentages are classifier estimates only.</li>
          <li>Fertiliser quantities. The dataset does not state the unit of its N, P and K values, so they cannot be matched to a Soil Health Card.</li>
          <li>What to do with annual or daily rainfall. The dataset does not state its rainfall period.</li>
        </ul>
      </Notice>
      <a href="#methodology" className={linkButton}>See how it works</a>
    </div>
  )
}

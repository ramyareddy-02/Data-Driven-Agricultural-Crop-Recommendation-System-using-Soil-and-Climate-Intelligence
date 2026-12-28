import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { type DatasetSummary, FEATURES, type Feature, type History, percent, titleCase, useApi } from '../api'
import { axis, Card, Chart, COLORS, Loading, Page, Select, Stat, Table } from '../ui'

export default function Dataset() {
  const { data, error } = useApi<DatasetSummary>('/datasets/summary')
  const history = useApi<History>('/datasets/history')
  const [feature, setFeature] = useState<Feature>('rainfall')
  const [crop, setCrop] = useState('rice')
  if (!data) return <Loading error={error} />

  const f = data.features[feature]
  const bins = f.histogram.map((b) => ({ ...b, label: b.from.toFixed(feature === 'ph' ? 1 : 0) }))
  const counts = Object.entries(data.rows_per_crop).map(([name, rows]) => ({ name, rows }))
  const ranges = Object.entries(data.ranges_by_crop).map(([name, r]) => ({ name, range: r[feature] }))
  const at = (v: number) => ((v - f.min) / (f.max - f.min)) * 100

  return (
    <Page title="Dataset explorer" intro="The training data, measured directly from the file in the repository.">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Rows" value={data.rows.toLocaleString('en-IN')} note={`${data.crops} crops`} />
        <Stat label="Missing values" value={data.missing_values} />
        <Stat label="Duplicate rows" value={data.duplicate_rows} note={`${data.near_duplicates.rows} near-duplicates`} />
        <Stat label="Nearest row is same crop" value={percent(data.nearest_neighbour_same_crop_share)} note="A sign of well-separated crops" />
      </div>

      <Card title="Known limitations">
        <ul className="max-w-prose list-disc space-y-2 pl-5 leading-relaxed">{data.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        <p className="mt-3 text-sm text-muted">{data.handling}</p>
      </Card>

      <Select label="Input to explore" className="max-w-xs" value={feature} onChange={(e) => setFeature(e.target.value as Feature)} options={FEATURES.map((x) => [x, x])} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Chart title={`Distribution of ${feature}`} note={`Median ${f.median.toFixed(1)}, range ${f.min.toFixed(1)} to ${f.max.toFixed(1)}. ${f.iqr_outliers} rows are statistical outliers. ${percent(f.between_crop_variance_share, 0)} of the variation is between crops.`}
          head={['From', 'To', 'Rows']} rows={bins.map((b) => [b.from.toFixed(1), b.to.toFixed(1), b.count])} height={320}>
          <ResponsiveContainer>
            <BarChart data={bins} barCategoryGap={1}>
              <CartesianGrid stroke={COLORS.grid} vertical={false} />
              <XAxis dataKey="label" {...axis} />
              <YAxis width={40} {...axis} />
              <Tooltip formatter={(v) => [v, 'Rows']} labelFormatter={(v) => `From ${v}`} cursor={{ fill: '#f3f6f2' }} />
              <Bar dataKey="count" fill={COLORS.main} radius={[3, 3, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </Chart>
        <Card title={`Range of ${feature} by crop`} note="Bar: minimum to maximum. Mark: median.">
          <ul className="space-y-1">
            {ranges.map(({ name, range: [low, mid, high] }) => (
              <li key={name} className="grid grid-cols-[6rem_minmax(0,1fr)] items-center gap-2 text-xs" title={`${name}: ${low.toFixed(1)} to ${high.toFixed(1)}, median ${mid.toFixed(1)}`}>
                <span>{name}</span>
                <span className="relative h-3 rounded-sm bg-ground">
                  <span className="absolute inset-y-0 rounded-sm bg-leaf/60" style={{ left: `${at(low)}%`, width: `max(3px, ${at(high) - at(low)}%)` }} />
                  <span className="absolute inset-y-0 w-0.5 bg-ink" style={{ left: `${at(mid)}%` }} />
                  <span className="sr-only">{low.toFixed(1)} to {high.toFixed(1)}, median {mid.toFixed(1)}</span>
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Correlation between inputs" note="Pearson correlation. Blue is positive, red is negative.">
          <div className="relative overflow-x-auto" tabIndex={0} role="group" aria-label="Correlation matrix">
            <table className="w-full min-w-md table-fixed border-separate border-spacing-0.5 text-center text-xs">
              <thead><tr><td className="w-20" />{FEATURES.map((c) => <th key={c} scope="col" className="truncate font-normal" title={c}>{c}</th>)}</tr></thead>
              <tbody>
                {FEATURES.map((r) => (
                  <tr key={r}>
                    <th scope="row" className="text-left font-normal">{r}</th>
                    {FEATURES.map((c) => {
                      const v = data.correlation[c][r]
                      return <td key={c} className="h-10 rounded-sm" style={{ background: `color-mix(in srgb, ${v >= 0 ? '#1b64be' : '#c93536'} ${Math.abs(v) * 100}%, #efefef)`, color: Math.abs(v) > 0.55 ? 'white' : '#14231b' }}>{v.toFixed(2)}</td>
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <Chart title="Rows per crop" note={data.balanced ? 'Every crop has the same number of rows, by construction.' : undefined} head={['Crop', 'Rows']} rows={counts.map((c) => [c.name, c.rows])} height={420}>
          <ResponsiveContainer>
            <BarChart data={counts} layout="vertical">
              <XAxis type="number" {...axis} />
              <YAxis type="category" dataKey="name" width={90} interval={0} {...axis} tick={{ fill: COLORS.axis, fontSize: 11 }} />
              <Tooltip cursor={{ fill: '#f3f6f2' }} />
              <Bar dataKey="rows" name="Rows" fill={COLORS.main} barSize={11} radius={[0, 3, 3, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </Chart>
      </div>

      <Card title="Where the data came from" note={`The Kaggle crop file is ${data.provenance.comparison.byte_identical ? 'byte-identical to' : 'different from'} the repository copy, so nothing was merged.`}>
        <Table head={['File', 'Rows', 'Licence stated by publisher', 'Obtained', 'SHA-256']} rows={Object.values(data.provenance.datasets).flatMap((d) =>
          Object.entries(d.files).map(([name, file]) => [
            <a href={d.url} target="_blank" rel="noreferrer">{name}</a>, file.rows.toLocaleString('en-IN'), d.license, d.obtained,
            <code title={file.sha256}>{file.sha256.slice(0, 12)}…</code>]))} />
      </Card>

      {history.data ? <HistoryCharts data={history.data} crop={crop} setCrop={setCrop} /> : <Loading error={history.error} />}
    </Page>
  )
}

function HistoryCharts({ data, crop, setCrop }: { data: History; crop: string; setCrop: (c: string) => void }) {
  const series = data.yield.crops[crop]
  const { rainfall } = data
  return (
    <section className="space-y-4">
      <div className="max-w-prose">
        <h2 className="text-xl font-semibold">Telangana history</h2>
        <p className="mt-1 text-sm text-muted">Background only. These records are past, state-level data and are never used by the recommendation model.</p>
      </div>
      <Select label="Crop" className="max-w-xs" value={crop} onChange={(e) => setCrop(e.target.value)} options={Object.keys(data.yield.crops).map((c) => [c, titleCase(c)])} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Chart title={`Reported yield: ${crop}`} note={`${data.yield.unit}. ${data.yield.scope}, ${data.yield.years.join(' to ')}.`} head={['Year', 'Yield']} rows={series.map((p) => [p.year, p.yield])}>
          <ResponsiveContainer>
            <LineChart data={series} margin={{ right: 16, top: 8 }}>
              <CartesianGrid stroke={COLORS.grid} vertical={false} />
              <XAxis dataKey="year" {...axis} />
              <YAxis domain={[0, 'auto']} width={40} {...axis} />
              <Tooltip formatter={(v) => [v, 'Yield (t/ha)']} />
              <Line dataKey="yield" stroke={COLORS.main} strokeWidth={2} dot={{ r: 4, fill: COLORS.main }} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </Chart>
        <Chart title="Average rainfall by month" note={`mm, ${rainfall.scope}, ${rainfall.years.join(' to ')}. Annual mean ${rainfall.annual_mean_mm} mm.`} head={['Month', 'mm']} rows={rainfall.monthly_mean_mm.map((m) => [m.month, m.mm])}>
          <ResponsiveContainer>
            <BarChart data={rainfall.monthly_mean_mm}>
              <CartesianGrid stroke={COLORS.grid} vertical={false} />
              <XAxis dataKey="month" {...axis} />
              <YAxis width={40} {...axis} />
              <Tooltip formatter={(v) => [`${v} mm`, 'Mean rainfall']} cursor={{ fill: '#f3f6f2' }} />
              <Bar dataKey="mm" fill={COLORS.main} radius={[4, 4, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </Chart>
      </div>
    </section>
  )
}

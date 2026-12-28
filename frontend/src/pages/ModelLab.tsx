import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { type Metrics, percent, useApi } from '../api'
import { axis, Card, Chart, COLORS, Loading, Notice, Page, Select, Stat, Table } from '../ui'

const VIEWS = {
  f1_macro: ['Macro-F1', (v: number) => v.toFixed(3)],
  accuracy: ['Accuracy', (v: number) => percent(v)],
  top3_accuracy: ['Top-3 accuracy', (v: number) => percent(v)],
  log_loss: ['Log loss (lower is better)', (v: number) => v.toFixed(3)],
} as const

export default function ModelLab() {
  const { data, error } = useApi<Metrics>('/models/metrics')
  const [view, setView] = useState<keyof typeof VIEWS>('f1_macro')
  const [chosen, setChosen] = useState('')
  if (!data) return <Loading error={error} />

  const names = Object.keys(data.models)
  const best = data.models[data.selected]
  const model = chosen || data.selected
  const { test } = data.models[model]
  const [label, format] = VIEWS[view]
  const bars = names.map((name) => ({ name, value: data.models[name].test[view] }))
  const importance = data.permutation_importance

  return (
    <Page title="Model laboratory" intro={`Every number here is read from the evaluation run for model ${data.model_version}. Models were tuned on ${data.split.train_rows} training rows and scored once on ${data.split.test_rows} held-out rows.`}>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Selected model" value={data.selected} />
        <Stat label="Test accuracy" value={percent(best.test.accuracy)} note={`${best.test.errors} errors in ${data.split.test_rows} rows`} />
        <Stat label="Test macro-F1" value={best.test.f1_macro.toFixed(3)} note={`CV ${best.cv.f1_macro.mean.toFixed(3)} ± ${best.cv.f1_macro.std.toFixed(3)}`} />
        <Stat label="Top-3 accuracy" value={percent(best.test.top3_accuracy)} />
      </div>
      <Notice tone="warn" title="Why these scores are so high">
        The dataset is constructed: 22 crops with exactly 100 rows each, in narrow and well-separated ranges. That makes
        them easy to tell apart. Accuracy on real fields could be much lower, and this dataset cannot measure it.
      </Notice>

      <Card title="Comparison of all models">
        <Table head={['Model', 'CV macro-F1', 'CV log loss', 'Test accuracy', 'Precision', 'Recall', 'Macro-F1', 'Weighted-F1', 'Top-3', 'Log loss', 'Fit time', 'Latency']}
          rows={names.map((n) => {
            const { cv, test: t, seconds } = data.models[n]
            return [n + (n === data.selected ? ' (selected)' : ''), `${cv.f1_macro.mean.toFixed(3)} ± ${cv.f1_macro.std.toFixed(3)}`, cv.log_loss.mean.toFixed(3),
              percent(t.accuracy), t.precision_macro.toFixed(3), t.recall_macro.toFixed(3), t.f1_macro.toFixed(3), t.f1_weighted.toFixed(3), percent(t.top3_accuracy),
              t.log_loss.toFixed(3), `${seconds.fit_best_model.toFixed(2)} s`, `${t.latency_ms.median.toFixed(1)} ms`]
          })} />
        <details className="mt-4 text-sm">
          <summary className="cursor-pointer py-1 text-muted">How the model was selected</summary>
          <p className="mt-2 max-w-prose leading-relaxed whitespace-pre-line">{data.selection.procedure}</p>
          <p className="mt-2">Shortlist: {data.selection.shortlist.join(', ')}. Added calibration: {data.selection.calibration.method}.</p>
        </details>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="min-w-0 space-y-3">
          <Select label="Metric" value={view} onChange={(e) => setView(e.target.value as keyof typeof VIEWS)}
            options={Object.entries(VIEWS).map(([k, v]) => [k, v[0]])} />
          <Chart title={label} note="Held-out test set." head={['Model', label]} rows={bars.map((b) => [b.name, format(b.value)])} height={240}>
            <ResponsiveContainer>
              <BarChart data={bars} layout="vertical" margin={{ right: 56 }}>
                <XAxis type="number" hide domain={[0, 'dataMax']} />
                <YAxis type="category" dataKey="name" width={110} {...axis} />
                <Tooltip formatter={(v) => [format(Number(v)), label]} cursor={{ fill: '#f3f6f2' }} />
                <Bar dataKey="value" fill={COLORS.main} barSize={22} radius={[0, 4, 4, 0]} isAnimationActive={false}
                  label={{ position: 'right', fill: '#14231b', fontSize: 12, formatter: (v: unknown) => format(Number(v)) }} />
              </BarChart>
            </ResponsiveContainer>
          </Chart>
        </div>
        <Chart title="Which inputs the model relies on" note="Drop in macro-F1 when one input is shuffled (10 repeats, test set). This shows reliance, not agronomic importance."
          head={['Input', 'Mean drop', 'Std. dev.']} rows={importance.map((r) => [r.feature, r.mean.toFixed(3), r.std.toFixed(3)])} height={290}>
          <ResponsiveContainer>
            <BarChart data={importance} layout="vertical" margin={{ right: 48 }}>
              <XAxis type="number" hide />
              <YAxis type="category" dataKey="feature" width={90} {...axis} />
              <Tooltip formatter={(v) => [Number(v).toFixed(3), 'Drop in macro-F1']} cursor={{ fill: '#f3f6f2' }} />
              <Bar dataKey="mean" fill={COLORS.main} barSize={18} radius={[0, 4, 4, 0]} isAnimationActive={false}
                label={{ position: 'right', fill: '#14231b', fontSize: 12, formatter: (v: unknown) => Number(v).toFixed(3) }} />
            </BarChart>
          </ResponsiveContainer>
        </Chart>
      </div>

      <Card title="Confusion matrix and class scores" note="Rows are the actual crop, columns the predicted crop. Test set, 20 rows per crop.">
        <Select label="Model" className="max-w-xs" value={model} onChange={(e) => setChosen(e.target.value)} options={names.map((n) => [n, n])} />
        <Matrix classes={data.classes} matrix={test.confusion_matrix} />
        <details className="mt-4 text-sm">
          <summary className="cursor-pointer py-1 text-muted">Show the per-class report</summary>
          <Table head={['Crop', 'Precision', 'Recall', 'F1', 'Rows']} rows={data.classes.map((c) => {
            const r = test.per_class[c]
            return [c, r.precision.toFixed(3), r.recall.toFixed(3), r['f1-score'].toFixed(3), r.support]
          })} />
        </details>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Chart title="Can the probabilities be trusted?" note={`Points near the dashed line are well calibrated. Expected calibration error for ${model}: ${test.calibration.expected_calibration_error.toFixed(3)}. Bins with few rows are noisy.`}
          head={['Probability bin', 'Rows', 'Mean probability', 'Observed accuracy']}
          rows={test.calibration.bins.map((b) => [b.bin, b.count, b.mean_probability.toFixed(3), b.observed_accuracy.toFixed(3)])}>
          <ResponsiveContainer>
            <LineChart data={test.calibration.bins} margin={{ right: 16, bottom: 16 }}>
              <CartesianGrid stroke={COLORS.grid} />
              <XAxis type="number" dataKey="mean_probability" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} {...axis} label={{ value: 'Mean top-1 probability', position: 'bottom', offset: 0, fontSize: 12, fill: COLORS.axis }} />
              <YAxis domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} width={40} {...axis} />
              <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#8b988f" strokeDasharray="4 4" />
              <Tooltip formatter={(v) => [Number(v).toFixed(3), 'Observed accuracy']} labelFormatter={(v) => `Mean probability ${Number(v).toFixed(3)}`} />
              <Line dataKey="observed_accuracy" stroke={COLORS.main} strokeWidth={2} dot={{ r: 4, fill: COLORS.main }} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </Chart>
        <Chart title="Accuracy with imprecise measurements" note={`${data.selected} on the test set after adding random noise to every input. Average of 5 repeats.`}
          head={['Noise (standard deviations)', 'Accuracy']} rows={data.noise_robustness.map((r) => [r.noise_in_std, percent(r.accuracy)])}>
          <ResponsiveContainer>
            <BarChart data={data.noise_robustness} margin={{ top: 20, bottom: 16 }}>
              <CartesianGrid stroke={COLORS.grid} vertical={false} />
              <XAxis dataKey="noise_in_std" {...axis} label={{ value: 'Noise added, in standard deviations', position: 'bottom', offset: 0, fontSize: 12, fill: COLORS.axis }} />
              <YAxis domain={[0, 1]} tickFormatter={(v) => percent(v, 0)} width={44} {...axis} />
              <Tooltip formatter={(v) => [percent(Number(v)), 'Accuracy']} cursor={{ fill: '#f3f6f2' }} />
              <Bar dataKey="accuracy" fill={COLORS.main} barSize={44} radius={[4, 4, 0, 0]} isAnimationActive={false}
                label={{ position: 'top', fill: '#14231b', fontSize: 12, formatter: (v: unknown) => percent(Number(v)) }} />
            </BarChart>
          </ResponsiveContainer>
        </Chart>
      </div>
    </Page>
  )
}

function Matrix({ classes, matrix }: { classes: string[]; matrix: number[][] }) {
  const max = Math.max(...matrix.flat())
  return (
    <div className="relative mt-4 overflow-x-auto" tabIndex={0} role="group" aria-label="Confusion matrix">
      <table className="border-separate border-spacing-0.5 text-center text-xs">
        <thead>
          <tr>
            <th scope="col" className="text-left font-medium text-muted">Actual</th>
            {classes.map((c) => <th key={c} scope="col" className="h-24 align-bottom font-normal"><span className="inline-block rotate-180 [writing-mode:vertical-rl]">{c}</span></th>)}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => (
            <tr key={classes[i]}>
              <th scope="row" className="pr-2 text-left font-normal">{classes[i]}</th>
              {row.map((v, j) => (
                <td key={j} title={`Actual ${classes[i]}, predicted ${classes[j]}: ${v}`} className="size-7 min-w-7 rounded-sm"
                  style={v === 0 ? { background: '#f3f6f2' } : i === j
                    ? { background: `color-mix(in srgb, #1b7a4b ${20 + (v / max) * 80}%, white)`, color: v / max > 0.45 ? 'white' : '#14231b' }
                    : { background: '#fdf1e6', color: '#9a4a12', fontWeight: 700, outline: '1px solid #9a4a12' }}>
                  {v || <span className="sr-only">0</span>}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-muted">Green: correct. Outlined: errors.</p>
    </div>
  )
}

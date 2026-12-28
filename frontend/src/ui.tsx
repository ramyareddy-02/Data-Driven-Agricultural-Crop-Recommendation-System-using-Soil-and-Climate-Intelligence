import type { ComponentProps, ReactNode } from 'react'
import type { Source } from './api'

/** Chart colours. The three series colours are distinguishable for colour-blind readers in any pairing. */
export const COLORS = { main: '#1b7a4b', series: ['#257de0', '#f47230', '#00b894'], positive: '#257de0', negative: '#ec4647', grid: '#e3e8e4', axis: '#55635a' }
export const axis = { tick: { fill: COLORS.axis, fontSize: 12 }, axisLine: false, tickLine: false } as const

export function Page({ title, intro, children }: { title: string; intro?: ReactNode; children: ReactNode }) {
  return (
    <div className="space-y-6">
      <header className="max-w-3xl">
        <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
        {intro && <p className="mt-2 text-muted leading-relaxed">{intro}</p>}
      </header>
      {children}
    </div>
  )
}

export function Card({ title, note, children, className = '' }: { title?: string; note?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 rounded-xl border border-line bg-white p-5 ${className}`}>
      {title && <h2 className="text-lg font-semibold">{title}</h2>}
      {note && <p className="mt-1 max-w-prose text-sm text-muted">{note}</p>}
      <div className={title ? 'mt-4' : ''}>{children}</div>
    </section>
  )
}

export function Notice({ tone = 'info', title, children }: { tone?: 'info' | 'warn'; title?: string; children: ReactNode }) {
  const style = tone === 'warn' ? 'border-clay/30 bg-clay-tint' : 'border-leaf/25 bg-tint'
  return (
    <div role={tone === 'warn' ? 'alert' : undefined} className={`rounded-xl border p-4 text-sm leading-relaxed ${style}`}>
      {title && <p className={`font-semibold ${tone === 'warn' ? 'text-clay' : 'text-forest'}`}>{title}</p>}
      {children}
    </div>
  )
}

export function Button({ variant = 'primary', className = '', ...props }: ComponentProps<'button'> & { variant?: 'primary' | 'quiet' }) {
  const style = variant === 'primary' ? 'bg-leaf text-white hover:bg-forest' : 'border border-line bg-white hover:bg-tint'
  return <button type="button" {...props} className={`min-h-11 rounded-lg px-4 font-medium transition-colors disabled:opacity-60 ${style} ${className}`} />
}

export const linkButton = 'inline-flex min-h-11 items-center rounded-lg bg-leaf px-4 font-medium text-white hover:bg-forest'
export const control = 'mt-1 block min-h-11 w-full rounded-lg border border-[#8b988f] bg-white px-3 aria-invalid:border-clay aria-invalid:bg-clay-tint'

export function Select({ label, options, className = '', ...props }: ComponentProps<'select'> & { label: string; options: [string, string][] }) {
  return (
    <label className={`block text-sm font-medium ${className}`}>
      {label}
      <select {...props} className={control}>
        {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
      </select>
    </label>
  )
}

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: string }) {
  return (
    <div className="rounded-xl border border-line bg-white p-4">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 text-2xl font-semibold">{value}</p>
      {note && <p className="mt-1 text-xs text-muted">{note}</p>}
    </div>
  )
}

export function Table({ head, rows, caption }: { head: ReactNode[]; rows: ReactNode[][]; caption?: string }) {
  return (
    <div className="relative overflow-x-auto" tabIndex={0} role="group" aria-label={caption ?? 'Data table'}>
      <table className="w-full text-left text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr className="border-b border-line text-muted">
            {head.map((h, i) => <th key={i} scope="col" className="py-2 pr-4 align-bottom font-medium">{h}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-line/60 last:border-0">
              {row.map((cell, j) => j === 0
                ? <th key={j} scope="row" className="py-2 pr-4 align-top font-medium">{cell}</th>
                : <td key={j} className="py-2 pr-4 align-top">{cell}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** A chart with its numbers available as a table, so nothing depends on seeing the picture. */
export function Chart({ title, note, head, rows, height = 280, children }: {
  title: string; note?: ReactNode; head: string[]; rows: ReactNode[][]; height?: number; children: ReactNode
}) {
  return (
    <Card title={title} note={note}>
      <div style={{ height }} role="img" aria-label={`${title}. The values are in the table below the chart.`}>{children}</div>
      <details className="no-print mt-3 text-sm">
        <summary className="cursor-pointer py-1 text-muted">Show values as a table</summary>
        <Table head={head} rows={rows} caption={title} />
      </details>
    </Card>
  )
}

export function Loading({ error }: { error?: string }) {
  return error
    ? <Notice tone="warn" title="This page could not load">{error}</Notice>
    : <p role="status" className="py-16 text-center text-muted">Loading…</p>
}

export function Sources({ items }: { items: Source[] }) {
  return (
    <span className="text-xs text-muted">
      Source: {items.map((s, i) => (
        <span key={s.id}>{i > 0 && '; '}<a href={s.url} target="_blank" rel="noreferrer">{s.publisher}: {s.title}</a></span>
      ))}
    </span>
  )
}

export function NeedsResult({ what }: { what: string }) {
  return (
    <Card title="No recommendation yet">
      <p className="mb-4 text-muted">Run a recommendation first. {what}</p>
      <a href="#recommend" className={linkButton}>Go to crop recommendation</a>
    </Card>
  )
}

import { Fragment } from 'react'
import type { Chart, Evidence, Result } from './api'

const number = new Intl.NumberFormat('en', { maximumFractionDigits: 3 })
export const format = (value: string | number | null) => value === null ? 'NULL' :
  typeof value === 'number' ? number.format(value) : value
export const time = (value: number) => value >= 1000 ? `${number.format(value / 1000)} s` : `${number.format(value)} ms`

export function DataTable({ result }: { result: Result }) {
  return <div className="scroll-table" tabIndex={0} role="region" aria-label="Query result rows">
    <table><thead><tr>{result.columns.map((column, i) => <th scope="col" key={i}>{column}
      {result.types[i]?.length > 0 && <small>{result.types[i].join(' / ')}</small>}</th>)}</tr></thead>
      <tbody>{result.rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}
        className={cell === null ? 'null' : typeof cell === 'number' ? 'numeric' : undefined}>{format(cell)}</td>)}</tr>)}</tbody>
    </table>
    {!result.rows.length && <p className="empty-small">The query returned no rows.</p>}
  </div>
}

export function Plot({ result, chart }: { result: Result; chart: Chart }) {
  if (chart.kind === 'table') return null
  if (chart.kind === 'kpi') return <div className="kpi"><small>{result.columns[chart.y]}</small>
    <strong>{format(result.rows[0][chart.y])}</strong></div>
  const { x, y, kind } = chart
  const ordered = kind === 'line' ? [...result.rows].sort((a, b) => String(a[x]).localeCompare(String(b[x]))) : result.rows
  const values = ordered.filter(row => typeof row[y] === 'number' && (kind !== 'scatter' || typeof row[x] === 'number'))
  if (!values.length) return null
  const width = 680, height = 245, left = 87, right = 22, top = 15, bottom = 54
  const innerW = width - left - right, innerH = height - top - bottom
  const minimum = Math.min(0, ...values.map(row => Number(row[y])))
  const maximum = Math.max(minimum + 1, ...values.map(row => Number(row[y])))
  const xMin = kind === 'scatter' ? Math.min(...values.map(row => Number(row[x]))) : 0
  const xMax = kind === 'scatter' ? Math.max(...values.map(row => Number(row[x])), xMin + 1) : 1
  const yAt = (value: number) => top + (maximum - value) / (maximum - minimum) * innerH
  const step = innerW / values.length
  const points = values.map((row, i) => ({
    x: kind === 'scatter' ? left + (Number(row[x]) - xMin) / (xMax - xMin) * innerW : left + (i + .5) * step,
    y: yAt(Number(row[y])), label: format(row[x]), value: Number(row[y]),
  }))
  // Break a time-series segment at NULL rather than connecting across missing data.
  const line = ordered.reduce<{ path: string; open: boolean; i: number }>((acc, row, index) => {
    if (typeof row[y] !== 'number') return { ...acc, open: false }
    const px = left + (index + .5) * (innerW / ordered.length)
    return { path: acc.path + ` ${acc.open ? 'L' : 'M'}${px},${yAt(row[y])}`, open: true, i: acc.i + 1 }
  }, { path: '', open: false, i: 0 }).path
  const ticks = [0, 1, 2, 3, 4].map(i => minimum + (maximum - minimum) * i / 4)
  const labelEvery = Math.max(1, Math.ceil(values.length / 6))
  return <figure className="plot">
    <figcaption>{result.columns[y]} by {result.columns[x]}</figcaption>
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${kind} chart. Exact values in the result table below.`}>
      {ticks.map(tick => <g key={tick}><line x1={left} x2={width-right} y1={yAt(tick)} y2={yAt(tick)} />
        <text x={left-10} y={yAt(tick)+4} textAnchor="end">{format(tick)}</text></g>)}
      {kind === 'line' && <path d={line} fill="none" stroke="var(--accent)" strokeWidth="2.6" />}
      {points.map((point, i) => {
        const position = kind === 'line' ? left + (ordered.findIndex(row => format(row[x]) === point.label) + .5) *
          (innerW / ordered.length) : point.x
        return <Fragment key={i}>
          {kind === 'bar' ? <rect x={position - Math.min(16, step / 3)} width={Math.min(32, step / 1.5)}
            y={Math.min(point.y, yAt(0))} height={Math.abs(point.y - yAt(0))} rx="2"><title>{point.label}: {format(point.value)}</title></rect> :
            <circle cx={position} cy={point.y} r={kind === 'scatter' ? 4 : 3}><title>{point.label}: {format(point.value)}</title></circle>}
          {kind !== 'scatter' && i % labelEvery === 0 && <text x={position} y={height-27} textAnchor="middle">{point.label.slice(0, 12)}</text>}
        </Fragment>
      })}
      {kind === 'scatter' && [xMin, (xMin + xMax) / 2, xMax].map((tick, i) =>
        <text key={i} x={left + i * innerW / 2} y={height - 27} textAnchor="middle">{format(tick)}</text>)}
      <text x={left + innerW / 2} y={height - 6} textAnchor="middle">{result.columns[x]}</text>
    </svg>
  </figure>
}

export function Results({ evidence }: { evidence: Evidence }) {
  const { result, report } = evidence
  if (!result || !report) return <p className="notice">{evidence.message ?? 'No result rows were produced.'}</p>
  return <>
    <div className="result-head"><p>{report.row_count} returned {report.row_count === 1 ? 'row' : 'rows'} · {time(result.elapsed_ms)}
      {result.truncated && <strong> · Truncated</strong>}</p>
      <div className="exports" aria-label="Export evidence">
        {['csv', 'json', 'md'].map(kind => <a key={kind} href={`/api/evidence/${evidence.id}/export/${kind}`}>{kind.toUpperCase()}</a>)}
      </div>
    </div>
    <Plot result={result} chart={report.chart} />
    <DataTable result={result} />
    {report.facts.length > 0 && <details><summary>Numerical summary</summary><ul>{report.facts.map(fact =>
      <li key={fact.index}><strong>{fact.column}</strong> · {fact.min === fact.max ? format(fact.min) :
        `${format(fact.min)} to ${format(fact.max)}`} in the returned rows</li>)}</ul></details>}
  </>
}

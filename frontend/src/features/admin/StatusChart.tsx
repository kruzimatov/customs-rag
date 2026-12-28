import { useTranslation } from 'react-i18next'
import { formatDate } from '@/shared/lib/format-date'
import type { Overview } from './api'

type Day = Overview['per_day'][number]
// stacked bottom to top; colors are the --viz-* tokens in styles.css
const SERIES = [
  ['answered', 'var(--viz-answered)'],
  ['clarification', 'var(--viz-clarification)'],
  ['not_found', 'var(--viz-not-found)'],
] as const

const total = (d: Day) => d.answered + d.clarification + d.not_found
const short = (day: string) => formatDate(day).replace(/[./]\d{4}$/, '') // 22.04.2026 -> 22.04

function Swatch({ color }: { color: string }) {
  return <span className="size-2.5 shrink-0 rounded-[3px]" style={{ background: color }} aria-hidden />
}

/** Questions per day, stacked by answer status. Hover or focus a day for its numbers; a table is there for screen readers. */
export function StatusChart({ days }: { days: Day[] }) {
  const { t } = useTranslation()
  const max = Math.max(1, ...days.map(total))
  const label = (key: (typeof SERIES)[number][0]) => t(`admin.overview.legend.${key}`)

  return (
    <figure className="relative grid gap-3">
      <ul className="text-muted-foreground flex flex-wrap gap-x-4 gap-y-1 text-xs">
        {SERIES.map(([key, color]) => (
          <li key={key} className="inline-flex items-center gap-1.5">
            <Swatch color={color} />
            {label(key)}
          </li>
        ))}
      </ul>
      <div className="relative" aria-hidden>
        <span className="text-muted-foreground absolute -top-1 left-0 text-[11px] tabular-nums">{max}</span>
        <div className="border-border/70 relative flex h-44 items-end gap-0.5 border-b pt-4 pl-6 sm:gap-1">
          <div className="pointer-events-none absolute top-4 right-0 bottom-0 left-6">
            <div className="border-border/60 absolute inset-x-0 top-0 border-t border-dashed" />
            <div className="border-border/60 absolute inset-x-0 top-1/2 border-t border-dashed" />
            <span className="text-muted-foreground absolute top-1/2 -left-6 -translate-y-1/2 text-[11px] tabular-nums">
              {Math.round(max / 2)}
            </span>
          </div>
          {days.map((d) => {
            const sum = total(d)
            return (
              <div key={d.day} className="group relative flex h-full min-w-0 flex-1 items-end justify-center">
                {sum > 0 && (
                  <div
                    className="flex w-full max-w-7 flex-col-reverse gap-0.5 overflow-hidden rounded-t-[4px]"
                    style={{ height: `${(sum / max) * 100}%` }}
                  >
                    {SERIES.filter(([key]) => d[key] > 0).map(([key, color]) => (
                      <div key={key} style={{ flex: `${d[key]} 0 0`, background: color }} />
                    ))}
                  </div>
                )}
                <div className="bg-popover text-popover-foreground pointer-events-none absolute bottom-full z-10 mb-1 hidden w-max rounded-md border px-2.5 py-2 text-xs shadow-md group-hover:block">
                  <p className="font-medium">{formatDate(d.day)}</p>
                  {SERIES.map(([key, color]) => (
                    <p key={key} className="mt-1 flex items-center gap-1.5">
                      <Swatch color={color} />
                      {label(key)}: <span className="tabular-nums">{d[key]}</span>
                    </p>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
        <div className="text-muted-foreground flex justify-between pt-1.5 pl-6 text-[11px]">
          {[0, Math.floor(days.length / 2), days.length - 1]
            .filter((i, n, all) => all.indexOf(i) === n)
            .map((i) => (
              <span key={i}>{short(days[i]?.day ?? '')}</span>
            ))}
        </div>
      </div>
      <table className="sr-only top-0 left-0">
        <caption>{t('admin.overview.perDay')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('admin.usage.day')}</th>
            {SERIES.map(([key]) => (
              <th key={key} scope="col">
                {label(key)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {days.map((d) => (
            <tr key={d.day}>
              <th scope="row">{formatDate(d.day)}</th>
              {SERIES.map(([key]) => (
                <td key={key}>{d[key]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  )
}

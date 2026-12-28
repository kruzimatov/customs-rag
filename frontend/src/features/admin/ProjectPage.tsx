import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { cn } from '@/shared/lib/utils'
import { PageHeader } from './PageHeader'
import { type Bar, HARDWARE, MODELS, NOW, SEARCH, SETUP, TESTED_NOT_USED, TRIED } from './project-facts'

const cell = 'px-4 py-2.5 align-top'
const head = 'px-4 py-2.5 text-left font-medium'
const KEPT_STYLE = {
  kept: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400',
  dropped: 'bg-muted text-muted-foreground',
  option: 'bg-amber-500/15 text-amber-700 dark:text-amber-400',
} as const

function Section({ title, text, children }: { title: string; text?: string; children: ReactNode }) {
  return (
    <section className="bg-card grid content-start gap-3 rounded-xl border p-4">
      <div>
        <h2 className="text-sm font-semibold">{title}</h2>
        {text && <p className="text-muted-foreground mt-0.5 text-xs">{text}</p>}
      </div>
      {children}
    </section>
  )
}

function Bars({ rows, label }: { rows: Bar[]; label: string }) {
  const { t } = useTranslation()
  return (
    <ul className="grid gap-2.5" aria-label={label}>
      {rows.map((r) => (
        <li key={r.label} className="grid gap-1 sm:grid-cols-[13rem_1fr] sm:items-center sm:gap-3">
          <span className="text-sm leading-tight">
            {r.label}
            <span className="text-muted-foreground block text-xs">
              {r.note}
              {r.live && <span className="sr-only">, {t('admin.project.live')}</span>}
            </span>
          </span>
          <span className="flex items-center gap-2">
            <span className="bg-muted relative h-5 flex-1 overflow-hidden rounded">
              <span
                className={cn(
                  'absolute inset-y-0 left-0 rounded-r',
                  r.live ? 'bg-primary' : 'bg-muted-foreground/40',
                )}
                style={{ width: `${r.value * 100}%` }}
              />
            </span>
            <span className="w-12 text-right text-sm font-semibold tabular-nums">{r.shown}</span>
          </span>
        </li>
      ))}
    </ul>
  )
}

/** The project on one page for demos: what runs now, how the options compare, what was tried. Static, measured numbers. */
export function ProjectPage() {
  const { t } = useTranslation()
  const tiles = t('admin.project.tiles', { returnObjects: true }) as readonly (readonly [string, string])[]
  return (
    <div className="grid gap-4">
      <PageHeader title={t('admin.project.title')} text={t('admin.project.text')} />

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title={t('admin.project.nowTitle')}>
          <dl className="grid gap-2 text-sm">
            {NOW.map(([k, v]) => (
              <div key={k} className="grid gap-0.5 sm:grid-cols-[9rem_1fr] sm:gap-3">
                <dt className="text-muted-foreground">{k}</dt>
                <dd className="font-medium">{v}</dd>
              </div>
            ))}
          </dl>
        </Section>
        <Section title={t('admin.project.testedTitle')}>
          <dl className="grid gap-2 text-sm">
            {TESTED_NOT_USED.map(([k, v]) => (
              <div key={k} className="grid gap-0.5 sm:grid-cols-[12rem_1fr] sm:gap-3">
                <dt className="font-medium">{k}</dt>
                <dd className="text-muted-foreground">{v}</dd>
              </div>
            ))}
          </dl>
        </Section>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {tiles.map(([value, label]) => (
          <div key={label} className="bg-card rounded-xl border p-3 sm:p-4">
            <p className="text-2xl font-semibold tracking-tight tabular-nums">{value}</p>
            <p className="text-muted-foreground mt-0.5 text-xs">{label}</p>
          </div>
        ))}
      </div>

      <Section title={t('admin.project.setup')}>
        <div className="-mx-4 overflow-x-auto">
          <table className="w-full min-w-[560px] text-sm">
            <thead className="text-muted-foreground bg-muted/40 text-xs">
              <tr>
                <th scope="col" className={head}>
                  {t('admin.project.step')}
                </th>
                <th scope="col" className={head}>
                  {t('admin.project.now')}
                </th>
                <th scope="col" className={head}>
                  {t('admin.project.before')}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {SETUP.map((r) => (
                <tr key={r.step}>
                  <td className={cell}>{r.step}</td>
                  <td className={cn(cell, 'font-medium')}>{r.live}</td>
                  <td className={cn(cell, 'text-muted-foreground')}>{r.before}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title={t('admin.project.models')} text={t('admin.project.modelsText')}>
          <Bars rows={MODELS} label={t('admin.project.models')} />
        </Section>
        <Section title={t('admin.project.search')} text={t('admin.project.searchText')}>
          <Bars rows={SEARCH} label={t('admin.project.search')} />
        </Section>
      </div>

      <Section title={t('admin.project.tried')} text={t('admin.project.triedText')}>
        <ul className="divide-y">
          {TRIED.map((r) => (
            <li key={r.idea} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 py-2.5">
              <span className="min-w-0 flex-1 text-sm">
                {r.idea}
                <span className="text-muted-foreground block text-xs">{r.result}</span>
              </span>
              <span className={cn('rounded px-2 py-0.5 text-xs font-medium', KEPT_STYLE[r.kept])}>
                {t(`admin.project.kept.${r.kept}`)}
              </span>
            </li>
          ))}
        </ul>
      </Section>

      <Section title={t('admin.project.hardware')} text={t('admin.project.hardwareText')}>
        <div className="-mx-4 overflow-x-auto">
          <table className="w-full min-w-[560px] text-sm">
            <thead className="text-muted-foreground bg-muted/40 text-xs">
              <tr>
                <th scope="col" className={head}>
                  {t('admin.project.option')}
                </th>
                <th scope="col" className={head}>
                  {t('admin.project.gpus')}
                </th>
                <th scope="col" className={cn(head, 'text-right')}>
                  F1
                </th>
                <th scope="col" className={head}>
                  {t('admin.project.cost')}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {HARDWARE.map((r) => (
                <tr key={r.option}>
                  <td className={cn(cell, 'font-medium')}>{r.option}</td>
                  <td className={cell}>{r.gpus}</td>
                  <td className={cn(cell, 'text-right tabular-nums')}>{r.f1}</td>
                  <td className={cn(cell, 'text-muted-foreground')}>{r.cost}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  )
}

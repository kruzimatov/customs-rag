import { ArrowRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { formatDate, formatDateTime } from '@/shared/lib/format-date'
import { cn } from '@/shared/lib/utils'
import { Skeleton } from '@/shared/ui/skeleton'
import { type AuditRow, type Overview, useAudit, useOverview } from './api'
import { AuditItem } from './AuditPage'
import { ErrorText } from './ErrorText'
import { PageHeader } from './PageHeader'
import { StatusChart } from './StatusChart'

const PERIODS = [7, 30, 90] as const
// Final test-split run, 3 Dec 2026 (backend/docs/RAG_RESEARCH.md R166). Live answers have no answer key, so accuracy
// comes from this hand-labelled run; update these numbers only after a new full test run.
const TEST_RUN = {
  questions: 114,
  f1: 0.68,
  status: 84,
  notFound: '15/15',
  precision: 0.77,
  recall: 0.65,
  date: '2026-12-03',
}
const pct = (part: number, whole: number) => (whole ? Math.round((part / whole) * 100) : 0)

function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="bg-card rounded-xl border p-3 sm:p-4">
      <p className="text-muted-foreground text-sm">{label}</p>
      <p className="mt-1 text-2xl font-semibold tracking-tight tabular-nums">{value}</p>
      {hint && <p className="text-muted-foreground mt-0.5 text-xs">{hint}</p>}
    </div>
  )
}

function Card({
  title,
  link,
  children,
}: {
  title: string
  link?: { to: string; label: string }
  children: ReactNode
}) {
  return (
    <section className="bg-card grid content-start gap-3 rounded-xl border p-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold">{title}</h2>
        {link && (
          <Link
            to={link.to}
            className="text-muted-foreground hover:text-foreground inline-flex min-h-8 items-center gap-1 text-xs"
          >
            {link.label}
            <ArrowRight className="size-3.5" aria-hidden />
          </Link>
        )}
      </div>
      {children}
    </section>
  )
}

export function OverviewPage() {
  const { t } = useTranslation()
  const [days, setDays] = useState<(typeof PERIODS)[number]>(7)
  const overview = useOverview(days)
  const audit = useAudit()

  const periods = (
    <fieldset className="bg-muted inline-flex rounded-lg p-0.5">
      <legend className="sr-only">{t('admin.overview.period')}</legend>
      {PERIODS.map((p) => (
        <button
          key={p}
          type="button"
          aria-pressed={days === p}
          onClick={() => setDays(p)}
          className={cn(
            'focus-visible:ring-ring/50 min-h-8 rounded-md px-3 text-sm outline-none focus-visible:ring-2',
            days === p
              ? 'bg-background font-medium shadow-sm'
              : 'text-muted-foreground hover:text-foreground',
          )}
        >
          {t(`admin.overview.days.${p}`)}
        </button>
      ))}
    </fieldset>
  )

  return (
    <>
      <PageHeader title={t('admin.overview.title')} text={t('admin.overview.text')} actions={periods} />
      {overview.isError && <ErrorText error={overview.error} />}
      {overview.isPending ? (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-busy="true">
          {Array.from({ length: 8 }, (_, i) => (
            <Skeleton key={i} className="h-24 rounded-xl" />
          ))}
        </div>
      ) : (
        overview.data && <OverviewBody o={overview.data} audit={audit.data?.slice(0, 5)} />
      )}
    </>
  )
}

function OverviewBody({ o, audit }: { o: Overview; audit?: AuditRow[] }) {
  const { t } = useTranslation()
  const rated = o.feedback_up + o.feedback_down
  return (
    <div className="grid gap-4">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label={t('admin.overview.questions')} value={o.questions} />
        <Stat
          label={t('admin.overview.answered')}
          value={o.answered}
          hint={t('admin.overview.share', { share: pct(o.answered, o.questions) })}
        />
        <Stat
          label={t('admin.overview.notFound')}
          value={o.not_found}
          hint={t('admin.overview.share', { share: pct(o.not_found, o.questions) })}
        />
        <Stat
          label={t('admin.overview.ratings')}
          value={rated ? `${pct(o.feedback_up, rated)}%` : '–'}
          hint={
            rated
              ? t('admin.overview.ratingsValue', { up: o.feedback_up, down: o.feedback_down })
              : t('admin.overview.noRatings')
          }
        />
        <Stat
          label={t('admin.overview.activeUsers')}
          value={o.active_users}
          hint={t('admin.overview.users', { total: o.total_users, new: o.new_users })}
        />
        <Stat
          label={t('admin.overview.median')}
          value={
            o.median_seconds === null
              ? '–'
              : t('admin.overview.seconds', { value: Math.round(o.median_seconds) })
          }
          hint={t('admin.overview.medianHint')}
        />
        <Stat
          label={t('admin.overview.cost')}
          value={`$${o.cost_usd.toFixed(2)}`}
          hint={t('admin.overview.costHint')}
        />
        <Stat
          label={t('admin.overview.documents')}
          value={o.documents}
          hint={t('admin.overview.hidden', { count: o.hidden_documents })}
        />
      </div>

      <Card title={t('admin.overview.accuracy')}>
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {(
            [
              ['f1', TEST_RUN.f1.toFixed(2)],
              ['status', `${TEST_RUN.status}%`],
              ['notFoundRight', TEST_RUN.notFound],
              ['precisionRecall', `${TEST_RUN.precision.toFixed(2)} / ${TEST_RUN.recall.toFixed(2)}`],
            ] as const
          ).map(([key, value]) => (
            <div key={key}>
              <dt className="text-muted-foreground text-xs">{t(`admin.overview.test.${key}`)}</dt>
              <dd className="text-xl font-semibold tracking-tight tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
        <p className="text-muted-foreground text-xs">
          {t('admin.overview.accuracyNote', { count: TEST_RUN.questions, date: formatDate(TEST_RUN.date) })}
        </p>
      </Card>

      <Card title={t('admin.overview.perDay')}>
        {o.questions === 0 ? (
          <p className="text-muted-foreground py-8 text-center text-sm">{t('admin.overview.chartEmpty')}</p>
        ) : (
          <StatusChart days={o.per_day} />
        )}
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card
          title={t('admin.overview.unanswered')}
          link={{ to: '/admin/quality?kind=unanswered', label: t('admin.overview.allQuality') }}
        >
          {o.unanswered.length === 0 ? (
            <p className="text-muted-foreground py-4 text-sm">{t('admin.overview.unansweredEmpty')}</p>
          ) : (
            <ul className="divide-y">
              {o.unanswered.map((u) => (
                <li key={u.message_id} className="grid gap-0.5 py-2.5">
                  <span className="line-clamp-2 text-sm">{u.question ?? u.answer}</span>
                  <span className="text-muted-foreground text-xs">
                    {u.user_email} · {formatDateTime(u.created_at)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card
          title={t('admin.overview.recent')}
          link={{ to: '/admin/audit', label: t('admin.overview.allAudit') }}
        >
          {!audit?.length ? (
            <p className="text-muted-foreground py-4 text-sm">{t('admin.overview.recentEmpty')}</p>
          ) : (
            <ul className="divide-y">
              {audit.map((row) => (
                <AuditItem key={row.id} row={row} />
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  )
}

import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { formatDateTime } from '@/shared/lib/format-date'
import { Skeleton } from '@/shared/ui/skeleton'
import { type AuditRow, useAudit } from './api'
import { ErrorText } from './ErrorText'
import { PageHeader } from './PageHeader'

const ON_DOCUMENT = new Set<AuditRow['action']>([
  'draft_added',
  'published',
  'publish_failed',
  'hidden',
  'shown',
])

/** One admin action: what, on which act or account, by whom, when. */
export function AuditItem({ row }: { row: AuditRow }) {
  const { t } = useTranslation()
  return (
    <li className="flex flex-col gap-0.5 py-3 sm:flex-row sm:items-baseline sm:gap-4">
      <span className="min-w-0 flex-1 text-sm">
        <span className={row.action === 'publish_failed' ? 'text-destructive font-medium' : 'font-medium'}>
          {t(`admin.audit.actions.${row.action}`)}
        </span>{' '}
        {ON_DOCUMENT.has(row.action) ? (
          <Link
            to={`/admin/documents/${row.target}`}
            className="font-mono text-xs underline-offset-4 hover:underline"
          >
            lex {row.target}
          </Link>
        ) : (
          <span>{row.target}</span>
        )}
        {row.detail && <span className="text-muted-foreground"> · {row.detail}</span>}
      </span>
      <span className="text-muted-foreground text-xs">
        {row.actor ?? t('admin.audit.system')} · {formatDateTime(row.created_at)}
      </span>
    </li>
  )
}

export function AuditPage() {
  const { t } = useTranslation()
  const audit = useAudit()
  return (
    <>
      <PageHeader title={t('admin.audit.title')} text={t('admin.audit.text')} />
      {audit.isPending ? (
        <Skeleton className="h-64 w-full" />
      ) : audit.isError ? (
        <ErrorText error={audit.error} />
      ) : audit.data.length === 0 ? (
        <p className="text-muted-foreground py-10 text-center text-sm">{t('admin.audit.empty')}</p>
      ) : (
        <ul className="divide-y rounded-lg border px-4">
          {audit.data.map((row) => (
            <AuditItem key={row.id} row={row} />
          ))}
        </ul>
      )}
    </>
  )
}

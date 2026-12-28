import { RotateCw } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { formatDateTime } from '@/shared/lib/format-date'
import { Button } from '@/shared/ui/button'
import { Skeleton } from '@/shared/ui/skeleton'
import { useJobs, useRetryJob } from './api'
import { JobState } from './badges'
import { errorText } from './error-text'
import { ErrorText } from './ErrorText'
import { PageHeader } from './PageHeader'

function JobsBody() {
  const { t } = useTranslation()
  const jobs = useJobs()
  const retry = useRetryJob()

  if (jobs.isPending) return <Skeleton className="h-48 w-full" />
  if (jobs.isError) return <ErrorText error={jobs.error} />
  if (jobs.data.length === 0)
    return <p className="text-muted-foreground py-10 text-center text-sm">{t('admin.jobs.empty')}</p>

  return (
    <ul className="divide-y rounded-lg border">
      {jobs.data.map((job) => (
        <li key={job.id} className="grid gap-1.5 px-4 py-3">
          <div className="flex flex-wrap items-center gap-3">
            <JobState state={job.state} />
            <span className="text-sm font-medium">{t(`admin.jobs.kind.${job.kind}`)}</span>
            {job.lex_id && (
              <Link
                to={`/admin/documents/${job.lex_id}`}
                className="text-muted-foreground font-mono text-xs hover:underline"
              >
                lex {job.lex_id}
              </Link>
            )}
            <span className="text-muted-foreground ml-auto text-xs">
              {formatDateTime(job.created_at)}
              {job.created_by && ` · ${job.created_by}`}
            </span>
            {job.state === 'failed' && (
              <Button
                variant="outline"
                size="sm"
                disabled={retry.isPending}
                onClick={() =>
                  retry.mutate(job.id, {
                    onSuccess: () => toast.success(t('admin.jobs.retried')),
                    onError: (error) => toast.error(errorText(error, t)),
                  })
                }
              >
                <RotateCw aria-hidden />
                {t('admin.jobs.retry')}
              </Button>
            )}
          </div>
          {job.error && <p className="text-destructive font-mono text-xs break-words">{job.error}</p>}
        </li>
      ))}
    </ul>
  )
}

export function JobsPage() {
  const { t } = useTranslation()
  return (
    <>
      <PageHeader title={t('admin.pages.jobs.title')} text={t('admin.pages.jobs.text')} />
      <JobsBody />
    </>
  )
}

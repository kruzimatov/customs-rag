import { ArrowLeft, ExternalLink, Eye, EyeOff } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { formatDateTime } from '@/shared/lib/format-date'
import { Button } from '@/shared/ui/button'
import { Skeleton } from '@/shared/ui/skeleton'
import { AddDocumentDialog } from './AddDocumentDialog'
import { useDocument, useSetSearchable } from './api'
import { ActStatus, VersionStatus } from './badges'
import { errorText } from './error-text'
import { ErrorText } from './ErrorText'
import { PublishButton } from './PublishButton'

export function DocumentPage() {
  const { t } = useTranslation()
  const { lexId = '' } = useParams()
  const detail = useDocument(lexId)
  const setSearchable = useSetSearchable(lexId)

  if (detail.isPending) return <Skeleton className="h-64 w-full" />
  if (detail.isError) return <ErrorText error={detail.error} />

  const { document: doc, versions } = detail.data
  const toggle = (searchable: boolean) =>
    setSearchable.mutate(searchable, {
      onSuccess: () => {
        toast.success(t(searchable ? 'admin.detail.shownToast' : 'admin.detail.hiddenToast'))
        void detail.refetch()
      },
      onError: (error) => toast.error(errorText(error, t)),
    })

  return (
    <div className="grid gap-6">
      <header className="grid gap-2">
        <Link
          to="/admin/documents"
          className="text-muted-foreground hover:text-foreground -ml-0.5 inline-flex min-h-8 items-center gap-1.5 self-start text-sm"
        >
          <ArrowLeft className="size-4" aria-hidden />
          {t('admin.nav.documents')}
        </Link>
        <span className="text-muted-foreground font-mono text-xs">lex {lexId}</span>
        <h1 className="text-2xl leading-tight font-semibold tracking-tight">{doc?.title ?? lexId}</h1>
        {doc && (
          <div className="text-muted-foreground flex flex-wrap items-center gap-3 text-sm">
            <ActStatus status={doc.status} />
            <span>
              {t('admin.documents.punkts')}: {doc.chunk_count}
            </span>
            <span>
              {doc.status === 'repealed'
                ? t('admin.detail.repealedOut')
                : doc.searchable
                  ? t('admin.detail.searchable')
                  : t('admin.documents.hidden')}
            </span>
          </div>
        )}
        <div className="mt-2 flex flex-wrap gap-2">
          <AddDocumentDialog label={t('admin.detail.newDraft')} lexId={lexId} />
          {doc && (
            <Button
              variant="outline"
              disabled={setSearchable.isPending}
              onClick={() => toggle(!doc.searchable)}
            >
              {doc.searchable ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
              {doc.searchable ? t('admin.detail.hide') : t('admin.detail.show')}
            </Button>
          )}
          <Button asChild variant="ghost">
            <a href={`https://lex.uz/docs/${lexId}`} target="_blank" rel="noreferrer noopener">
              <ExternalLink aria-hidden />
              {t('admin.detail.openOnLex')}
            </a>
          </Button>
        </div>
      </header>

      <section className="grid gap-3">
        <h2 className="text-sm font-semibold">{t('admin.detail.versions')}</h2>
        <ul className="divide-y rounded-lg border">
          {versions.map((v) => (
            <li key={v.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
              <span className="w-10 font-mono text-sm">v{v.version}</span>
              <VersionStatus status={v.status} />
              <span className="text-muted-foreground order-last w-full min-w-0 text-xs sm:order-none sm:w-auto sm:flex-1">
                {t(`admin.source.${v.source}`)} · {formatDateTime(v.published_at ?? v.created_at)}
                {v.created_by && ` · ${v.created_by}`}
              </span>
              <Button asChild variant="ghost" size="sm">
                <Link to={`/admin/versions/${v.id}`}>{t('admin.detail.preview')}</Link>
              </Button>
              {v.status === 'superseded' && (
                <PublishButton
                  versionId={v.id}
                  variant="outline"
                  label={t('admin.detail.rollback')}
                  title={t('admin.detail.rollbackTitle', { version: v.version })}
                  text={t('admin.detail.rollbackText')}
                  onDone={() => void detail.refetch()}
                />
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}

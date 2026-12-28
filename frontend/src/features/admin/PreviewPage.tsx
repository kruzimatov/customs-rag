import { Search, TriangleAlert } from 'lucide-react'
import { useDeferredValue, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import { formatDate } from '@/shared/lib/format-date'
import { cn } from '@/shared/lib/utils'
import { Alert, AlertDescription, AlertTitle } from '@/shared/ui/alert'
import { Badge } from '@/shared/ui/badge'
import { Input } from '@/shared/ui/input'
import { Skeleton } from '@/shared/ui/skeleton'
import { usePreview, type PreviewChunk } from './api'
import { ActStatus, VersionStatus } from './badges'
import { ErrorText } from './ErrorText'
import { PublishButton } from './PublishButton'

const CHANGE_STYLE: Record<PreviewChunk['change'], string> = {
  added: 'border-l-emerald-500',
  changed: 'border-l-amber-500',
  same: 'border-l-transparent',
}

export function PreviewPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { versionId = '' } = useParams()
  const preview = usePreview(versionId)
  const [showAll, setShowAll] = useState(false)
  const [query, setQuery] = useState('')
  const deferred = useDeferredValue(query.trim().toLowerCase())

  if (preview.isPending) return <Skeleton className="h-64 w-full" />
  if (preview.isError) return <ErrorText error={preview.error} />

  const p = preview.data
  const count = (change: PreviewChunk['change']) => p.chunks.filter((c) => c.change === change).length
  const v = p.version
  const live = v.status === 'published' // the text in force: read it, there is nothing to compare
  const changed = showAll || live ? p.chunks : p.chunks.filter((c) => c.change !== 'same')
  const shown = deferred
    ? changed.filter((c) => `${c.path}\n${c.text}`.toLowerCase().includes(deferred))
    : changed

  return (
    <div className="grid gap-6">
      <header className="grid gap-2">
        <Link
          to={`/admin/documents/${v.lex_id}`}
          className="text-muted-foreground hover:text-foreground w-fit font-mono text-xs"
        >
          lex {v.lex_id}
        </Link>
        <h1 className="text-2xl leading-tight font-semibold tracking-tight">{p.title}</h1>
        <div className="text-muted-foreground flex flex-wrap items-center gap-2 text-sm">
          <VersionStatus status={v.status} />
          <ActStatus status={p.status} />
          <span>{t('admin.preview.title', { version: v.version })}</span>
          {p.entry_into_force && (
            <span>{t('admin.preview.entry', { date: formatDate(p.entry_into_force) })}</span>
          )}
        </div>
        {!live && (
          <p className="text-sm">
            {t('admin.preview.summary', {
              added: count('added'),
              changed: count('changed'),
              same: count('same'),
              removed: p.removed.length,
            })}
          </p>
        )}
      </header>

      {!live && p.warnings.length > 0 && (
        <Alert>
          <TriangleAlert aria-hidden />
          <AlertTitle>{t('admin.preview.warnings')}</AlertTitle>
          <AlertDescription>
            <ul className="list-disc pl-4">
              {p.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </AlertDescription>
        </Alert>
      )}

      {!live && p.chunks.length > 0 && (
        <div className="bg-background/95 sticky top-0 z-10 -mx-4 flex flex-wrap items-center gap-3 border-y px-4 py-3 backdrop-blur">
          <PublishButton
            versionId={v.id}
            label={t('admin.preview.publish')}
            title={t('admin.preview.publishTitle', { version: v.version })}
            text={t('admin.preview.publishText')}
            onDone={() => void navigate(`/admin/documents/${v.lex_id}`)}
          />
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={showAll}
              onChange={(e) => setShowAll(e.target.checked)}
              className="size-4"
            />
            {t('admin.preview.showAll')}
          </label>
        </div>
      )}

      {p.chunks.length > 0 && (
        <div className="relative max-w-md">
          <Search
            className="text-muted-foreground absolute top-1/2 left-3 size-4 -translate-y-1/2"
            aria-hidden
          />
          <Input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t('admin.preview.search')}
            aria-label={t('admin.preview.search')}
            className="pl-9"
          />
        </div>
      )}

      {p.chunks.length === 0 ? (
        <p className="text-muted-foreground text-sm">{t('admin.preview.noPunkts')}</p>
      ) : shown.length === 0 && deferred ? (
        <p className="text-muted-foreground text-sm">{t('admin.preview.noMatch')}</p>
      ) : (
        <ol className="grid gap-2">
          {shown.map((c) => (
            <li
              key={c.id}
              className={cn('rounded-lg border border-l-4 px-4 py-3', !live && CHANGE_STYLE[c.change])}
            >
              <div className="flex flex-wrap items-center gap-2 text-xs">
                {!live && (
                  <Badge variant={c.change === 'same' ? 'outline' : 'secondary'}>
                    {t(`admin.preview.change.${c.change}`)}
                  </Badge>
                )}
                <span className="text-muted-foreground font-mono break-all">{c.id}</span>
                {c.inferred && <Badge variant="outline">{t('admin.preview.inferred')}</Badge>}
              </div>
              <p className="text-muted-foreground mt-2 text-xs">{c.path}</p>
              <p className="mt-1 text-sm whitespace-pre-line">{c.text}</p>
            </li>
          ))}
        </ol>
      )}

      {p.removed.length > 0 && (
        <section className="grid gap-2">
          <h2 className="text-sm font-semibold">{t('admin.preview.removed')}</h2>
          <ul className="text-muted-foreground grid gap-1 font-mono text-xs">
            {p.removed.map((id) => (
              <li key={id} className="break-all line-through">
                {id}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}

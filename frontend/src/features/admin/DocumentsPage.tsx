import { EyeOff, Search } from 'lucide-react'
import { useDeferredValue, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { formatDateTime } from '@/shared/lib/format-date'
import { Input } from '@/shared/ui/input'
import { Skeleton } from '@/shared/ui/skeleton'
import { AddDocumentDialog } from './AddDocumentDialog'
import { useDocuments } from './api'
import { ActStatus } from './badges'
import { ErrorText } from './ErrorText'

export function DocumentsPage() {
  const { t } = useTranslation()
  const documents = useDocuments()
  const [query, setQuery] = useState('')
  const deferred = useDeferredValue(query.trim().toLowerCase())
  const shown = useMemo(
    () =>
      (documents.data ?? []).filter(
        (d) => !deferred || d.lex_id.includes(deferred) || d.title.toLowerCase().includes(deferred),
      ),
    [documents.data, deferred],
  )

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative min-w-56 flex-1">
          <Search
            className="text-muted-foreground absolute top-1/2 left-3 size-4 -translate-y-1/2"
            aria-hidden
          />
          <Input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t('admin.documents.search')}
            aria-label={t('admin.documents.search')}
            className="pl-9"
          />
        </div>
        <AddDocumentDialog />
      </div>

      {documents.isError && <ErrorText error={documents.error} />}
      {documents.isPending ? (
        <div className="grid gap-2" aria-busy="true">
          {Array.from({ length: 6 }, (_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : (
        <>
          <p className="text-muted-foreground text-sm" aria-live="polite">
            {t('admin.documents.count', { count: shown.length })}
          </p>
          {shown.length === 0 ? (
            <p className="text-muted-foreground py-10 text-center text-sm">{t('admin.documents.empty')}</p>
          ) : (
            <ul className="divide-y rounded-lg border">
              {shown.map((d) => (
                <li key={d.lex_id}>
                  <Link
                    to={`/admin/documents/${d.lex_id}`}
                    className="hover:bg-muted/60 focus-visible:ring-ring/50 flex flex-col gap-1.5 px-4 py-3 outline-none focus-visible:ring-2 sm:flex-row sm:items-center sm:gap-4"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="line-clamp-2 text-sm font-medium">{d.title}</span>
                      <span className="text-muted-foreground mt-0.5 block font-mono text-xs">
                        lex {d.lex_id}
                      </span>
                    </span>
                    <span className="text-muted-foreground flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
                      {!d.searchable && (
                        <span className="inline-flex items-center gap-1">
                          <EyeOff className="size-3.5" aria-hidden />
                          {t('admin.documents.hidden')}
                        </span>
                      )}
                      <ActStatus status={d.status} />
                      <span>
                        {t('admin.documents.punkts')}: {d.chunk_count}
                      </span>
                      {d.version !== null && (
                        <span>
                          {t('admin.documents.version')} {d.version}
                        </span>
                      )}
                      {d.updated_at && <span>{formatDateTime(d.updated_at)}</span>}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  )
}

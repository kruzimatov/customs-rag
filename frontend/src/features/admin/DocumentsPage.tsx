import { ArrowDown, ArrowUp, EyeOff, Search } from 'lucide-react'
import { useDeferredValue, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { formatDateTime } from '@/shared/lib/format-date'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { Skeleton } from '@/shared/ui/skeleton'
import { AddDocumentDialog } from './AddDocumentDialog'
import { type DocumentRow, useDocuments } from './api'
import { ActStatus } from './badges'
import { ErrorText } from './ErrorText'
import { PageHeader } from './PageHeader'

type SortKey = 'title' | 'chunk_count' | 'updated_at'
const PAGE = 50
const select =
  'border-input focus-visible:ring-ring/50 dark:bg-input/30 h-8 rounded-lg border bg-transparent px-2 text-sm outline-none focus-visible:ring-3'

const compare = (key: SortKey) => (a: DocumentRow, b: DocumentRow) =>
  key === 'title'
    ? a.title.localeCompare(b.title, 'ru')
    : key === 'chunk_count'
      ? a.chunk_count - b.chunk_count
      : (a.updated_at ?? '').localeCompare(b.updated_at ?? '')

export function DocumentsPage() {
  const { t } = useTranslation()
  const documents = useDocuments()
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('all')
  const [visibility, setVisibility] = useState('all')
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: 'title', desc: false })
  const [limit, setLimit] = useState(PAGE)
  const deferred = useDeferredValue(query.trim().toLowerCase())

  const shown = useMemo(() => {
    const rows = (documents.data ?? []).filter(
      (d) =>
        (!deferred || d.lex_id.includes(deferred) || d.title.toLowerCase().includes(deferred)) &&
        (status === 'all' || d.status === status) &&
        (visibility === 'all' || d.searchable === (visibility === 'visible')),
    )
    const sorted = rows.toSorted(compare(sort.key))
    return sort.desc ? sorted.toReversed() : sorted
  }, [documents.data, deferred, status, visibility, sort])

  const header = (key: SortKey, label: string, className = '') => (
    <th
      scope="col"
      className={`px-4 py-2.5 font-medium ${className}`}
      aria-sort={sort.key === key ? (sort.desc ? 'descending' : 'ascending') : undefined}
    >
      <button
        type="button"
        onClick={() => setSort({ key, desc: sort.key === key ? !sort.desc : key !== 'title' })}
        className="hover:text-foreground focus-visible:ring-ring/50 inline-flex items-center gap-1 rounded outline-none focus-visible:ring-2"
        aria-label={t('admin.documents.sortBy', { column: label })}
      >
        {label}
        {sort.key === key &&
          (sort.desc ? (
            <ArrowDown className="size-3" aria-hidden />
          ) : (
            <ArrowUp className="size-3" aria-hidden />
          ))}
      </button>
    </th>
  )

  return (
    <>
      <PageHeader
        title={t('admin.pages.documents.title')}
        text={t('admin.pages.documents.text')}
        actions={<AddDocumentDialog />}
      />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative min-w-56 flex-1">
          <Search
            className="text-muted-foreground absolute top-1/2 left-3 size-4 -translate-y-1/2"
            aria-hidden
          />
          <Input
            type="search"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setLimit(PAGE)
            }}
            placeholder={t('admin.documents.search')}
            aria-label={t('admin.documents.search')}
            className="pl-9"
          />
        </div>
        <select
          className={select}
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          aria-label={t('admin.documents.status')}
        >
          <option value="all">
            {t('admin.documents.status')}: {t('admin.documents.all')}
          </option>
          <option value="in_force">{t('admin.status.in_force')}</option>
          <option value="repealed">{t('admin.status.repealed')}</option>
        </select>
        <select
          className={select}
          value={visibility}
          onChange={(e) => setVisibility(e.target.value)}
          aria-label={t('admin.documents.visibility')}
        >
          <option value="all">
            {t('admin.documents.visibility')}: {t('admin.documents.all')}
          </option>
          <option value="visible">{t('admin.documents.visible')}</option>
          <option value="hidden">{t('admin.documents.hiddenShort')}</option>
        </select>
      </div>

      {documents.isError && <ErrorText error={documents.error} />}
      {documents.isPending ? (
        <div className="grid gap-2" aria-busy="true">
          {Array.from({ length: 8 }, (_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      ) : (
        <>
          <p className="text-muted-foreground mb-2 text-sm" aria-live="polite">
            {t('admin.documents.count', { count: shown.length })}
          </p>
          {shown.length === 0 ? (
            <p className="text-muted-foreground py-10 text-center text-sm">{t('admin.documents.empty')}</p>
          ) : (
            <div className="overflow-x-auto rounded-lg border">
              <table className="w-full min-w-[720px] text-sm">
                <thead className="text-muted-foreground bg-muted/40 text-left text-xs">
                  <tr className="border-b">
                    {header('title', t('admin.documents.title'))}
                    <th scope="col" className="px-4 py-2.5 font-medium">
                      {t('admin.documents.status')}
                    </th>
                    {header('chunk_count', t('admin.documents.punkts'), 'text-right')}
                    <th scope="col" className="px-4 py-2.5 text-right font-medium">
                      {t('admin.documents.version')}
                    </th>
                    {header('updated_at', t('admin.documents.updated'))}
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {shown.slice(0, limit).map((d) => (
                    <tr key={d.lex_id} className="hover:bg-muted/40 relative cursor-pointer">
                      <td className="max-w-md px-4 py-2.5">
                        <Link
                          to={`/admin/documents/${d.lex_id}`}
                          className="focus-visible:ring-ring/50 line-clamp-2 rounded font-medium underline-offset-4 outline-none after:absolute after:inset-0 hover:underline focus-visible:ring-2"
                        >
                          {d.title}
                        </Link>
                        <span className="text-muted-foreground mt-0.5 flex items-center gap-2 font-mono text-xs">
                          lex {d.lex_id}
                          {!d.searchable && (
                            <span className="inline-flex items-center gap-1 font-sans">
                              <EyeOff className="size-3.5" aria-hidden />
                              {t('admin.documents.hidden')}
                            </span>
                          )}
                        </span>
                      </td>
                      <td className="px-4 py-2.5">
                        <ActStatus status={d.status} />
                      </td>
                      <td className="px-4 py-2.5 text-right tabular-nums">{d.chunk_count}</td>
                      <td className="px-4 py-2.5 text-right tabular-nums">{d.version ?? '–'}</td>
                      <td className="text-muted-foreground px-4 py-2.5 whitespace-nowrap">
                        {d.updated_at ? formatDateTime(d.updated_at) : '–'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {shown.length > limit && (
            <Button variant="outline" className="mt-3 w-full" onClick={() => setLimit(limit + PAGE)}>
              {t('admin.documents.more')}
            </Button>
          )}
        </>
      )}
    </>
  )
}

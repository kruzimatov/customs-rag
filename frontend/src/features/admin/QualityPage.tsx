import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { lawPath, shortPath } from '@/features/chat/law-path'
import { formatDateTime } from '@/shared/lib/format-date'
import { cn } from '@/shared/lib/utils'
import { Badge } from '@/shared/ui/badge'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/shared/ui/dialog'
import { Skeleton } from '@/shared/ui/skeleton'
import { type FeedbackKind, type FeedbackRow, useFeedback } from './api'
import { ErrorText } from './ErrorText'
import { PageHeader } from './PageHeader'

const KINDS: FeedbackKind[] = ['all', 'down', 'unanswered']

/** "... суммы. [lex-1/p-5, lex-1/p-6]" -> "... суммы. [1, 2]": the numbers of the sources listed below. */
function numbered(text: string, citations: FeedbackRow['citations']): string {
  const at = new Map(citations.map((c, i) => [c.id, i + 1]))
  return text.replace(
    /\s*\[(lex-[^\]]+)\]/g,
    (_, ids: string) =>
      ` [${ids
        .split(/,\s*/)
        .map((id) => at.get(id) ?? '?')
        .join(', ')}]`,
  )
}

function Badges({ row }: { row: FeedbackRow }) {
  const { t } = useTranslation()
  return (
    <>
      {row.feedback === 'down' && <Badge variant="destructive">{t('admin.quality.badge.down')}</Badge>}
      {row.feedback === 'up' && <Badge variant="secondary">{t('admin.quality.badge.up')}</Badge>}
      {row.status === 'not_found' && <Badge variant="outline">{t('admin.quality.badge.not_found')}</Badge>}
      {row.status === 'clarification_needed' && (
        <Badge variant="outline">{t('admin.quality.badge.clarification_needed')}</Badge>
      )}
    </>
  )
}

/** The whole exchange: question, answer, the user's comment and every source the answer cited. */
function Exchange({ row }: { row: FeedbackRow }) {
  const { t } = useTranslation()
  return (
    <Dialog>
      <DialogTrigger className="hover:bg-muted/60 focus-visible:ring-ring/50 grid w-full gap-1.5 px-4 py-3 text-left outline-none focus-visible:ring-2">
        <span className="flex flex-wrap items-center gap-2 text-xs">
          <Badges row={row} />
          <span className="text-muted-foreground ml-auto">{formatDateTime(row.created_at)}</span>
        </span>
        <span className="line-clamp-2 text-sm font-medium">{row.question ?? row.answer}</span>
        {row.comment && (
          <span className="text-muted-foreground line-clamp-1 text-sm italic">«{row.comment}»</span>
        )}
        <span className="text-muted-foreground text-xs">{row.user_email}</span>
      </DialogTrigger>
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle className="leading-snug">{row.question ?? t('admin.quality.answer')}</DialogTitle>
          <DialogDescription>
            {row.user_email} · {formatDateTime(row.created_at)}
          </DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap gap-2">
          <Badges row={row} />
        </div>
        {row.comment && (
          <section className="grid gap-1">
            <h3 className="text-muted-foreground text-xs font-medium">{t('admin.quality.comment')}</h3>
            <p className="border-l-2 pl-3 text-sm italic">{row.comment}</p>
          </section>
        )}
        <section className="grid gap-1">
          <h3 className="text-muted-foreground text-xs font-medium">{t('admin.quality.answer')}</h3>
          <p className="text-sm whitespace-pre-line">{numbered(row.answer, row.citations)}</p>
        </section>
        <section className="grid gap-2">
          <h3 className="text-muted-foreground text-xs font-medium">{t('admin.quality.sources')}</h3>
          {row.citations.length === 0 ? (
            <p className="text-muted-foreground text-sm">{t('admin.quality.noSources')}</p>
          ) : (
            <ol className="grid gap-2">
              {row.citations.map((c, i) => {
                const path = lawPath(c)
                return (
                  <li key={c.id} className="rounded-lg border p-3">
                    <details>
                      <summary className="cursor-pointer text-sm">
                        <span className="text-muted-foreground mr-1.5 tabular-nums">{i + 1}.</span>
                        <span className="font-medium">{shortPath(path.levels) || c.path}</span>
                        <span className="text-muted-foreground block pl-5 text-xs">{path.title}</span>
                      </summary>
                      <p className="text-muted-foreground mt-2 text-sm whitespace-pre-line">{c.text}</p>
                    </details>
                  </li>
                )
              })}
            </ol>
          )}
        </section>
      </DialogContent>
    </Dialog>
  )
}

export function QualityPage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const kind = KINDS.find((k) => k === params.get('kind')) ?? 'all'
  const feedback = useFeedback(kind)

  return (
    <>
      <PageHeader title={t('admin.quality.title')} text={t('admin.quality.text')} />
      <fieldset className="mb-4 flex gap-1 border-b">
        <legend className="sr-only">{t('admin.quality.title')}</legend>
        {KINDS.map((k) => (
          <button
            key={k}
            type="button"
            aria-pressed={kind === k}
            onClick={() => setParams(k === 'all' ? {} : { kind: k }, { replace: true })}
            className={cn(
              'focus-visible:ring-ring/50 -mb-px min-h-10 border-b-2 px-3 text-sm outline-none focus-visible:ring-2',
              kind === k
                ? 'border-foreground font-medium'
                : 'text-muted-foreground hover:text-foreground border-transparent',
            )}
          >
            {t(`admin.quality.tabs.${k}`)}
          </button>
        ))}
      </fieldset>
      {feedback.isPending ? (
        <Skeleton className="h-48 w-full" />
      ) : feedback.isError ? (
        <ErrorText error={feedback.error} />
      ) : feedback.data.length === 0 ? (
        <p className="text-muted-foreground py-10 text-center text-sm">{t('admin.quality.empty')}</p>
      ) : (
        <ul className="divide-y overflow-hidden rounded-lg border">
          {feedback.data.map((row) => (
            <li key={row.message_id}>
              <Exchange row={row} />
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

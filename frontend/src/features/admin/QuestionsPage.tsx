import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { toast } from 'sonner'
import { formatDateTime } from '@/shared/lib/format-date'
import { cn } from '@/shared/lib/utils'
import { Badge } from '@/shared/ui/badge'
import { Button } from '@/shared/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/shared/ui/dialog'
import { Skeleton } from '@/shared/ui/skeleton'
import { type QuestionKind, type QuestionRow, useQuestion, useQuestions, useRevealAsker } from './api'
import { errorText } from './error-text'
import { ErrorText } from './ErrorText'
import { PageHeader } from './PageHeader'
import { numbered } from './numbered'
import { SourceList } from './sources'

const KINDS: QuestionKind[] = ['all', 'slow', 'not_found', 'down']
const STATUSES = ['answered', 'not_found', 'clarification_needed'] as const
const STEPS = [
  'rewrite',
  'retrieve',
  'decide',
  'generate',
  'verify',
  'respond',
  'clarify',
  'not_found',
] as const
const known = <T extends string>(list: readonly T[], value: string | null): T | undefined =>
  list.find((x) => x === value)
const seconds = (ms: number | null) => (ms === null ? '–' : `${(ms / 1000).toFixed(1)} с`)

function Status({ row }: { row: QuestionRow }) {
  const { t } = useTranslation()
  return (
    <span className="flex flex-wrap gap-1">
      <Badge variant={row.status === 'answered' ? 'secondary' : 'outline'}>
        {t(`admin.questions.status.${known(STATUSES, row.status) ?? 'answered'}`)}
      </Badge>
      {row.feedback === 'down' && <Badge variant="destructive">{t('admin.quality.badge.down')}</Badge>}
      {row.feedback === 'up' && <Badge variant="secondary">{t('admin.quality.badge.up')}</Badge>}
    </span>
  )
}

/** One question: where the time went, what search found, the answer, and an audited way to see who asked. */
function Detail({ messageId, onClose }: { messageId: string | null; onClose: () => void }) {
  const { t } = useTranslation()
  const q = useQuestion(messageId)
  const reveal = useRevealAsker()
  const [email, setEmail] = useState<string | null>(null)
  const d = q.data
  const longest = Math.max(1, ...(d?.steps.map((s) => s.ms) ?? []))
  return (
    <Dialog
      open={messageId !== null}
      onOpenChange={(open) => {
        if (!open) {
          setEmail(null)
          onClose()
        }
      }}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-2xl">
        {!d ? (
          q.isError ? (
            <ErrorText error={q.error} />
          ) : (
            <Skeleton className="h-48 w-full" />
          )
        ) : (
          <>
            <DialogHeader>
              <DialogTitle className="leading-snug">{d.question ?? t('admin.quality.answer')}</DialogTitle>
              <DialogDescription>
                {email ?? d.user_ref} · {formatDateTime(d.created_at)} · {seconds(d.total_ms)}
              </DialogDescription>
            </DialogHeader>
            <div className="flex flex-wrap items-center gap-2">
              <Status row={d} />
              {email === null && (
                <Button
                  variant="outline"
                  size="sm"
                  className="ml-auto"
                  disabled={reveal.isPending}
                  onClick={() =>
                    reveal.mutate(d.message_id, {
                      onSuccess: (r) => setEmail(r.email),
                      onError: (error) => toast.error(errorText(error, t)),
                    })
                  }
                >
                  {t('admin.questions.reveal')}
                </Button>
              )}
            </div>
            {email === null && (
              <p className="text-muted-foreground text-xs">{t('admin.questions.revealNote')}</p>
            )}

            <section className="grid gap-2">
              <h3 className="text-muted-foreground text-xs font-medium">{t('admin.questions.steps')}</h3>
              {d.steps.length === 0 ? (
                <p className="text-muted-foreground text-sm">{t('admin.questions.noTrace')}</p>
              ) : (
                <ul className="grid gap-1.5" aria-label={t('admin.questions.steps')}>
                  {d.steps
                    .map((s, i) => ({ ...s, key: `${s.step}${i}` }))
                    .map((s) => (
                      <li key={s.key} className="grid grid-cols-[7rem_1fr_4rem] items-center gap-2 text-sm">
                        <span>
                          {known(STEPS, s.step) ? t(`admin.questions.step.${known(STEPS, s.step)!}`) : s.step}
                        </span>
                        <span className="bg-muted relative h-3 overflow-hidden rounded">
                          <span
                            className="bg-primary/70 absolute inset-y-0 left-0 rounded-r"
                            style={{ width: `${(s.ms / longest) * 100}%` }}
                          />
                        </span>
                        <span className="text-right tabular-nums">{seconds(s.ms)}</span>
                      </li>
                    ))}
                </ul>
              )}
            </section>

            {d.steps.length > 0 && (
              <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-4">
                {(
                  [
                    ['candidates', d.candidates],
                    ['shown', d.shown.length],
                    ['selected', d.selected.length],
                    ['cited', d.citations.length],
                  ] as const
                ).map(([k, v]) => (
                  <div key={k}>
                    <dt className="text-muted-foreground text-xs">{t(`admin.questions.counts.${k}`)}</dt>
                    <dd className="font-semibold tabular-nums">{v}</dd>
                  </div>
                ))}
              </dl>
            )}
            {Object.keys(d.models).length > 0 && (
              <p className="text-muted-foreground text-xs">
                {t('admin.questions.models')}: {d.models.answer} · {d.models.embed}
                {d.search_question && (
                  <>
                    <br />
                    {t('admin.questions.searched')}: «{d.search_question}»
                  </>
                )}
              </p>
            )}

            <section className="grid gap-1">
              <h3 className="text-muted-foreground text-xs font-medium">{t('admin.quality.answer')}</h3>
              <p className="text-sm whitespace-pre-line">{numbered(d.answer, d.citations)}</p>
            </section>
            <section className="grid gap-2">
              <h3 className="text-muted-foreground text-xs font-medium">{t('admin.quality.sources')}</h3>
              <SourceList citations={d.citations} />
            </section>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}

export function QuestionsPage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const kind = KINDS.find((k) => k === params.get('kind')) ?? 'all'
  const questions = useQuestions(kind)
  const [open, setOpen] = useState<string | null>(null)
  const cell = 'px-4 py-2.5 align-top'
  const head = 'px-4 py-2.5 text-left font-medium'

  return (
    <>
      <PageHeader title={t('admin.questions.title')} text={t('admin.questions.text')} />
      <fieldset className="mb-4 flex gap-1 overflow-x-auto border-b">
        <legend className="sr-only">{t('admin.questions.title')}</legend>
        {KINDS.map((k) => (
          <button
            key={k}
            type="button"
            aria-pressed={kind === k}
            onClick={() => setParams(k === 'all' ? {} : { kind: k }, { replace: true })}
            className={cn(
              'focus-visible:ring-ring/50 -mb-px min-h-10 border-b-2 px-3 text-sm whitespace-nowrap outline-none focus-visible:ring-2',
              kind === k
                ? 'border-foreground font-medium'
                : 'text-muted-foreground hover:text-foreground border-transparent',
            )}
          >
            {t(`admin.questions.tabs.${k}`)}
          </button>
        ))}
      </fieldset>
      {questions.isPending ? (
        <Skeleton className="h-48 w-full" />
      ) : questions.isError ? (
        <ErrorText error={questions.error} />
      ) : questions.data.length === 0 ? (
        <p className="text-muted-foreground py-10 text-center text-sm">{t('admin.questions.empty')}</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="text-muted-foreground bg-muted/40 text-xs">
              <tr className="border-b">
                <th scope="col" className={head}>
                  {t('admin.questions.question')}
                </th>
                <th scope="col" className={head}>
                  {t('admin.questions.result')}
                </th>
                <th scope="col" className={cn(head, 'text-right')}>
                  {t('admin.questions.time')}
                </th>
                <th scope="col" className={head}>
                  {t('admin.questions.model')}
                </th>
                <th scope="col" className={head}>
                  {t('admin.questions.asker')}
                </th>
                <th scope="col" className={head}>
                  {t('admin.questions.when')}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {questions.data.map((r) => (
                <tr key={r.message_id} className="hover:bg-muted/40">
                  <td className={cn(cell, 'max-w-sm')}>
                    <button
                      type="button"
                      onClick={() => setOpen(r.message_id)}
                      className="focus-visible:ring-ring/50 line-clamp-2 rounded text-left font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-2"
                    >
                      {r.question ?? '–'}
                    </button>
                  </td>
                  <td className={cell}>
                    <Status row={r} />
                  </td>
                  <td className={cn(cell, 'text-right tabular-nums')}>{seconds(r.total_ms)}</td>
                  <td className={cn(cell, 'text-muted-foreground')}>{r.answer_model ?? '–'}</td>
                  <td className={cn(cell, 'font-mono text-xs')}>{r.user_ref}</td>
                  <td className={cn(cell, 'text-muted-foreground whitespace-nowrap')}>
                    {formatDateTime(r.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Detail messageId={open} onClose={() => setOpen(null)} />
    </>
  )
}

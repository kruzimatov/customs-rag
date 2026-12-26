import { useTranslation } from 'react-i18next'
import { formatDateTime } from '@/shared/lib/format-date'
import { Badge } from '@/shared/ui/badge'
import { Skeleton } from '@/shared/ui/skeleton'
import { useFeedback } from './api'
import { ErrorText } from './ErrorText'

export function FeedbackPage() {
  const { t } = useTranslation()
  const feedback = useFeedback()

  if (feedback.isPending) return <Skeleton className="h-48 w-full" />
  if (feedback.isError) return <ErrorText error={feedback.error} />
  if (feedback.data.length === 0)
    return <p className="text-muted-foreground py-10 text-center text-sm">{t('admin.feedback.empty')}</p>

  return (
    <ul className="grid gap-3">
      {feedback.data.map((f) => (
        <li key={f.message_id} className="grid gap-2 rounded-lg border p-4">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            {f.feedback === 'down' && <Badge variant="destructive">{t('admin.feedback.down')}</Badge>}
            {f.status === 'not_found' && <Badge variant="outline">{t('admin.feedback.notFound')}</Badge>}
            <span className="text-muted-foreground ml-auto">{formatDateTime(f.created_at)}</span>
          </div>
          {f.question && (
            <p className="text-sm">
              <span className="text-muted-foreground">{t('admin.feedback.question')}: </span>
              {f.question}
            </p>
          )}
          <p className="text-muted-foreground line-clamp-3 text-sm">
            {t('admin.feedback.answer')}: {f.answer}
          </p>
          {f.comment && <p className="border-l-2 pl-3 text-sm italic">{f.comment}</p>}
        </li>
      ))}
    </ul>
  )
}

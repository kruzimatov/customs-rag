import { useTranslation } from 'react-i18next'
import { lawPath, shortPath } from '@/features/chat/law-path'
import type { FeedbackRow } from './api'

/** The cited пункты, numbered as in the answer text, each opening to its full text. */
export function SourceList({ citations }: { citations: FeedbackRow['citations'] }) {
  const { t } = useTranslation()
  if (citations.length === 0)
    return <p className="text-muted-foreground text-sm">{t('admin.quality.noSources')}</p>
  return (
    <ol className="grid gap-2">
      {citations.map((c, i) => {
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
  )
}

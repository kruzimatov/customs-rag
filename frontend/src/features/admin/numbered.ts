import type { FeedbackRow } from './api'

/** "... суммы. [lex-1/p-5, lex-1/p-6]" -> "... суммы. [1, 2]": the numbers of the sources listed below. */
export function numbered(text: string, citations: FeedbackRow['citations']): string {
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

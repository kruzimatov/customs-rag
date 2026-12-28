import type { TFunction } from 'i18next'
import { isApiError } from '@/shared/api'

/** invalid_document carries the server's specific reason (e.g. no Russian text on lex.uz); other codes are generic. */
export function errorText(error: unknown, t: TFunction): string {
  if (isApiError(error, 'invalid_document')) return error.message
  return t(`errors.${isApiError(error) ? error.code : 'backend_error'}`)
}

import { i18n } from '@/shared/i18n'

/** "2016-04-22" -> "22.04.2016" in the interface language; the date has no time zone, so format it as UTC. */
export function formatDate(isoDate: string): string {
  return new Intl.DateTimeFormat(i18n.language, { timeZone: 'UTC' }).format(new Date(isoDate))
}

/** A moment (ISO date-time) as date and time in the interface language and the viewer's time zone. */
export function formatDateTime(iso: string): string {
  return new Intl.DateTimeFormat(i18n.language, { dateStyle: 'short', timeStyle: 'short' }).format(
    new Date(iso),
  )
}

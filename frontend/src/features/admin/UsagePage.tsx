import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { formatDate } from '@/shared/lib/format-date'
import { Skeleton } from '@/shared/ui/skeleton'
import { useUsage } from './api'
import { ErrorText } from './ErrorText'
import { PageHeader } from './PageHeader'

const usd = (value: number) => `$${value.toFixed(value < 1 ? 4 : 2)}`

function UsageBody() {
  const { t } = useTranslation()
  const usage = useUsage()
  // the server counts days in Asia/Tashkent (DAY_TIMEZONE); sv-SE formats as YYYY-MM-DD
  const [todayIso] = useState(() => new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Tashkent' }))

  if (usage.isPending) return <Skeleton className="h-48 w-full" />
  if (usage.isError) return <ErrorText error={usage.error} />

  const { days, limit_usd: limit } = usage.data
  const today = days.find((d) => d.day === todayIso)?.cost_usd ?? 0

  return (
    <div className="grid gap-6">
      <section className="rounded-lg border p-4">
        <p className="text-muted-foreground text-sm">{t('admin.usage.today')}</p>
        <p className="mt-1 text-2xl font-semibold tabular-nums">{usd(today)}</p>
        {limit ? (
          <>
            <p className="text-muted-foreground mt-1 text-sm">
              {t('admin.usage.limit', { limit: limit.toFixed(2) })}
            </p>
            <meter
              className="mt-3 h-2 w-full"
              aria-label={t('admin.usage.today')}
              min={0}
              max={limit}
              high={limit * 0.8}
              optimum={0}
              value={today}
            />
          </>
        ) : (
          <p className="text-muted-foreground mt-1 text-sm">{t('admin.usage.noLimit')}</p>
        )}
        <p className="text-muted-foreground mt-3 text-xs">{t('admin.usage.note')}</p>
      </section>

      {days.length === 0 ? (
        <p className="text-muted-foreground text-center text-sm">{t('admin.usage.empty')}</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full text-sm">
            <thead className="text-muted-foreground text-left text-xs">
              <tr className="border-b">
                <th scope="col" className="px-4 py-2 font-medium">
                  {t('admin.usage.day')}
                </th>
                <th scope="col" className="px-4 py-2 text-right font-medium">
                  {t('admin.usage.questions')}
                </th>
                <th scope="col" className="px-4 py-2 text-right font-medium">
                  {t('admin.usage.cost')}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y tabular-nums">
              {days.map((d) => (
                <tr key={d.day}>
                  <td className="px-4 py-2">{formatDate(d.day)}</td>
                  <td className="px-4 py-2 text-right">{d.questions}</td>
                  <td className="px-4 py-2 text-right">{usd(d.cost_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

export function UsagePage() {
  const { t } = useTranslation()
  return (
    <>
      <PageHeader title={t('admin.pages.usage.title')} text={t('admin.pages.usage.text')} />
      <UsageBody />
    </>
  )
}

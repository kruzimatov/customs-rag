import { ArrowLeft } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { cn } from '@/shared/lib/utils'

const TABS = ['documents', 'jobs', 'usage', 'feedback'] as const

export function AdminLayout() {
  const { t } = useTranslation()
  const inVersion = useLocation().pathname.startsWith('/admin/versions/') // a version belongs to Documents
  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto w-full max-w-5xl px-4 py-6 sm:py-8">
        <Link
          to="/"
          className="text-muted-foreground hover:text-foreground inline-flex min-h-9 items-center gap-1.5 text-sm"
        >
          <ArrowLeft className="size-4" aria-hidden />
          {t('admin.back')}
        </Link>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">{t('admin.title')}</h1>
        <nav aria-label={t('admin.title')} className="-mx-1 mt-4 flex gap-1 overflow-x-auto border-b px-1">
          {TABS.map((tab) => (
            <NavLink
              key={tab}
              to={`/admin/${tab}`}
              className={({ isActive: exact }) => {
                const isActive = exact || (tab === 'documents' && inVersion)
                return cn(
                  'focus-visible:ring-ring/50 -mb-px inline-flex min-h-11 items-center border-b-2 px-3 text-sm whitespace-nowrap outline-none focus-visible:ring-2',
                  isActive
                    ? 'border-foreground text-foreground font-medium'
                    : 'text-muted-foreground hover:text-foreground border-transparent',
                )
              }}
            >
              {t(`admin.tabs.${tab}`)}
            </NavLink>
          ))}
        </nav>
        <div className="pt-6">
          <Outlet />
        </div>
      </div>
    </div>
  )
}

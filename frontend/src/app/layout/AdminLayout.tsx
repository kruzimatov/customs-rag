import {
  FileText,
  Gauge,
  History,
  LayoutDashboard,
  ListChecks,
  Menu,
  MessageSquare,
  MessageSquareWarning,
  ScrollText,
  Settings,
  Users,
  Wallet,
} from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { useUser } from '@/features/auth'
import { cn } from '@/shared/lib/utils'
import { ThemeToggle } from '@/shared/theme/ThemeToggle'
import { Brand } from '@/shared/ui/brand'
import { Button } from '@/shared/ui/button'
import { Sheet, SheetContent, SheetTitle } from '@/shared/ui/sheet'
import { TooltipProvider } from '@/shared/ui/tooltip'
import { UserAvatar } from './UserAvatar'

const SECTIONS = [
  ['overview', LayoutDashboard],
  ['documents', FileText],
  ['quality', MessageSquareWarning],
  ['questions', ScrollText],
  ['users', Users],
  ['jobs', ListChecks],
  ['audit', History],
  ['usage', Wallet],
  ['project', Gauge],
] as const

const item =
  'hover:bg-muted focus-visible:ring-ring/50 flex min-h-10 items-center gap-2.5 rounded-lg px-2.5 text-sm transition-colors outline-none focus-visible:ring-2'

function AdminNav({ onNavigate }: { onNavigate?: () => void }) {
  const { t } = useTranslation()
  const me = useUser()
  const inVersion = useLocation().pathname.startsWith('/admin/versions/') // a version belongs to Documents
  return (
    <div className="flex h-full flex-col gap-4 p-3">
      <div className="grid gap-1">
        <Brand to="/admin" />
        <span className="text-muted-foreground px-1 text-xs font-medium">{t('admin.title')}</span>
      </div>
      <nav aria-label={t('admin.nav.label')} className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1">
        <ul className="grid gap-0.5">
          {SECTIONS.map(([section, Icon]) => (
            <li key={section}>
              <NavLink
                to={`/admin/${section}`}
                onClick={onNavigate}
                className={({ isActive }) =>
                  cn(
                    item,
                    (isActive || (section === 'documents' && inVersion)) &&
                      'bg-muted text-foreground font-medium',
                  )
                }
              >
                <Icon aria-hidden className="text-muted-foreground size-4" />
                {t(`admin.nav.${section}`)}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <Link to="/" onClick={onNavigate} className={cn(item, 'border')}>
        <MessageSquare aria-hidden className="text-muted-foreground size-4" />
        {t('admin.openChat')}
      </Link>
      <div className="flex items-center gap-1">
        <Link to="/settings" onClick={onNavigate} className={cn(item, 'min-w-0 flex-1')}>
          <UserAvatar />
          <span className="min-w-0 flex-1 leading-tight">
            <span className="block truncate">{me.name ?? me.email}</span>
            {me.name && <span className="text-muted-foreground block truncate text-xs">{me.email}</span>}
            <span className="sr-only">, {t('nav.settings')}</span>
          </span>
          <Settings aria-hidden className="text-muted-foreground size-4" />
        </Link>
        <ThemeToggle />
      </div>
    </div>
  )
}

/** The admin panel: its own app shell, no chat history. Admins reach the chat through "Open chat". */
export function AdminLayout() {
  const { t } = useTranslation()
  const [menuOpen, setMenuOpen] = useState(false)
  return (
    <TooltipProvider delayDuration={300}>
      <div className="bg-background flex h-dvh overflow-hidden">
        <a
          href="#main"
          className="bg-primary text-primary-foreground sr-only z-50 rounded-md px-3 py-2 focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
        >
          {t('app.skipToContent')}
        </a>
        <aside className="bg-sidebar nav:block hidden w-60 shrink-0 border-r">
          <AdminNav />
        </aside>
        <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
          <SheetContent side="left" className="bg-sidebar w-72 p-0">
            <SheetTitle className="sr-only">{t('admin.nav.label')}</SheetTitle>
            <AdminNav onNavigate={() => setMenuOpen(false)} />
          </SheetContent>
        </Sheet>
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="nav:hidden flex h-14 shrink-0 items-center gap-2 border-b px-3">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setMenuOpen(true)}
              aria-label={t('nav.openMenu')}
            >
              <Menu aria-hidden />
            </Button>
            <Brand to="/admin" />
          </header>
          <main id="main" tabIndex={-1} className="min-h-0 flex-1 overflow-y-auto outline-none">
            <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
              <Outlet />
            </div>
          </main>
        </div>
      </div>
    </TooltipProvider>
  )
}

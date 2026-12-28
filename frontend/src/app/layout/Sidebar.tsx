import { MessageSquarePlus, PanelLeftClose, Settings, ShieldCheck } from 'lucide-react'
import type { Ref } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink } from 'react-router'
import { useUser } from '@/features/auth'
import { ConversationList } from '@/features/history'
import { legalPath } from '@/features/legal'
import { cn } from '@/shared/lib/utils'
import { Brand } from '@/shared/ui/brand'
import { ThemeToggle } from '@/shared/theme/ThemeToggle'
import { Button } from '@/shared/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'
import { PanelButton } from './PanelButton'
import { UserAvatar } from './UserAvatar'

/** Admins only: the admin panel is a separate app, so the chat shows just this way in. */
function ConsoleLink({ onNavigate }: { onNavigate?: () => void }) {
  const { t } = useTranslation()
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button asChild variant="ghost" size="icon" className="text-muted-foreground shrink-0">
          <Link to="/admin" onClick={onNavigate} aria-label={t('nav.admin')}>
            <ShieldCheck aria-hidden />
          </Link>
        </Button>
      </TooltipTrigger>
      <TooltipContent>{t('nav.admin')}</TooltipContent>
    </Tooltip>
  )
}

type Props = {
  onNavigate?: () => void
  /** Desktop only: the mobile drawer closes with its own button. */
  onCollapse?: () => void
  collapseRef?: Ref<HTMLButtonElement>
}

export function Sidebar({ onNavigate, onCollapse, collapseRef }: Props) {
  const { t } = useTranslation()
  const me = useUser()
  return (
    <div className="flex h-full flex-col gap-4 p-3">
      <div className="flex items-center justify-between gap-1">
        <Brand />
        {onCollapse && (
          <PanelButton
            ref={collapseRef}
            icon={PanelLeftClose}
            label={t('nav.hideSidebar')}
            onClick={onCollapse}
          />
        )}
      </div>
      <Button asChild variant="outline" className="justify-start gap-2">
        <Link to="/" onClick={onNavigate}>
          <MessageSquarePlus aria-hidden />
          {t('nav.newChat')}
        </Link>
      </Button>
      <nav aria-label={t('nav.history')} className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1">
        <h2 className="sr-only">{t('nav.history')}</h2>
        <ConversationList onNavigate={onNavigate} />
      </nav>
      <div className="flex items-center gap-1">
        <NavLink
          to="/settings"
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              'hover:bg-muted focus-visible:ring-ring/50 flex min-h-11 min-w-0 flex-1 items-center gap-2.5 rounded-lg px-2 text-sm transition-colors outline-none focus-visible:ring-2',
              isActive && 'bg-muted',
            )
          }
        >
          <UserAvatar />
          <span className="min-w-0 flex-1 leading-tight">
            <span className="block truncate">{me.name ?? me.email}</span>
            {me.name && <span className="text-muted-foreground block truncate text-xs">{me.email}</span>}
            <span className="sr-only">, {t('nav.settings')}</span>
          </span>
          <Settings aria-hidden className="text-muted-foreground size-4" />
        </NavLink>
        {me.role === 'admin' && <ConsoleLink onNavigate={onNavigate} />}
        <ThemeToggle />
      </div>
      <Link
        to={legalPath('disclaimer')}
        onClick={onNavigate}
        className="text-muted-foreground hover:text-foreground -mt-2 inline-flex min-h-6 items-center self-start px-2 text-xs underline-offset-4 hover:underline"
      >
        {t('legal.docs.disclaimer.title')}
      </Link>
    </div>
  )
}

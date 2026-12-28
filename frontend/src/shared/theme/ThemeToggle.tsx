import { Moon, Sun } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'
import { useTheme } from './use-theme'

/** Quick light/dark switch; the full choice (with "as the system") is in Settings. */
export function ThemeToggle() {
  const { t } = useTranslation()
  const { resolved, setTheme } = useTheme()
  const dark = resolved === 'dark'
  const label = t(dark ? 'nav.lightOn' : 'nav.darkOn')
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label={label}
          onClick={() => setTheme(dark ? 'light' : 'dark')}
          className="text-muted-foreground shrink-0"
        >
          {dark ? <Sun aria-hidden /> : <Moon aria-hidden />}
        </Button>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  )
}

import { ArrowLeft } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'

type Props = {
  title: ReactNode
  text?: ReactNode
  actions?: ReactNode
  back?: { to: string; label: string }
}

/** The h1 of every admin page, with an optional way back and actions on the right. */
export function PageHeader({ title, text, actions, back }: Props) {
  return (
    <header className="mb-6 grid gap-1">
      {back && (
        <Link
          to={back.to}
          className="text-muted-foreground hover:text-foreground -ml-0.5 inline-flex min-h-8 items-center gap-1.5 self-start text-sm"
        >
          <ArrowLeft className="size-4" aria-hidden />
          {back.label}
        </Link>
      )}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="grid min-w-0 gap-1">
          <h1 className="text-2xl leading-tight font-semibold tracking-tight">{title}</h1>
          {text && <p className="text-muted-foreground text-sm">{text}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </header>
  )
}

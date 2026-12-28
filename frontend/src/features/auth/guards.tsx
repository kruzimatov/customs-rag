import { Loader2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Navigate, Outlet, useLocation } from 'react-router'
import { useMe } from './api'
import { UserContext } from './user'

export type FromState = { from?: string } | null

export function FullPageLoader() {
  const { t } = useTranslation()
  return (
    <div className="grid h-dvh place-items-center" aria-busy="true">
      <Loader2 className="text-muted-foreground size-6 animate-spin" aria-hidden />
      <span className="sr-only">{t('auth.loading')}</span>
    </div>
  )
}

/** Signed-out users go to /sign-in and come back to where they were after signing in. */
export function RequireAuth() {
  const me = useMe()
  const location = useLocation()
  if (me.isPending) return <FullPageLoader />
  if (me.isError) throw me.error
  if (!me.data) return <Navigate to="/sign-in" replace state={{ from: location.pathname }} />
  return (
    <UserContext value={me.data}>
      <Outlet />
    </UserContext>
  )
}

/** Asking needs a key, unless the server key answers (demo with a daily limit); otherwise connect one first. */
export function RequireKey() {
  const me = useMe()
  const location = useLocation()
  if (!me.data?.key.connected && !me.data?.key.server)
    return <Navigate to="/connect" replace state={{ from: location.pathname }} />
  return <Outlet />
}

/** A new account names itself first (name is required, surname optional), then connects a key. */
export function RequireName() {
  const me = useMe()
  const location = useLocation()
  if (!me.data?.name) return <Navigate to="/welcome" replace state={{ from: location.pathname }} />
  return <Outlet />
}

/** Admin screens; the server checks the role again on every call. */
export function RequireAdmin() {
  const me = useMe()
  if (me.data?.role !== 'admin') return <Navigate to="/" replace />
  return <Outlet />
}

export function PublicOnly() {
  const me = useMe()
  const from = (useLocation().state as FromState)?.from ?? '/'
  if (me.isPending) return <FullPageLoader />
  // admins start in the admin panel unless they were on their way to a specific page
  if (me.data) return <Navigate to={from === '/' && me.data.role === 'admin' ? '/admin' : from} replace />
  return <Outlet />
}

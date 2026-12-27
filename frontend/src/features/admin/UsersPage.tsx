import { Search } from 'lucide-react'
import { useDeferredValue, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useUser } from '@/features/auth'
import { formatDateTime } from '@/shared/lib/format-date'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/shared/ui/alert-dialog'
import { Badge } from '@/shared/ui/badge'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { Skeleton } from '@/shared/ui/skeleton'
import { type UserRow, useUpdateUser, useUsers } from './api'
import { errorText } from './error-text'
import { ErrorText } from './ErrorText'
import { PageHeader } from './PageHeader'

type Change = { user: UserRow; role?: UserRow['role']; blocked?: boolean }

const select =
  'border-input focus-visible:ring-ring/50 dark:bg-input/30 h-8 rounded-lg border bg-transparent px-2 text-sm outline-none focus-visible:ring-3 disabled:opacity-50'

export function UsersPage() {
  const { t } = useTranslation()
  const me = useUser()
  const users = useUsers()
  const update = useUpdateUser()
  const [query, setQuery] = useState('')
  const [change, setChange] = useState<Change | null>(null)
  const deferred = useDeferredValue(query.trim().toLowerCase())
  const shown = useMemo(
    () =>
      (users.data ?? []).filter(
        (u) =>
          !deferred ||
          u.email.includes(deferred) ||
          `${u.name ?? ''} ${u.surname ?? ''}`.toLowerCase().includes(deferred),
      ),
    [users.data, deferred],
  )

  const confirm = () => {
    if (!change) return
    const { user, ...body } = change
    update.mutate(
      { userId: user.id, ...body },
      {
        onSuccess: () => toast.success(t('admin.users.saved')),
        onError: (error) => toast.error(errorText(error, t)),
      },
    )
    setChange(null)
  }

  return (
    <>
      <PageHeader title={t('admin.users.title')} text={t('admin.users.text')} />
      <div className="relative mb-4 max-w-md">
        <Search
          className="text-muted-foreground absolute top-1/2 left-3 size-4 -translate-y-1/2"
          aria-hidden
        />
        <Input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t('admin.users.search')}
          aria-label={t('admin.users.search')}
          className="pl-9"
        />
      </div>
      {users.isPending ? (
        <Skeleton className="h-64 w-full" />
      ) : users.isError ? (
        <ErrorText error={users.error} />
      ) : (
        <>
          <p className="text-muted-foreground mb-2 text-sm" aria-live="polite">
            {t('admin.users.count', { count: shown.length })}
          </p>
          {shown.length === 0 ? (
            <p className="text-muted-foreground py-10 text-center text-sm">{t('admin.users.empty')}</p>
          ) : (
            <div className="overflow-x-auto rounded-lg border">
              <table className="w-full min-w-[720px] text-sm">
                <thead className="text-muted-foreground bg-muted/40 text-left text-xs">
                  <tr className="border-b">
                    <th scope="col" className="px-4 py-2.5 font-medium">
                      {t('admin.users.user')}
                    </th>
                    <th scope="col" className="px-4 py-2.5 font-medium">
                      {t('admin.users.role')}
                    </th>
                    <th scope="col" className="px-4 py-2.5 font-medium">
                      {t('admin.users.access')}
                    </th>
                    <th scope="col" className="px-4 py-2.5 text-right font-medium">
                      {t('admin.users.questions')}
                    </th>
                    <th scope="col" className="px-4 py-2.5 font-medium">
                      {t('admin.users.lastActive')}
                    </th>
                    <th scope="col" className="px-4 py-2.5 font-medium">
                      {t('admin.users.joined')}
                    </th>
                    <th scope="col" className="px-4 py-2.5">
                      <span className="sr-only">{t('admin.users.block')}</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {shown.map((u) => {
                    const self = u.id === me.id
                    const name = [u.name, u.surname].filter(Boolean).join(' ')
                    const sub = [name && u.email, self && t('admin.users.you')].filter(Boolean).join(' · ')
                    return (
                      <tr key={u.id} className={u.blocked ? 'text-muted-foreground' : undefined}>
                        <td className="px-4 py-2.5">
                          <span className="block font-medium">{name || u.email}</span>
                          {sub && <span className="text-muted-foreground block text-xs">{sub}</span>}
                        </td>
                        <td className="px-4 py-2.5">
                          <select
                            className={select}
                            value={u.role}
                            disabled={self}
                            aria-label={t('admin.users.roleLabel', { email: u.email })}
                            onChange={(e) => setChange({ user: u, role: e.target.value as UserRow['role'] })}
                          >
                            <option value="user">{t('admin.users.roles.user')}</option>
                            <option value="admin">{t('admin.users.roles.admin')}</option>
                          </select>
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge variant={u.blocked ? 'destructive' : 'secondary'}>
                            {t(u.blocked ? 'admin.users.blocked' : 'admin.users.active')}
                          </Badge>
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums">{u.questions}</td>
                        <td className="px-4 py-2.5 whitespace-nowrap">
                          {u.last_active ? formatDateTime(u.last_active) : t('admin.users.never')}
                        </td>
                        <td className="px-4 py-2.5 whitespace-nowrap">{formatDateTime(u.created_at)}</td>
                        <td className="px-4 py-2.5 text-right">
                          {!self && (
                            <Button
                              variant={u.blocked ? 'outline' : 'ghost'}
                              size="sm"
                              className={u.blocked ? undefined : 'text-destructive hover:text-destructive'}
                              onClick={() => setChange({ user: u, blocked: !u.blocked })}
                            >
                              {t(u.blocked ? 'admin.users.unblock' : 'admin.users.block')}
                            </Button>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      <AlertDialog open={change !== null} onOpenChange={(open) => !open && setChange(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {t(
                change?.blocked === undefined
                  ? 'admin.users.roleTitle'
                  : change.blocked
                    ? 'admin.users.blockTitle'
                    : 'admin.users.unblockTitle',
                { email: change?.user.email ?? '' },
              )}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {t(
                change?.blocked === undefined
                  ? change?.role === 'admin'
                    ? 'admin.users.roleToAdmin'
                    : 'admin.users.roleToUser'
                  : change.blocked
                    ? 'admin.users.blockText'
                    : 'admin.users.unblockText',
              )}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t('admin.users.cancel')}</AlertDialogCancel>
            <AlertDialogAction onClick={confirm}>
              {change?.blocked === false ? t('admin.users.unblock') : t('admin.users.confirm')}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}

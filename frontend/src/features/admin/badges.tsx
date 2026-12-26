import { useTranslation } from 'react-i18next'
import { Badge } from '@/shared/ui/badge'
import type { Job, VersionInfo } from './api'

type Variant = 'default' | 'secondary' | 'destructive' | 'outline'

const ACT: Record<string, Variant> = { in_force: 'secondary', repealed: 'destructive', unknown: 'outline' }
const VERSION: Record<VersionInfo['status'], Variant> = {
  published: 'default',
  draft: 'outline',
  superseded: 'secondary',
}
const JOB: Record<Job['state'], Variant> = {
  done: 'secondary',
  failed: 'destructive',
  running: 'default',
  queued: 'outline',
}

export function ActStatus({ status }: { status: string }) {
  const { t } = useTranslation()
  const known = status in ACT ? (status as 'in_force' | 'repealed' | 'unknown') : 'unknown'
  return <Badge variant={ACT[known]}>{t(`admin.status.${known}`)}</Badge>
}

export function VersionStatus({ status }: { status: VersionInfo['status'] }) {
  const { t } = useTranslation()
  return <Badge variant={VERSION[status]}>{t(`admin.versionStatus.${status}`)}</Badge>
}

export function JobState({ state }: { state: Job['state'] }) {
  const { t } = useTranslation()
  return <Badge variant={JOB[state]}>{t(`admin.jobs.state.${state}`)}</Badge>
}

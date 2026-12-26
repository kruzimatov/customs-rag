import { Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/shared/ui/alert-dialog'
import { Button } from '@/shared/ui/button'
import { useJob, usePublish } from './api'
import { errorText } from './error-text'

type Props = {
  versionId: string
  label: string
  title: string
  text: string
  variant?: 'default' | 'outline'
  onDone?: () => void
}

/** Asks, starts the publish job and follows it until it is done or failed. Also used for rollback. */
export function PublishButton({ versionId, label, title, text, variant = 'default', onDone }: Props) {
  const { t } = useTranslation()
  const publish = usePublish()
  const [jobId, setJobId] = useState<string | null>(null)
  useJob(jobId, (job) => {
    setJobId(null)
    if (job.state === 'done') {
      toast.success(t('admin.preview.published'))
      onDone?.()
    } else toast.error(t('admin.preview.failed', { error: job.error ?? '' }))
  })

  const running = publish.isPending || jobId !== null
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant={variant} disabled={running}>
          {running && <Loader2 className="animate-spin" aria-hidden />}
          {running ? t('admin.preview.publishing') : label}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>{text}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>{t('settings.cancel')}</AlertDialogCancel>
          <AlertDialogAction
            onClick={() =>
              publish.mutate(versionId, {
                onSuccess: (started) => setJobId(started.id),
                onError: (error) => toast.error(errorText(error, t)),
              })
            }
          >
            {label}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

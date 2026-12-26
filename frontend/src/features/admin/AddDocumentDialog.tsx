import { Loader2, Plus } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { Button } from '@/shared/ui/button'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/shared/ui/dialog'
import { Input } from '@/shared/ui/input'
import { useAddDocument } from './api'
import { ErrorText } from './ErrorText'

/** A lex.uz link becomes a draft; the admin lands on its preview. */
export function AddDocumentDialog({ label }: { label?: string }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const add = useAddDocument()
  const [open, setOpen] = useState(false)
  const [url, setUrl] = useState('')
  const inputId = useId()
  const errorId = useId()

  const submit = (event: FormEvent) => {
    event.preventDefault()
    add.mutate(url.trim(), { onSuccess: (draft) => void navigate(`/admin/versions/${draft.id}`) })
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        if (!next) add.reset()
      }}
    >
      <DialogTrigger asChild>
        <Button>
          <Plus aria-hidden />
          {label ?? t('admin.documents.add')}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <form onSubmit={submit} className="grid gap-4">
          <DialogHeader>
            <DialogTitle>{t('admin.add.title')}</DialogTitle>
            <DialogDescription>{t('admin.add.text')}</DialogDescription>
          </DialogHeader>
          <div className="grid gap-2">
            <label htmlFor={inputId} className="text-sm font-medium">
              {t('admin.add.url')}
            </label>
            <Input
              id={inputId}
              type="url"
              required
              inputMode="url"
              placeholder="https://lex.uz/docs/2978666"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              aria-invalid={add.isError || undefined}
              aria-describedby={add.isError ? errorId : undefined}
              disabled={add.isPending}
            />
            {add.isError && (
              <div id={errorId}>
                <ErrorText error={add.error} />
              </div>
            )}
          </div>
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="outline">
                {t('admin.add.cancel')}
              </Button>
            </DialogClose>
            <Button type="submit" disabled={add.isPending || !url.trim()}>
              {add.isPending && <Loader2 className="animate-spin" aria-hidden />}
              {add.isPending ? t('admin.add.fetching') : t('admin.add.submit')}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

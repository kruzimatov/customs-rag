import { Loader2, Plus } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { cn } from '@/shared/lib/utils'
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
import { useAddDocument, useUploadDocument, type VersionInfo } from './api'
import { ErrorText } from './ErrorText'

const MAX_FILE_BYTES = 8 * 1024 * 1024 // the server's MAX_UPLOAD_BYTES
type Mode = 'link' | 'file'

/** A lex.uz link or a Word file becomes a draft; the admin lands on its preview. */
export function AddDocumentDialog({ label, lexId: knownLexId = '' }: { label?: string; lexId?: string }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const add = useAddDocument()
  const upload = useUploadDocument()
  const [open, setOpen] = useState(false)
  const [mode, setMode] = useState<Mode>('link')
  const [url, setUrl] = useState('')
  const [lexId, setLexId] = useState(knownLexId)
  const [file, setFile] = useState<File | null>(null)
  const ids = { url: useId(), file: useId(), lex: useId(), error: useId() }
  const active = mode === 'link' ? add : upload
  const tooBig = file !== null && file.size > MAX_FILE_BYTES
  const ready =
    mode === 'link' ? url.trim() !== '' : file !== null && !tooBig && /^\d{1,10}$/.test(lexId.trim())
  const toPreview = (draft: VersionInfo) => void navigate(`/admin/versions/${draft.id}`)

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (mode === 'link') add.mutate(url.trim(), { onSuccess: toPreview })
    else if (file) upload.mutate({ file, lexId: lexId.trim() }, { onSuccess: toPreview })
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        if (!next) {
          add.reset()
          upload.reset()
        }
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

          <fieldset className="bg-muted grid grid-cols-2 gap-1 rounded-lg p-1">
            <legend className="sr-only">{t('admin.add.title')}</legend>
            {(['link', 'file'] as const).map((m) => (
              <label
                key={m}
                className={cn(
                  'has-focus-visible:ring-ring/50 flex min-h-9 cursor-pointer items-center justify-center rounded-md text-sm transition-colors has-focus-visible:ring-2',
                  mode === m
                    ? 'bg-background font-medium shadow-sm'
                    : 'text-muted-foreground hover:text-foreground',
                )}
              >
                <input
                  type="radio"
                  name="add-mode"
                  value={m}
                  checked={mode === m}
                  onChange={() => setMode(m)}
                  className="sr-only"
                />
                {t(m === 'link' ? 'admin.add.byLink' : 'admin.add.byFile')}
              </label>
            ))}
          </fieldset>

          {mode === 'link' ? (
            <div className="grid gap-2">
              <label htmlFor={ids.url} className="text-sm font-medium">
                {t('admin.add.url')}
              </label>
              <Input
                id={ids.url}
                type="url"
                required
                inputMode="url"
                placeholder="https://lex.uz/docs/2978666"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                aria-invalid={add.isError || undefined}
                aria-describedby={add.isError ? ids.error : undefined}
                disabled={add.isPending}
              />
            </div>
          ) : (
            <div className="grid gap-3">
              <p className="text-muted-foreground text-sm">{t('admin.add.fileHint')}</p>
              <div className="grid gap-2">
                <label htmlFor={ids.file} className="text-sm font-medium">
                  {t('admin.add.file')}
                </label>
                <Input
                  id={ids.file}
                  type="file"
                  accept=".docx,.doc,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/msword"
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                  aria-invalid={tooBig || upload.isError || undefined}
                  aria-describedby={upload.isError ? ids.error : undefined}
                  disabled={upload.isPending}
                />
                {tooBig && (
                  <p role="alert" className="text-destructive text-sm">
                    {t('admin.add.tooBig')}
                  </p>
                )}
              </div>
              <div className="grid gap-2">
                <label htmlFor={ids.lex} className="text-sm font-medium">
                  {t('admin.add.lexId')}
                </label>
                <Input
                  id={ids.lex}
                  required
                  inputMode="numeric"
                  pattern="[0-9]{1,10}"
                  placeholder="2978666"
                  value={lexId}
                  onChange={(e) => setLexId(e.target.value)}
                  disabled={upload.isPending}
                />
              </div>
            </div>
          )}

          {active.isError && (
            <div id={ids.error}>
              <ErrorText error={active.error} />
            </div>
          )}
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="outline">
                {t('admin.add.cancel')}
              </Button>
            </DialogClose>
            <Button type="submit" disabled={active.isPending || !ready}>
              {active.isPending && <Loader2 className="animate-spin" aria-hidden />}
              {active.isPending ? t('admin.add.fetching') : t('admin.add.submit')}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

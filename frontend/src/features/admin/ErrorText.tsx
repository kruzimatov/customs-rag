import { useTranslation } from 'react-i18next'
import { errorText } from './error-text'

export function ErrorText({ error }: { error: unknown }) {
  const { t } = useTranslation()
  return (
    <p role="alert" className="text-destructive text-sm">
      {errorText(error, t)}
    </p>
  )
}

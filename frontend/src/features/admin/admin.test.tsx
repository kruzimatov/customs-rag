import { screen, within } from '@testing-library/react'
import { expect, test } from 'vitest'
import { db, demoUser } from '@/mocks/db'
import { renderApp } from '@/test/render'

const LAZY = { timeout: 3000 }

test('a non-admin never sees the admin screens', async () => {
  db.me = { ...demoUser, role: 'user' }
  const { router } = renderApp('/admin/documents')
  await screen.findByRole('button', { name: 'Скрыть боковую панель' }, LAZY)
  await expect.poll(() => router.state.location.pathname, LAZY).toBe('/')
  expect(screen.queryByRole('link', { name: 'Администрирование' })).toBeNull()
})

test('add by link, preview the changes, publish, then roll back', async () => {
  const { user, router } = renderApp('/admin')
  expect(
    await screen.findByText('Таможенный кодекс Республики Узбекистан', undefined, LAZY),
  ).toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: 'Добавить документ' }))
  await user.type(screen.getByLabelText('Ссылка lex.uz'), 'https://lex.uz/docs/2978666')
  await user.click(screen.getByRole('button', { name: 'Загрузить' }))

  expect(await screen.findByText('Версия 2', undefined, LAZY)).toBeInTheDocument()
  expect(screen.getByText(/Добавлено: 1 · Изменено: 1 · Без изменений: 1 · Удалено: 1/)).toBeInTheDocument()
  expect(screen.getByText('Проверьте перед публикацией')).toBeInTheDocument()
  expect(screen.queryByText('1. Утвердить Положение.')).toBeNull() // unchanged пункты hidden by default

  await user.click(screen.getByRole('button', { name: 'Опубликовать' }))
  await user.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Опубликовать' }))
  await expect.poll(() => router.state.location.pathname, LAZY).toBe('/admin/documents/2978666')
  expect(await screen.findByText('Версия опубликована')).toBeInTheDocument()

  const history = await screen.findByRole('heading', { name: 'История версий' })
  const rows = within(history.parentElement!).getAllByRole('listitem')
  expect(within(rows[0]!).getByText('Опубликована')).toBeInTheDocument() // v2
  await user.click(within(rows[1]!).getByRole('button', { name: 'Вернуть эту версию' }))
  await user.click(
    within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Вернуть эту версию' }),
  )
  await expect
    .poll(() => within(screen.getAllByRole('listitem')[1]!).queryByText('Опубликована'), LAZY)
    .not.toBeNull()
})

test('a link that is not lex.uz shows the server reason', async () => {
  const { user } = renderApp('/admin/documents')
  await user.click(await screen.findByRole('button', { name: 'Добавить документ' }, LAZY))
  await user.type(screen.getByLabelText('Ссылка lex.uz'), 'https://example.com/docs/1')
  await user.click(screen.getByRole('button', { name: 'Загрузить' }))
  expect(await screen.findByText(/Это не ссылка на документ lex.uz/)).toBeInTheDocument()
})

test('usage shows today against the daily limit', async () => {
  renderApp('/admin/usage')
  expect(await screen.findAllByText('$0.0940', undefined, LAZY)).toHaveLength(2) // today and its table row
  expect(screen.getByText('Лимит в день: $2.00')).toBeInTheDocument()
})

test('a Word file with its Lex ID becomes a draft', async () => {
  const { user } = renderApp('/admin/documents')
  await user.click(await screen.findByRole('button', { name: 'Добавить документ' }, LAZY))
  await user.click(screen.getByRole('radio', { name: 'Файлом Word' }))
  const file = new File(['word bytes'], 'act.docx', {
    type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  })
  await user.upload(screen.getByLabelText('Файл .docx или .doc с lex.uz'), file)
  await user.type(screen.getByLabelText('Lex ID (номер из ссылки lex.uz/docs/…)'), '2978666')
  await user.click(screen.getByRole('button', { name: 'Загрузить' }))
  expect(await screen.findByText('Версия 2', undefined, LAZY)).toBeInTheDocument()
})

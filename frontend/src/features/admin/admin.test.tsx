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
  expect(screen.queryByRole('link', { name: 'Админ-панель' })).toBeNull()
})

test('add by link, preview the changes, publish, then roll back', async () => {
  const { user, router } = renderApp('/admin/documents')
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
    .poll(
      () => within(within(history.parentElement!).getAllByRole('listitem')[1]!).queryByText('Опубликована'),
      LAZY,
    )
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

test('the admin panel is its own app: overview first, no chat history', async () => {
  const { router } = renderApp('/admin')
  expect(await screen.findByRole('heading', { level: 1, name: 'Обзор' }, LAZY)).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/admin/overview')
  expect(screen.getByRole('navigation', { name: 'Разделы админ-панели' })).toBeInTheDocument()
  expect(screen.queryByRole('navigation', { name: 'История' })).toBeNull()
  expect(screen.getAllByRole('link', { name: 'Открыть чат' })[0]).toHaveAttribute('href', '/')
  expect(await screen.findByText('Как оформить ввоз дрона?')).toBeInTheDocument() // unanswered list
  expect(screen.getByRole('heading', { name: 'Точность на тестовом наборе' })).toBeInTheDocument()
  expect(screen.getByText('0.68')).toBeInTheDocument()
})

test('blocking a user asks first and is logged', async () => {
  const { user } = renderApp('/admin/users')
  const row = (await screen.findByText('user@example.com', undefined, LAZY)).closest('tr')!
  await user.click(within(row).getByRole('button', { name: 'Заблокировать' }))
  const dialog = screen.getByRole('alertdialog')
  expect(within(dialog).getByText('Заблокировать user@example.com?')).toBeInTheDocument()
  await user.click(within(dialog).getByRole('button', { name: 'Подтвердить' }))
  expect(await within(row).findByText('Заблокирован')).toBeInTheDocument()
  const self = screen.getByText('Это вы').closest('tr')!
  expect(within(self).getByRole('combobox')).toBeDisabled()
  expect(within(self).queryByRole('button', { name: 'Заблокировать' })).toBeNull()
})

test('quality filters by kind and opens the whole exchange', async () => {
  const { user } = renderApp('/admin/quality')
  expect(await screen.findByText('Как оформить ввоз дрона?', undefined, LAZY)).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Неполезные' }))
  await expect.poll(() => screen.queryByText('Как оформить ввоз дрона?')).toBeNull()
  await user.click(screen.getByText('Какие документы нужны для ввоза лекарств?'))
  const dialog = await screen.findByRole('dialog')
  expect(within(dialog).getByText('Не хватает норм по количеству')).toBeInTheDocument()
  expect(within(dialog).getByText('Ответ без источников')).toBeInTheDocument()
})

test('a published version shows its whole text, searchable, with no diff', async () => {
  const { user } = renderApp('/admin/documents/2978666')
  await user.click(await screen.findByRole('link', { name: 'Текст' }, LAZY))
  expect(await screen.findByText('1. Утвердить Положение.', undefined, LAZY)).toBeInTheDocument()
  expect(screen.getByText('7. Новый пункт.')).toBeInTheDocument()
  expect(screen.queryByText(/Добавлено:/)).toBeNull()
  expect(screen.queryByText('Проверьте перед публикацией')).toBeNull()

  await user.type(screen.getByLabelText('Поиск по тексту акта'), 'новый')
  await expect.poll(() => screen.queryByText('1. Утвердить Положение.')).toBeNull()
  expect(screen.getByText('7. Новый пункт.')).toBeInTheDocument()
})

test('the project page shows the setup, comparisons and what was tried', async () => {
  renderApp('/admin/project')
  expect(await screen.findByRole('heading', { level: 1, name: 'О проекте' }, LAZY)).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'О проекте' })).toHaveAttribute('aria-current', 'page')
  expect(screen.getByRole('list', { name: 'Качество ответа по моделям' })).toBeInTheDocument()
  expect(screen.getAllByText('bge-m3 (GPU Modal)')).toHaveLength(1)
  expect(screen.getByText('Что пробовали')).toBeInTheDocument()
  expect(screen.getByText('Сейчас работает')).toBeInTheDocument()
  expect(screen.getByText('bge-m3 на GPU Modal')).toBeInTheDocument()
})

test('the question log shows times and a pseudonym; showing the asker is audited', async () => {
  const { user } = renderApp('/admin/questions')
  expect(await screen.findByRole('heading', { level: 1, name: 'Журнал вопросов' }, LAZY)).toBeInTheDocument()
  expect(await screen.findByText('U-4b1494', undefined, LAZY)).toBeInTheDocument()
  expect(within(screen.getByRole('table')).queryByText(/@example\.com/)).toBeNull()
  expect(screen.getByText('13.2 с')).toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: 'Сколько наличной валюты можно вывезти?' }))
  const dialog = await screen.findByRole('dialog')
  expect(within(dialog).getByRole('list', { name: 'Время по шагам' })).toBeInTheDocument()
  expect(within(dialog).getByText('Поиск')).toBeInTheDocument()
  await user.click(within(dialog).getByRole('button', { name: 'Показать автора' }))
  expect(await within(dialog).findByText(/demo@example\.com/)).toBeInTheDocument()

  await user.keyboard('{Escape}')
  await user.click(screen.getByRole('link', { name: 'Журнал действий' }))
  expect(await screen.findByText('Показан автор вопроса', undefined, LAZY)).toBeInTheDocument()
})

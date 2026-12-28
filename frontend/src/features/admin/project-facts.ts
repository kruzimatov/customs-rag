// Measured project facts for the "О проекте" page. Every number comes from a saved run: backend/docs/RAG_RESEARCH.md
// (R-numbers) or the 28 Dec model checks in backend/research_notes/HANDOFF-2026-12-28-live.md. Update only from a new run.

export type Bar = { label: string; note: string; value: number; shown: string; live?: boolean }

// what the live site runs right now, and what was measured but is not used
export const NOW: [string, string][] = [
  ['Ответы', 'Qwen3-30B-A3B на GPU Modal L40S'],
  ['Векторный поиск', 'bge-m3 на GPU Modal'],
  ['Поиск по словам', 'Postgres full-text, слияние с векторами через RRF'],
  ['Отбор пунктов', 'Qwen3-30B выбирает 12 из 30; отдельного реранкера нет'],
  ['Облако', 'не используется: ни Google, ни OpenAI, ни OpenRouter'],
]
export const TESTED_NOT_USED: [string, string][] = [
  ['Qwen3-Embedding-8B', 'поиск лучше, ответы 30B хуже (F1 0.47 против 0.55)'],
  ['Qwen3-Next-80B-A3B', 'F1 0.65, нужно 2 GPU: вариант улучшения'],
  ['Qwen3-235B-A22B', 'F1 0.66, нужно 4 × H100'],
  ['bge-reranker-v2-m3', 'поиск 80% → 86%, в ответах не проверен'],
  ['Gemini 3.8 Flash (облако)', 'F1 0.73, работал до 28.12, можно вернуть'],
]

export const SETUP: { step: string; live: string; before: string }[] = [
  {
    step: 'Векторы для поиска',
    live: 'bge-m3 (GPU Modal)',
    before: 'gemini-embedding-2 (OpenRouter)',
  },
  { step: 'Поиск по словам и слияние', live: 'Postgres full-text + pgvector, RRF', before: 'то же' },
  {
    step: 'Переформулировка, выбор 12 из 30',
    live: 'Qwen3-30B-A3B (GPU Modal L40S)',
    before: 'gpt-4.1-mini (OpenRouter)',
  },
  {
    step: 'Решение и ответ',
    live: 'Qwen3-30B-A3B (GPU Modal L40S)',
    before: 'gemini-3.8-flash (OpenRouter)',
  },
  { step: 'Куда уходит текст вопроса', live: 'только на наши GPU', before: 'OpenRouter (Google, OpenAI)' },
]

// citation F1, the same 20 dev questions, same search, a side-by-side (the official score is the 114-question test)
export const MODELS: Bar[] = [
  { label: 'Gemini 3.8 Flash', note: 'облако, до 28.12', value: 0.73, shown: '0.73' },
  { label: 'Qwen3-235B-A22B', note: '4 × H100', value: 0.66, shown: '0.66' },
  { label: 'Qwen3-Next-80B-A3B', note: '2 × H100', value: 0.65, shown: '0.65' },
  { label: 'Qwen3-30B-A3B', note: '1 × L40S, сейчас в работе', value: 0.55, shown: '0.55', live: true },
]

// share of 176 dev questions with a correct пункт in the top 8 the model reads; no chat model involved
export const SEARCH: Bar[] = [
  { label: 'gemini-embedding-2', note: 'облако, до 28.12', value: 0.93, shown: '93%' },
  { label: 'Qwen3-Embedding-8B', note: 'GPU, проверен 28.12', value: 0.88, shown: '88%' },
  { label: 'bge-m3 + bge-reranker-v2-m3', note: 'GPU', value: 0.86, shown: '86%' },
  { label: 'bge-m3', note: 'GPU, сейчас в работе', value: 0.8, shown: '80%', live: true },
]

export const TRIED: { idea: string; result: string; kept: 'kept' | 'dropped' | 'option' }[] = [
  {
    idea: 'Гибридный поиск: слова + векторы (RRF)',
    result: 'веса подобраны на dev (R18, R19)',
    kept: 'kept',
  },
  { idea: 'Модель выбирает 12 из 30 пунктов', result: 'показ всех 30 не дал прироста (R156)', kept: 'kept' },
  {
    idea: 'Код проверяет каждую ссылку',
    result: 'нет выдуманных источников; «не найдено» 15 из 15 на тесте',
    kept: 'kept',
  },
  {
    idea: 'Gemini с мышлением «minimal» (R146)',
    result: 'качество в пределах шума, в 3,6 раза быстрее, примерно в 10 раз дешевле',
    kept: 'kept',
  },
  {
    idea: 'Несколько переформулировок вопроса (R144, R145)',
    result: 'прирост на dev, на val не подтвердился',
    kept: 'dropped',
  },
  {
    idea: 'Поиск недостающего по подсказке модели (R149)',
    result: '+0.010 F1, в пределах шума',
    kept: 'dropped',
  },
  {
    idea: 'Просмотр оглавления акта, как PageIndex (R167)',
    result: '+0.028 F1, в пределах шума',
    kept: 'dropped',
  },
  {
    idea: 'Модели дали все нужные пункты (R158, диагностика)',
    result: '+0.19 F1: главное ограничение в поиске всех нужных пунктов',
    kept: 'option',
  },
  {
    idea: 'Открытые модели вместо облака (27–28.12)',
    result: 'Qwen3-30B и bge-m3 на наших GPU, ни один вопрос не уходит в Google или OpenAI',
    kept: 'kept',
  },
  {
    idea: 'Векторы Qwen3-Embedding-8B вместо bge-m3 (28.12)',
    result: 'поиск лучше (88% против 80%), но ответы 30B хуже: F1 0.47 против 0.55 на 20 вопросах',
    kept: 'dropped',
  },
  {
    idea: 'Отдельный реранкер bge-reranker-v2-m3 (28.12)',
    result: 'поиск bge-m3: 80% → 86% в первых 8; в ответах ещё не проверен',
    kept: 'option',
  },
  {
    idea: 'Уточнять вопрос только при необходимости (28.12)',
    result: 'верный тип ответа у 30B: 0.70 → 0.75',
    kept: 'kept',
  },
  {
    idea: 'Средняя модель Qwen3-Next-80B (28.12)',
    result: 'F1 0.65 и тип ответа 0.80: уровень 235B на двух GPU',
    kept: 'option',
  },
]

export const HARDWARE: { option: string; gpus: string; f1: string; cost: string }[] = [
  { option: 'Облако (Gemini)', gpus: 'не нужны', f1: '0.73', cost: 'около $0.01 за вопрос' },
  {
    option: 'Qwen3-30B (сейчас)',
    gpus: '1 GPU 48 ГБ (L40S)',
    f1: '0.55',
    cost: 'около $2 в час на Modal, пока GPU включён',
  },
  { option: 'Qwen3-Next-80B', gpus: '2 GPU', f1: '0.65', cost: 'около $8 в час на Modal' },
  { option: 'Qwen3-235B', gpus: '4 × H100 80 ГБ', f1: '0.66', cost: 'около $16 в час на Modal' },
]

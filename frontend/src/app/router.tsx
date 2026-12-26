import { createBrowserRouter, Navigate, type RouteObject } from 'react-router'
import {
  FullPageLoader,
  PublicOnly,
  RequireAdmin,
  RequireAuth,
  RequireKey,
  RequireName,
  SignInPage,
} from '@/features/auth'
import { LEGAL_DOCS, legalPath, loadLegalPage } from '@/features/legal'
import { RouteErrorPage } from './pages/RouteErrorPage'

// Route-level splitting: the sign-in page loads only the shell, not the chat UI.
const chat = () => import('@/features/chat').then((m) => ({ Component: m.ChatPage }))
// Admin screens load only for admins who open them.
const admin =
  (
    page:
      | 'AdminLayout'
      | 'DocumentsPage'
      | 'DocumentPage'
      | 'PreviewPage'
      | 'JobsPage'
      | 'UsagePage'
      | 'FeedbackPage',
  ) =>
  () =>
    import('@/features/admin').then((m) => ({ Component: m[page] }))

export const routes: RouteObject[] = [
  {
    errorElement: <RouteErrorPage />,
    HydrateFallback: FullPageLoader, // shown while the first lazy route loads
    children: [
      // public for everyone, signed in or not
      ...LEGAL_DOCS.map((doc) => ({
        path: legalPath(doc),
        lazy: () => loadLegalPage().then(({ LegalPage }) => ({ element: <LegalPage doc={doc} /> })),
      })),
      {
        element: <PublicOnly />,
        children: [
          { path: 'sign-in', element: <SignInPage /> }, // in the entry chunk: it is the first screen for new users
        ],
      },
      {
        element: <RequireAuth />,
        children: [
          {
            path: 'welcome',
            lazy: () => import('@/features/auth/WelcomePage').then((m) => ({ Component: m.WelcomePage })),
          },
          {
            element: <RequireName />,
            children: [
              {
                path: 'connect',
                lazy: () => import('@/features/key').then((m) => ({ Component: m.ConnectKeyPage })),
              },
              {
                path: '/',
                lazy: () => import('./layout/AppLayout').then((m) => ({ Component: m.AppLayout })),
                children: [
                  {
                    element: <RequireKey />,
                    children: [
                      { index: true, lazy: chat },
                      { path: 'c/:conversationId', lazy: chat },
                    ],
                  },
                  {
                    path: 'admin',
                    element: <RequireAdmin />,
                    children: [
                      {
                        lazy: admin('AdminLayout'),
                        children: [
                          { index: true, element: <Navigate to="documents" replace /> },
                          { path: 'documents', lazy: admin('DocumentsPage') },
                          { path: 'documents/:lexId', lazy: admin('DocumentPage') },
                          { path: 'versions/:versionId', lazy: admin('PreviewPage') },
                          { path: 'jobs', lazy: admin('JobsPage') },
                          { path: 'usage', lazy: admin('UsagePage') },
                          { path: 'feedback', lazy: admin('FeedbackPage') },
                        ],
                      },
                    ],
                  },
                  {
                    path: 'settings',
                    lazy: () => import('@/features/settings').then((m) => ({ Component: m.SettingsPage })),
                  },
                  {
                    path: '*',
                    lazy: () => import('./pages/NotFoundPage').then((m) => ({ Component: m.NotFoundPage })),
                  },
                ],
              },
            ],
          },
        ],
      },
    ],
  },
]

export const router = createBrowserRouter(routes)

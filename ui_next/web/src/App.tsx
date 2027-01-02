import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createBrowserRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { ApiError } from './api/client'
import { Layout } from './components/layout/Layout'
import { AboutPage } from './pages/AboutPage'
import { AnalysisPage } from './pages/AnalysisPage'
import { AnswerPage } from './pages/AnswerPage'
import { ArticlePage } from './pages/ArticlePage'
import { ErrorPage, NotFoundPage } from './pages/ErrorPage'
import { FeedPage } from './pages/FeedPage'
import { NamePage } from './pages/NamePage'
import { OverviewPage } from './pages/OverviewPage'
import { WordPage } from './pages/WordPage'
import { ROUTES } from './routes'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000,
      refetchOnWindowFocus: false,
      // Asking again helps when the server is busy, but not when it has said no
      retry: (failures, error) =>
        failures < 1 && !(error instanceof ApiError && error.status < 500),
    },
  },
})

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      {
        // Inside the layout, so that the menu and search survive an error
        errorElement: <ErrorPage />,
        children: [
          { path: ROUTES.feed, element: <FeedPage /> },
          { path: ROUTES.article, element: <ArticlePage /> },
          { path: ROUTES.overview, element: <OverviewPage /> },
          { path: ROUTES.person, element: <NamePage kind="person" /> },
          { path: ROUTES.place, element: <NamePage kind="place" /> },
          { path: ROUTES.entity, element: <NamePage kind="entity" /> },
          { path: ROUTES.word, element: <WordPage /> },
          { path: ROUTES.analysis, element: <AnalysisPage /> },
          { path: ROUTES.answer, element: <AnswerPage /> },
          { path: ROUTES.about, element: <AboutPage /> },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
])

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}

import { lazy, Suspense, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { Recommendation } from './api'
import { Loading } from './ui'
import Overview from './pages/Overview'
import Recommend from './pages/Recommend'

const Compare = lazy(() => import('./pages/Compare'))
const ModelLab = lazy(() => import('./pages/ModelLab'))
const Dataset = lazy(() => import('./pages/Dataset'))
const Methodology = lazy(() => import('./pages/Methodology'))
const Report = lazy(() => import('./pages/Report'))

const PAGES = [
  ['overview', 'Overview'], ['recommend', 'Recommendation'], ['compare', 'Comparison'], ['models', 'Model laboratory'],
  ['dataset', 'Dataset'], ['methodology', 'Methodology'], ['report', 'Report'],
] as const
type PageId = (typeof PAGES)[number][0]

const STORAGE = 'last-recommendation-v1'
function restore(): Recommendation | null {
  try { return JSON.parse(sessionStorage.getItem(STORAGE) ?? 'null') } catch { return null }
}

function subscribe(callback: () => void) {
  window.addEventListener('hashchange', callback)
  return () => window.removeEventListener('hashchange', callback)
}

export default function App() {
  const hash = useSyncExternalStore(subscribe, () => window.location.hash.slice(1))
  const page: PageId = PAGES.find(([id]) => id === hash)?.[0] ?? 'overview'
  const [result, setResult] = useState<Recommendation | null>(restore)
  const main = useRef<HTMLElement>(null)
  const first = useRef(true)

  function update(next: Recommendation | null) {
    setResult(next)
    try { sessionStorage.setItem(STORAGE, JSON.stringify(next)) } catch { /* storage is optional */ }
  }

  useEffect(() => {
    document.title = `${PAGES.find(([id]) => id === page)![1]} | Telangana Crop Intelligence`
    if (first.current) { first.current = false; return }
    window.scrollTo(0, 0)
    main.current?.focus({ preventScroll: true })
  }, [page])

  return (
    <>
      <header className="no-print sticky top-0 z-10 bg-forest text-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-x-8 px-4 sm:px-6 lg:flex-row lg:items-center">
          <a href="#overview" className="pt-3 text-lg font-semibold whitespace-nowrap lg:py-4">Telangana Crop Intelligence</a>
          <nav aria-label="Pages" className="-mx-1 flex overflow-x-auto lg:ml-auto">
            {PAGES.map(([id, label]) => (
              <a key={id} href={`#${id}`} aria-current={page === id ? 'page' : undefined}
                className="flex min-h-11 items-center border-b-2 border-transparent px-2.5 text-sm whitespace-nowrap text-white/80 hover:text-white aria-[current=page]:border-[#a9dcb4] aria-[current=page]:text-white">
                {label}
              </a>
            ))}
          </nav>
        </div>
      </header>
      <main ref={main} tabIndex={-1} className="mx-auto max-w-6xl px-4 py-8 outline-none sm:px-6">
        <Suspense fallback={<Loading />}>
          {page === 'overview' && <Overview />}
          {page === 'recommend' && <Recommend result={result} onResult={update} />}
          {page === 'compare' && <Compare result={result} />}
          {page === 'models' && <ModelLab />}
          {page === 'dataset' && <Dataset />}
          {page === 'methodology' && <Methodology />}
          {page === 'report' && <Report result={result} />}
        </Suspense>
      </main>
      <footer className="no-print mx-auto max-w-6xl px-4 pb-8 text-sm text-muted sm:px-6">
        Educational prototype. Confirm any planting decision with a soil test and your local agriculture officer.
      </footer>
    </>
  )
}

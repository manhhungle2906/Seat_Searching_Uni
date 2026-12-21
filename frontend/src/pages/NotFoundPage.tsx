import { Link } from 'react-router-dom'
import { Button } from '../components/ui'

export function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <p className="font-display text-6xl text-fjord">404</p>
      <h1 className="mt-2 text-2xl">This page does not exist</h1>
      <p className="mt-1 max-w-sm text-sm text-slate-500">The link may be old, or the page moved to another campus.</p>
      <Link to="/" className="mt-5">
        <Button>Back to dashboard</Button>
      </Link>
    </div>
  )
}

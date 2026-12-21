import { Component, type ErrorInfo, type ReactNode } from 'react'
import { Button } from './ui'

type Props = { children: ReactNode }
type State = { error: Error | null }

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Unhandled UI error', error, info.componentStack)
  }

  render() {
    if (this.state.error) {
      return (
        <div className="mx-auto max-w-md py-24 text-center" role="alert">
          <h1 className="text-2xl">Something went wrong</h1>
          <p className="mt-1 text-sm text-slate-500">{this.state.error.message}</p>
          <Button className="mt-5" onClick={() => this.setState({ error: null })}>Try again</Button>
        </div>
      )
    }
    return this.props.children
  }
}

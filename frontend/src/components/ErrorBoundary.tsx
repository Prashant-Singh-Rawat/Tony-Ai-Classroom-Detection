// frontend/src/components/ErrorBoundary.tsx
// Professional university-grade React Error Boundary preventing blank-page crashes
import { Component, type ErrorInfo, type ReactNode } from 'react'
import { AlertTriangle, RefreshCw, Home } from 'lucide-react'
import { Button } from './ui/Button'

interface Props {
  children: ReactNode
  fallbackTitle?: string
  fallbackMessage?: string
  onReset?: () => void
}

interface State {
  hasError: boolean
  error: Error | null
  errorInfo: ErrorInfo | null
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = {
      hasError: false,
      error: null,
      errorInfo: null,
    }
  }

  static getDerivedStateFromError(error: Error): State {
    return {
      hasError: true,
      error,
      errorInfo: null,
    }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('ClassVision UI ErrorBoundary caught error:', error, errorInfo)
    this.setState({
      error,
      errorInfo,
    })
  }

  handleReload = () => {
    if (this.props.onReset) {
      this.props.onReset()
    }
    this.setState({
      hasError: false,
      error: null,
      errorInfo: null,
    })
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="p-6 m-4 rounded-2xl bg-white border border-rose-200 shadow-xl max-w-xl mx-auto my-12 text-slate-800 animate-in fade-in zoom-in-95 duration-200">
          <div className="flex items-center gap-3 pb-4 border-b border-rose-100">
            <div className="p-2.5 rounded-xl bg-rose-50 text-rose-600">
              <AlertTriangle className="h-6 w-6" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">
                {this.props.fallbackTitle || 'Component Rendering Exception'}
              </h3>
              <p className="text-xs text-rose-600 font-mono">
                Safe Recovery Safeguard Active &bull; Zero Blank-Page Guarantee
              </p>
            </div>
          </div>

          <div className="py-4 space-y-3 text-xs text-slate-600">
            <p>
              {this.props.fallbackMessage ||
                'An unexpected error occurred while rendering this module. Your data and previous enrollments remain completely safe in the database.'}
            </p>

            {this.state.error && (
              <div className="p-3 rounded-lg bg-slate-900 text-slate-200 font-mono text-[11px] overflow-x-auto max-h-36">
                <span className="text-rose-400 font-bold block mb-1">
                  {this.state.error.name}: {this.state.error.message}
                </span>
                {this.state.errorInfo?.componentStack && (
                  <pre className="text-[10px] text-slate-400 opacity-80 whitespace-pre-wrap">
                    {this.state.errorInfo.componentStack.slice(0, 300)}...
                  </pre>
                )}
              </div>
            )}
          </div>

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                window.location.href = '/dashboard'
              }}
              className="text-xs font-semibold gap-1.5"
            >
              <Home className="h-3.5 w-3.5" />
              <span>Return to Dashboard</span>
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={this.handleReload}
              className="text-xs font-bold bg-blue-600 hover:bg-blue-700 text-white gap-1.5 shadow-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Recover Component</span>
            </Button>
          </div>
        </div>
      )
    }

    return this.props.children
  }
}

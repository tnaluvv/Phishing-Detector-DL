import { useEffect, useRef, useState } from 'react'
import { checkUrl, CheckError, type CheckResult } from './client'

export type Scan =
  | { status: 'idle' | 'pending' }
  | { status: 'invalid' | 'unavailable'; message: string }
  | { status: 'complete'; result: CheckResult }

export function useChecker() {
  const [url, setUrl] = useState('')
  const [scan, setScan] = useState<Scan>({ status: 'idle' })
  const request = useRef<AbortController | null>(null)
  useEffect(() => () => request.current?.abort(), [])

  function edit(value: string) {
    request.current?.abort()
    setUrl(value)
    setScan({ status: 'idle' })
  }

  async function submit() {
    request.current?.abort()
    if (!url.trim()) {
      setScan({ status: 'invalid', message: 'Enter a complete address beginning with http:// or https://.' })
      return
    }
    const controller = new AbortController()
    request.current = controller
    setScan({ status: 'pending' })
    try {
      const result = await checkUrl(url, controller.signal)
      if (!controller.signal.aborted) setScan({ status: 'complete', result })
    } catch (error) {
      if (controller.signal.aborted) return
      setScan(error instanceof CheckError
        ? { status: error.kind, message: error.message }
        : { status: 'unavailable', message: 'Could not reach the checker. Please try again.' })
    }
  }

  return { url, edit, submit, scan }
}

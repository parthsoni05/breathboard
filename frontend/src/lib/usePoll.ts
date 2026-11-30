import { useEffect, useRef, useState } from 'react'

interface PollState<T> {
  data: T | undefined
  error: Error | undefined
  loading: boolean
}

/** Calls `fn` now and then every `intervalMs`; re-runs immediately when `deps` change. */
export function usePoll<T>(fn: () => Promise<T>, intervalMs: number, deps: unknown[] = []): PollState<T> {
  const [state, setState] = useState<PollState<T>>({ data: undefined, error: undefined, loading: true })
  const fnRef = useRef(fn)
  fnRef.current = fn

  useEffect(() => {
    let cancelled = false
    let timer: ReturnType<typeof setTimeout>

    const tick = async () => {
      try {
        const data = await fnRef.current()
        if (!cancelled) setState({ data, error: undefined, loading: false })
      } catch (e) {
        if (!cancelled) setState((s) => ({ ...s, error: e as Error, loading: false }))
      }
      if (!cancelled && intervalMs > 0) timer = setTimeout(tick, intervalMs)
    }

    setState((s) => ({ ...s, loading: true }))
    tick()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [intervalMs, ...deps])

  return state
}

/** Re-renders every `ms` so relative times ("12 s ago") stay fresh. */
export function useNow(ms = 1000): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), ms)
    return () => clearInterval(id)
  }, [ms])
  return now
}

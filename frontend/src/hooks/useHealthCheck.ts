import { useCallback, useEffect, useState } from 'react'
import { fetchAiEngineHealth, fetchBackendHealth } from '../services/healthService'
import { getErrorMessage } from '../utils/getErrorMessage'
import type { AiEngineHealthResponse, HealthResponse } from '../types/health'

export interface AsyncState<T> {
  data: T | null
  error: string | null
}

const initialState = { data: null, error: null }

export function useHealthCheck() {
  const [backend, setBackend] = useState<AsyncState<HealthResponse>>(initialState)
  const [aiEngine, setAiEngine] =
    useState<AsyncState<AiEngineHealthResponse>>(initialState)
  const [loading, setLoading] = useState(true)
  const [lastChecked, setLastChecked] = useState<Date | null>(null)

  const loadHealth = useCallback(async () => {
    const [backendResult, aiEngineResult] = await Promise.allSettled([
      fetchBackendHealth(),
      fetchAiEngineHealth(),
    ])

    setBackend(
      backendResult.status === 'fulfilled'
        ? { data: backendResult.value, error: null }
        : { data: null, error: getErrorMessage(backendResult.reason) },
    )
    setAiEngine(
      aiEngineResult.status === 'fulfilled'
        ? { data: aiEngineResult.value, error: null }
        : { data: null, error: getErrorMessage(aiEngineResult.reason) },
    )
    setLastChecked(new Date())
    setLoading(false)
  }, [])

  const refresh = useCallback(async () => {
    setLoading(true)
    await loadHealth()
  }, [loadHealth])

  useEffect(() => {
    void loadHealth()
  }, [loadHealth])

  return { backend, aiEngine, loading, lastChecked, refresh }
}

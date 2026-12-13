import { apiClient } from './apiClient'
import type { AiEngineHealthResponse, HealthResponse } from '../types/health'

export async function fetchBackendHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>('/health')
  return data
}

export async function fetchAiEngineHealth(): Promise<AiEngineHealthResponse> {
  const { data } = await apiClient.get<AiEngineHealthResponse>('/health/ai-engine')
  return data
}

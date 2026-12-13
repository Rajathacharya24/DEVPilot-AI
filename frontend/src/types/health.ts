export type ServiceStatus = 'UP' | 'DOWN' | 'UNKNOWN'

export interface HealthResponse {
  status: ServiceStatus
  service: string
}

export interface AiEngineHealthResponse {
  status: ServiceStatus
  service: string
  aiEngineUrl: string
  latencyMs: number | null
  error: string | null
}

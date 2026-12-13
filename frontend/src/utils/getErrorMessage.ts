import axios from 'axios'

export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ECONNABORTED') {
      return 'The request timed out. The service may be slow or unavailable.'
    }
    if (!error.response) {
      return 'Network error: the service is unreachable.'
    }
    return `Request failed with status ${error.response.status}.`
  }

  if (error instanceof Error) {
    return error.message
  }

  return 'An unexpected error occurred.'
}

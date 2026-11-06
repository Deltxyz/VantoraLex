export function randomInt(min: number, max: number): number {
  return Math.floor(Math.random() * (max - min + 1)) + min
}

export function randomFrom<T>(array: T[]): T {
  return array[Math.floor(Math.random() * array.length)]!
}

/**
 * Extrae el mensaje `detail` de un error de FastAPI devuelto por $fetch.
 * Cualquier otro error devuelve el fallback indicado.
 */
export function apiErrorDetail(error: unknown, fallback: string): string {
  if (error && typeof error === 'object' && 'data' in error) {
    const data = (error as { data?: { detail?: unknown } }).data
    if (data && typeof data.detail === 'string') {
      return data.detail
    }
  }
  return fallback
}

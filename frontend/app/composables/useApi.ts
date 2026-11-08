// app/composables/useApi.ts
// Los overloads de useFetch no encajan con un wrapper genérico; se mantiene
// `any` solo aquí y se documenta la excepción.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const useApiFetch = <T>(path: string, options: any = {}) => {
  const config = useRuntimeConfig()
  return useFetch<T>(`${config.public.apiBase}${path}`, {
    lazy: true,
    credentials: 'include',
    headers: useRequestHeaders(['cookie']) as Record<string, string>,
    ...options
  })
}

export const useApi = () => {
  const config = useRuntimeConfig()
  const base = config.public.apiBase

  const defaults = {
    credentials: 'include' as RequestCredentials
  }

  return {
    get: <T>(path: string, options: Record<string, unknown> = {}) =>
      $fetch<T>(`${base}${path}`, { ...defaults, ...options, method: 'GET' }),

    post: <T, B extends object>(path: string, body: B, options: Record<string, unknown> = {}) =>
      $fetch<T>(`${base}${path}`, {
        ...defaults,
        ...options,
        method: 'POST',
        body: body as Record<string, unknown>
      }),

    // Para formularios con archivos: no se debe serializar el FormData a JSON.
    postForm: <T>(path: string, body: FormData, options: Record<string, unknown> = {}) =>
      $fetch<T>(`${base}${path}`, {
        ...defaults,
        ...options,
        method: 'POST',
        body
      }),

    put: <T, B extends object>(path: string, body: B, options: Record<string, unknown> = {}) =>
      $fetch<T>(`${base}${path}`, {
        ...defaults,
        ...options,
        method: 'PUT',
        body: body as Record<string, unknown>
      }),

    patch: <T, B extends object>(path: string, body: B, options: Record<string, unknown> = {}) =>
      $fetch<T>(`${base}${path}`, {
        ...defaults,
        ...options,
        method: 'PATCH',
        body: body as Record<string, unknown>
      }),

    del: <T>(path: string, options: Record<string, unknown> = {}) =>
      $fetch<T>(`${base}${path}`, { ...defaults, ...options, method: 'DELETE' })
  }
}

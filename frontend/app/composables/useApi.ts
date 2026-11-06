// app/composables/useApi.ts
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
    credentials: 'include' as RequestCredentials,
  }

  return {
    get: <T>(path: string, options = {}) => 
      $fetch<T>(`${base}${path}`, { ...defaults, ...options, method: 'GET' }),
      
    post: <T>(path: string, body: unknown, options = {}) =>
      $fetch<T>(`${base}${path}`, { ...defaults, ...options, method: 'POST', body }),
      
    put: <T>(path: string, body: unknown, options = {}) =>
      $fetch<T>(`${base}${path}`, { ...defaults, ...options, method: 'PUT', body }),
      
    patch: <T>(path: string, body: unknown, options = {}) =>
      $fetch<T>(`${base}${path}`, { ...defaults, ...options, method: 'PATCH', body }),
      
    del: <T>(path: string, options = {}) => 
      $fetch<T>(`${base}${path}`, { ...defaults, ...options, method: 'DELETE' })
  }
}
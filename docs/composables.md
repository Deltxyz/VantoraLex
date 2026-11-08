## Sistema de Comunicación API & Auth (Frontend)

Disponemos de composables globales para la comunicación con el backend (`apiBase`) y la gestión de sesión de usuario. No usar `$fetch` o `useFetch` nativo directamente para llamadas a la API; usa siempre estos composables.

### 1. `useApi()`
Para llamadas HTTP a la API desde métodos, acciones de Pinia o lógica de cliente. Las credenciales (`credentials: 'include'`) van por defecto.

* Métodos disponibles:
  * `api.get<T>(path)`
  * `api.post<T>(path, body)`
  * `api.postForm<T>(path, formData)`
  * `api.put<T>(path, body)`
  * `api.patch<T>(path, body)`
  * `api.del<T>(path)`

Ejemplo de uso:
```typescript
const api = useApi()
const usuarios = await api.get<Usuario[]>('/usuarios')

```

### 2. `useAuth()`

Gestiona el estado global de autenticación del usuario actual.

* Estado reactivo:
* `user`: `Ref<AuthUser | null>` (usuario autenticado + `estudio_id` y `estudio_nombre`)
* `isAuthenticated`: `ComputedRef<boolean>` (Si hay sesión activa)


* Métodos:
* `fetchUser()`: Carga el usuario actual (`/auth/me`) y actualiza el estado.
* `login(credentials)`: Hace POST a `/auth/login` y luego ejecuta `fetchUser()`.
* `register(payload)`: Crea un estudio nuevo y su administrador (`/auth/register`) y ejecuta `fetchUser()`.
* `updateProfile(payload)`: Actualiza nombres y apellidos propios (`PATCH /auth/me`) y refresca el estado.
* `changePassword(payload)`: Cambia la contraseña propia (`PATCH /auth/me`) exigiendo la actual y refresca el estado.
* `logout()`: Cierra sesión (`/auth/logout`) y limpia el estado a `null`.


Ejemplo de uso:

```typescript
const { login, isAuthenticated, user } = useAuth()

await login({ username: 'admin', password: '123' })
if (isAuthenticated.value) {
  console.log(user.value?.nombres, user.value?.estudio_nombre)
}

```

Para registrar un estudio nuevo:

```typescript
const { register } = useAuth()

await register({
  nombre_estudio: 'Estudio Jurídico Pérez',
  nombres: 'Ana',
  apellidos: 'Pérez',
  username: 'aperez',
  password: 'secreto123'
})
```

# Reglas
* Está prohibido usar `$fetch` o `useFetch` de Nuxt de manera directa en los componentes o vistas para llamar al backend. Debes utilizar obligatoriamente los composables globales creados para este fin.

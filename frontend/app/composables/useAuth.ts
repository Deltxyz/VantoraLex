// app/composables/useAuth.ts
import type {
  AuthUser,
  PasswordUpdatePayload,
  PerfilUpdatePayload,
  RegistroPayload
} from '~/types'

export const useAuth = () => {
  const user = useState<AuthUser | null>('auth.user', () => null)
  const isAuthenticated = computed(() => !!user.value)

  // Usamos nuestro composable personalizado
  const api = useApi()

  const fetchUser = async () => {
    try {
      // Ya no necesitas poner credentials: 'include' ni la URL completa
      user.value = await api.get<AuthUser>('/auth/me')
    } catch {
      console.log('No se pudo autenticar')
      user.value = null
    }
  }

  const login = async (credentials: { username: string, password: string }) => {
    await api.post('/auth/login', credentials)
    await fetchUser()
  }

  const register = async (payload: RegistroPayload) => {
    await api.post('/auth/register', payload)
    await fetchUser()
  }

  const updateProfile = async (payload: PerfilUpdatePayload) => {
    user.value = await api.patch<AuthUser, PerfilUpdatePayload>(
      '/auth/me',
      payload
    )
    return user.value
  }

  const changePassword = async (payload: PasswordUpdatePayload) => {
    user.value = await api.patch<AuthUser, PasswordUpdatePayload>(
      '/auth/me',
      payload
    )
    return user.value
  }

  const logout = async () => {
    await api.post('/auth/logout', {}) // o un método post sin body si lo prefieres
    user.value = null
  }

  return {
    user,
    isAuthenticated,
    fetchUser,
    login,
    register,
    updateProfile,
    changePassword,
    logout
  }
}

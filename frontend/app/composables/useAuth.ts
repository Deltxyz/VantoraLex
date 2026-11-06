// app/composables/useAuth.ts
import type { UsuarioSistema } from '~/types'

export const useAuth = () => {
  const user = useState<UsuarioSistema | null>('auth.user', () => null)
  const isAuthenticated = computed(() => !!user.value)
  
  // Usamos nuestro composable personalizado
  const api = useApi()

  const fetchUser = async () => {
    try {
      // Ya no necesitas poner credentials: 'include' ni la URL completa
      user.value = await api.get<UsuarioSistema>('/auth/me')
    } catch {
      console.log('No se pudo autenticar')
      user.value = null
    }
  }

  const login = async (credentials: { username: string; password: string }) => {
    await api.post('/auth/login', credentials)
    await fetchUser()
  }

  const logout = async () => {
    await api.post('/auth/logout', {}) // o un método post sin body si lo prefieres
    user.value = null
  }

  return { user, isAuthenticated, fetchUser, login, logout }
}
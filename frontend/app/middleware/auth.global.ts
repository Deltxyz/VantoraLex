// middleware/auth.global.ts
export default defineNuxtRouteMiddleware(async (to) => {
  const publicRoutes = ['/login', '/register', '/', '/privacidad', '/terminos', '/contacto']
  if (publicRoutes.includes(to.path)) return

  const { user, isAuthenticated, fetchUser } = useAuth()

  if (!user.value) await fetchUser()
  if (!isAuthenticated.value) {
    return navigateTo({ path: '/login', query: { redirect: to.fullPath } })
  }

  // Obtenemos los roles requeridos desde la meta de la página actual
  const requiredRoles = to.meta.roles as string[] | null | undefined

  // Si la página define roles específicos, validamos
  if (requiredRoles && requiredRoles.length > 0) {
    if (!user.value?.role || !requiredRoles.includes(user.value.role)) {
      // Redirigir al home o mostrar un error 403
      return navigateTo('/home')
    }
  }
})

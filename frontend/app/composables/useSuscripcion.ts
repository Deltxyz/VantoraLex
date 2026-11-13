// app/composables/useSuscripcion.ts
import type { Suscripcion } from '~/types'

export const useSuscripcion = () => {
  const resumen = useState<Suscripcion | null>('suscripcion.resumen', () => null)
  const cargando = ref(false)
  const api = useApi()

  const cargar = async (forzar = false) => {
    if (cargando.value) return
    if (resumen.value && !forzar) return

    cargando.value = true
    try {
      resumen.value = await api.get<Suscripcion>('/suscripcion/')
    } catch {
      // Sin suscripción configurada o sesión aún no lista: no bloqueamos la UI.
      resumen.value = null
    } finally {
      cargando.value = false
    }
  }

  const bloqueado = computed(() => resumen.value?.bloqueado === true)

  return {
    resumen,
    bloqueado,
    cargando,
    cargar
  }
}

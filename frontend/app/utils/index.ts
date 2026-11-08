import type {
  ActuacionTipo,
  AuditoriaAccion,
  ComprobanteTipo,
  Honorario,
  HonorarioEstado,
  NotificacionSinoeEstado,
  NotificacionSinoeTipo,
  PagoMetodo,
  PlantillaTipo,
  PlazoPrioridad,
  PlazoTipo
} from '~/types'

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

/** Formatea una fecha ISO (YYYY-MM-DD) sin desfase por zona horaria. */
export function formatFecha(fecha: string | null): string {
  if (!fecha) return '—'
  return new Date(`${fecha}T00:00:00`).toLocaleDateString('es-PE', {
    day: '2-digit',
    month: 'short',
    year: 'numeric'
  })
}

export function formatFechaHora(fecha: string): string {
  return new Date(fecha).toLocaleString('es-PE', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })
}

/** Formatea un monto en soles peruanos. */
export function formatMoneda(
  monto: number | string | null | undefined
): string {
  if (monto === null || monto === undefined || monto === '') return '—'
  const valor = Number(monto)
  if (!Number.isFinite(valor)) return '—'
  return new Intl.NumberFormat('es-PE', {
    style: 'currency',
    currency: 'PEN',
    minimumFractionDigits: 2
  }).format(valor)
}

export function honorarioColor(
  estado: HonorarioEstado
): 'error' | 'warning' | 'info' | 'success' {
  switch (estado) {
    case 'vencido':
      return 'error'
    case 'parcial':
      return 'info'
    case 'pagado':
      return 'success'
    default:
      return 'warning'
  }
}

export function honorarioLabel(estado: HonorarioEstado): string {
  switch (estado) {
    case 'vencido':
      return 'Vencido'
    case 'parcial':
      return 'Parcial'
    case 'pagado':
      return 'Pagado'
    default:
      return 'Pendiente'
  }
}

export function honorarioDiasLabel(
  honorario: Pick<Honorario, 'estado' | 'dias_restantes' | 'dias_vencido'>
): string {
  if (honorario.estado === 'pagado') return 'Pagado'
  if (honorario.dias_vencido > 0) {
    return `Vencido hace ${honorario.dias_vencido} d.`
  }
  if (honorario.dias_restantes === 0) return 'Vence hoy'
  return `Faltan ${honorario.dias_restantes} d.`
}

export function comprobanteLabel(tipo: ComprobanteTipo): string {
  switch (tipo) {
    case 'boleta':
      return 'Boleta'
    case 'factura':
      return 'Factura'
    case 'recibo_honorarios':
      return 'Recibo por honorarios'
    case 'otro':
      return 'Otro'
    default:
      return 'Sin comprobante'
  }
}

export function metodoLabel(metodo: PagoMetodo): string {
  switch (metodo) {
    case 'transferencia':
      return 'Transferencia'
    case 'yape':
      return 'Yape'
    case 'plin':
      return 'Plin'
    case 'tarjeta':
      return 'Tarjeta'
    case 'cheque':
      return 'Cheque'
    case 'otro':
      return 'Otro'
    default:
      return 'Efectivo'
  }
}

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes || bytes <= 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function notificacionTipoLabel(tipo: NotificacionSinoeTipo): string {
  switch (tipo) {
    case 'resolucion':
      return 'Resolución'
    case 'auto':
      return 'Auto'
    case 'sentencia':
      return 'Sentencia'
    case 'decreto':
      return 'Decreto'
    case 'otro':
      return 'Otro'
    default:
      return 'Cédula de notificación'
  }
}

export function notificacionTipoColor(
  tipo: NotificacionSinoeTipo
): 'error' | 'warning' | 'info' | 'neutral' | 'success' | 'primary' {
  switch (tipo) {
    case 'sentencia':
      return 'error'
    case 'resolucion':
    case 'auto':
      return 'info'
    case 'decreto':
      return 'warning'
    default:
      return 'neutral'
  }
}

export function notificacionEstadoLabel(
  estado: NotificacionSinoeEstado
): string {
  switch (estado) {
    case 'procesada':
      return 'Procesada'
    case 'archivada':
      return 'Archivada'
    default:
      return 'Pendiente'
  }
}

export function notificacionEstadoColor(
  estado: NotificacionSinoeEstado
): 'error' | 'warning' | 'info' | 'neutral' | 'success' {
  switch (estado) {
    case 'procesada':
      return 'success'
    case 'archivada':
      return 'neutral'
    default:
      return 'warning'
  }
}

export function plazoColor(
  prioridad: PlazoPrioridad
): 'error' | 'warning' | 'info' | 'neutral' | 'success' {
  switch (prioridad) {
    case 'vencido':
      return 'error'
    case 'critico':
      return 'warning'
    case 'proximo':
      return 'info'
    case 'cumplido':
      return 'success'
    default:
      return 'neutral'
  }
}

export function plazoLabel(prioridad: PlazoPrioridad): string {
  switch (prioridad) {
    case 'vencido':
      return 'Vencido'
    case 'critico':
      return 'Crítico'
    case 'proximo':
      return 'Próximo'
    case 'cumplido':
      return 'Cumplido'
    default:
      return 'Al día'
  }
}

export function diasLabel(dias: number, estado: string): string {
  if (estado === 'cumplido') return 'Cumplido'
  if (dias < 0) return `Vencido hace ${Math.abs(dias)} d.`
  if (dias === 0) return 'Vence hoy'
  return `Faltan ${dias} d.`
}

export function tipoLabel(tipo: PlazoTipo): string {
  switch (tipo) {
    case 'apelacion':
      return 'Apelación'
    case 'contestacion':
      return 'Contestación'
    case 'demanda':
      return 'Demanda'
    case 'audiencia':
      return 'Audiencia'
    default:
      return 'Otro'
  }
}

export function actuacionLabel(tipo: ActuacionTipo): string {
  switch (tipo) {
    case 'demanda':
      return 'Demanda'
    case 'contestacion':
      return 'Contestación'
    case 'escrito':
      return 'Escrito'
    case 'resolucion':
      return 'Resolución'
    case 'audiencia':
      return 'Audiencia'
    case 'notificacion':
      return 'Notificación'
    default:
      return 'Otro'
  }
}

export function actuacionColor(
  tipo: ActuacionTipo
): 'error' | 'warning' | 'info' | 'neutral' | 'success' | 'primary' {
  switch (tipo) {
    case 'resolucion':
      return 'info'
    case 'notificacion':
      return 'warning'
    case 'audiencia':
      return 'primary'
    case 'demanda':
    case 'contestacion':
      return 'success'
    default:
      return 'neutral'
  }
}

export function actuacionIcon(tipo: ActuacionTipo): string {
  switch (tipo) {
    case 'demanda':
      return 'i-lucide-file-text'
    case 'contestacion':
      return 'i-lucide-file-reply'
    case 'escrito':
      return 'i-lucide-pen-line'
    case 'resolucion':
      return 'i-lucide-gavel'
    case 'audiencia':
      return 'i-lucide-users'
    case 'notificacion':
      return 'i-lucide-mail'
    default:
      return 'i-lucide-circle-dot'
  }
}

export function auditoriaLabel(accion: AuditoriaAccion): string {
  switch (accion) {
    case 'crear':
      return 'Creó'
    case 'actualizar':
      return 'Actualizó'
    case 'eliminar':
      return 'Eliminó'
    case 'login':
      return 'Inició sesión'
    default:
      return 'Login fallido'
  }
}

export function auditoriaColor(
  accion: AuditoriaAccion
): 'error' | 'warning' | 'info' | 'neutral' | 'success' {
  switch (accion) {
    case 'crear':
      return 'success'
    case 'actualizar':
      return 'info'
    case 'eliminar':
      return 'error'
    case 'login_fallido':
      return 'warning'
    default:
      return 'neutral'
  }
}

export function entidadLabel(entidad: string): string {
  switch (entidad) {
    case 'estudio':
      return 'Estudio'
    case 'usuario':
      return 'Usuario'
    case 'rol':
      return 'Rol'
    case 'expediente':
      return 'Expediente'
    case 'plazo':
      return 'Plazo'
    case 'actuacion':
      return 'Actuación'
    case 'honorario':
      return 'Honorario'
    case 'pago':
      return 'Pago'
    case 'notificacion_sinoe':
      return 'Buzón SINOE'
    case 'plantilla_escrito':
      return 'Plantilla'
    case 'expediente_importacion':
      return 'Importación CSV'
    case 'notificacion':
      return 'Recordatorio'
    case 'sesion':
      return 'Sesión'
    default:
      return entidad
  }
}

export function plantillaTipoLabel(tipo: PlantillaTipo): string {
  switch (tipo) {
    case 'demanda':
      return 'Demanda'
    case 'contestacion':
      return 'Contestación'
    case 'resolucion':
      return 'Resolución'
    case 'carta':
      return 'Carta'
    case 'otro':
      return 'Otro'
    default:
      return 'Escrito'
  }
}

/**
 * Dispara la descarga de un archivo servido por la API. Las cookies viajan
 * solas porque la URL es del mismo origen (o del API configurado).
 */
export function descargarArchivo(url: string): void {
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.rel = 'noopener'
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
}

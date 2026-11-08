// app/types/index.d.ts

export interface Rol {
  id: number
  name: string
}

export interface UsuarioSistema {
  id: number
  username: string
  nombres: string
  apellidos: string
  role_id: number
  role: string | null
  is_active: boolean
  estudio_id: number
}

export interface AuthUser {
  id: number
  username: string
  nombres: string
  apellidos: string
  role_id: number
  role: string
  is_active: boolean
  estudio_id: number
  estudio_nombre: string
}

export interface RegistroPayload {
  nombre_estudio: string
  username: string
  nombres: string
  apellidos: string
  password: string
}

export interface PerfilUpdatePayload {
  nombres: string
  apellidos: string
}

export interface PasswordUpdatePayload {
  current_password: string
  new_password: string
}

export type ClienteTipoDocumento = 'DNI' | 'RUC' | 'CE' | 'PASAPORTE' | 'OTRO'

export interface Cliente {
  id: number
  nombre: string
  tipo_documento: ClienteTipoDocumento
  numero_documento: string | null
  telefono: string
  email: string
  direccion: string
  notas: string
  expedientes_count: number
  expedientes_activos: number
  created_at: string
  updated_at: string
}

export interface ClientePayload {
  nombre: string
  tipo_documento?: ClienteTipoDocumento
  numero_documento?: string | null
  telefono?: string
  email?: string
  direccion?: string
  notas?: string
}

export type ExpedienteEstado = 'activo' | 'archivado'

export interface Expediente {
  id: number
  codigo: string
  cliente_id: number
  cliente: string
  cliente_documento: string | null
  materia: string
  juzgado: string
  estado: ExpedienteEstado
  plazos_pendientes: number
  proximo_vencimiento: string | null
  created_at: string
  updated_at: string
}

export interface ExpedientePayload {
  codigo: string
  cliente_id: number
  materia: string
  juzgado: string
  estado: ExpedienteEstado
}

export type PlazoTipo = 'apelacion' | 'contestacion' | 'demanda' | 'audiencia' | 'otro'
export type PlazoEstado = 'pendiente' | 'cumplido'
export type PlazoPrioridad = 'vencido' | 'critico' | 'proximo' | 'normal' | 'cumplido'

export interface Plazo {
  id: number
  estudio_id: number
  expediente_id: number
  expediente_codigo: string
  expediente_cliente: string
  descripcion: string
  tipo: PlazoTipo
  fecha_vencimiento: string
  estado: PlazoEstado
  responsable_id: number | null
  responsable: string | null
  dias_restantes: number
  prioridad: PlazoPrioridad
  created_at: string
  updated_at: string
}

export type NotificacionTipo = 'resumen_diario' | 'resumen_semanal'

export interface NotificacionPlazo {
  id: number
  descripcion: string
  fecha_vencimiento: string
  prioridad: PlazoPrioridad
  dias_restantes: number
  expediente_id: number
  expediente_codigo: string
  expediente_cliente: string
}

export interface Notificacion {
  id: number
  tipo: NotificacionTipo
  titulo: string
  detalle: string
  fecha_referencia: string
  leida: boolean
  plazos: NotificacionPlazo[]
  created_at: string
}

export interface Responsable {
  id: number
  nombres: string
  apellidos: string
  role: string
}

export type ActuacionTipo
  = | 'demanda'
    | 'contestacion'
    | 'escrito'
    | 'resolucion'
    | 'audiencia'
    | 'notificacion'
    | 'otro'

export interface Actuacion {
  id: number
  estudio_id: number
  expediente_id: number
  expediente_codigo: string
  expediente_cliente: string
  fecha: string
  tipo: ActuacionTipo
  descripcion: string
  responsable_id: number | null
  responsable: string | null
  created_at: string
  updated_at: string
}

export type AuditoriaAccion
  = | 'crear'
    | 'actualizar'
    | 'eliminar'
    | 'login'
    | 'login_fallido'

export interface Auditoria {
  id: number
  user_id: number | null
  username: string
  accion: AuditoriaAccion
  entidad: string
  entidad_id: number | null
  detalle: string
  created_at: string
}

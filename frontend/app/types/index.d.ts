// app/types/index.d.ts
import type { AvatarProps } from '@nuxt/ui'

export type UserStatus = 'subscribed' | 'unsubscribed' | 'bounced'
export type SaleStatus = 'paid' | 'failed' | 'refunded'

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

export type ExpedienteEstado = 'activo' | 'archivado'

export interface Expediente {
  id: number
  codigo: string
  cliente: string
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
  cliente: string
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

export interface User {
  id: number
  name: string
  email: string
  avatar?: AvatarProps
  status: UserStatus
  location: string
}

export interface Mail {
  id: number
  unread?: boolean
  from: User
  subject: string
  body: string
  date: string
}

export interface Member {
  name: string
  username: string
  role: 'member' | 'owner'
  avatar: AvatarProps
}

export interface Stat {
  title: string
  icon: string
  value: number | string
  variation: number
  formatter?: (value: number) => string
}

export interface Sale {
  id: string
  date: string
  status: SaleStatus
  email: string
  amount: number
}

export interface Notification {
  id: number
  unread?: boolean
  sender: User
  body: string
  date: string
}

export type Period = 'daily' | 'weekly' | 'monthly'

export interface Range {
  start: Date
  end: Date
}

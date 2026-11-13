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
  is_platform_admin: boolean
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

export type HonorarioEstado = 'pendiente' | 'parcial' | 'pagado' | 'vencido'
export type ComprobanteTipo
  = | 'ninguno'
    | 'boleta'
    | 'factura'
    | 'recibo_honorarios'
    | 'otro'
export type PagoMetodo
  = | 'efectivo'
    | 'transferencia'
    | 'yape'
    | 'plin'
    | 'tarjeta'
    | 'cheque'
    | 'otro'

export interface Honorario {
  id: number
  estudio_id: number
  cliente_id: number
  cliente: string
  expediente_id: number | null
  expediente_codigo: string | null
  concepto: string
  monto_total: number
  monto_pagado: number
  saldo: number
  fecha_emision: string
  fecha_vencimiento: string
  dias_restantes: number
  dias_vencido: number
  estado: HonorarioEstado
  pagos_count: number
  comprobante_tipo: ComprobanteTipo
  comprobante_numero: string | null
  notas: string
  created_at: string
  updated_at: string
}

export interface HonorarioPayload {
  cliente_id: number
  expediente_id?: number | null
  concepto: string
  monto_total: number
  fecha_emision: string
  fecha_vencimiento: string
  comprobante_tipo: ComprobanteTipo
  comprobante_numero?: string | null
  notas: string
}

export interface Pago {
  id: number
  estudio_id: number
  honorario_id: number
  fecha: string
  monto: number
  metodo: PagoMetodo
  referencia: string
  comprobante_tipo: ComprobanteTipo
  comprobante_numero: string | null
  notas: string
  registrado_por: number | null
  registrado_por_nombre: string | null
  created_at: string
}

export interface PagoPayload {
  fecha: string
  monto: number
  metodo: PagoMetodo
  referencia?: string
  comprobante_tipo: ComprobanteTipo
  comprobante_numero?: string | null
  notas?: string
}

export interface HonorarioResumen {
  total_facturado: number
  total_cobrado: number
  total_por_cobrar: number
  total_vencido: number
  cuentas_pendientes: number
  cuentas_vencidas: number
  cuentas_pagadas: number
}

export interface IngresoPeriodo {
  periodo: string
  monto: number
  pagos: number
}

export interface IngresoMetodo {
  metodo: PagoMetodo
  monto: number
  pagos: number
}

export interface ReporteIngresos {
  desde: string | null
  hasta: string | null
  agrupacion: 'dia' | 'mes'
  total_cobrado: number
  total_pagos: number
  por_periodo: IngresoPeriodo[]
  por_metodo: IngresoMetodo[]
  total_facturado: number
  total_por_cobrar: number
  total_vencido: number
  cuentas_pendientes: number
  cuentas_vencidas: number
}

export type NotificacionSinoeTipo
  = | 'cedula'
    | 'resolucion'
    | 'auto'
    | 'sentencia'
    | 'decreto'
    | 'otro'
export type NotificacionSinoeEstado = 'pendiente' | 'procesada' | 'archivada'

export interface NotificacionSinoe {
  id: number
  estudio_id: number
  expediente_id: number
  expediente_codigo: string
  expediente_cliente: string
  titulo: string
  tipo: NotificacionSinoeTipo
  fecha_notificacion: string
  texto: string
  archivo_nombre: string | null
  archivo_tamano: number | null
  archivo_mime: string | null
  tiene_archivo: boolean
  actuacion_id: number | null
  plazo_id: number | null
  archivada: boolean
  estado: NotificacionSinoeEstado
  registrado_por: number | null
  registrado_por_nombre: string | null
  created_at: string
  updated_at: string
}

export interface NotificacionSinoePayload {
  expediente_id: number
  titulo: string
  tipo: NotificacionSinoeTipo
  fecha_notificacion: string
  texto: string
  archivada?: boolean
}

export interface NotificacionSinoeResumen {
  total: number
  pendientes: number
  procesadas: number
  archivadas: number
  con_archivo: number
}

export interface ConversionActuacion {
  fecha?: string
  tipo: ActuacionTipo
  descripcion?: string
  responsable_id?: number | null
}

export interface ConversionPlazo {
  descripcion?: string
  tipo: PlazoTipo
  fecha_vencimiento: string
  responsable_id?: number | null
}

export interface NotificacionSinoeConvertirPayload {
  crear_actuacion: boolean
  actuacion?: ConversionActuacion
  crear_plazo: boolean
  plazo?: ConversionPlazo
}

export type RecursoExportable
  = | 'expedientes'
    | 'clientes'
    | 'plazos'
    | 'honorarios'
export type FormatoExportacion = 'xlsx' | 'pdf'

export interface BusquedaExpediente {
  id: number
  codigo: string
  cliente: string
  cliente_documento: string | null
  materia: string
  juzgado: string
  estado: ExpedienteEstado
}

export interface BusquedaCliente {
  id: number
  nombre: string
  tipo_documento: ClienteTipoDocumento
  numero_documento: string | null
  telefono: string
  email: string
  expedientes_count: number
}

export interface BusquedaResultados {
  termino: string
  expedientes: BusquedaExpediente[]
  clientes: BusquedaCliente[]
}

export interface ImportacionError {
  fila: number
  mensaje: string
}

export interface ImportacionResultado {
  total: number
  creados: number
  omitidos: number
  errores: ImportacionError[]
}

export type PlantillaTipo
  = | 'demanda'
    | 'contestacion'
    | 'escrito'
    | 'resolucion'
    | 'carta'
    | 'otro'

export interface PlantillaEscrito {
  id: number
  estudio_id: number
  nombre: string
  tipo: PlantillaTipo
  contenido: string
  is_active: boolean
  created_by: number | null
  created_by_nombre: string | null
  created_at: string
  updated_at: string
}

export interface PlantillaPayload {
  nombre: string
  tipo: PlantillaTipo
  contenido: string
  is_active: boolean
}

export interface PlantillaVariable {
  clave: string
  descripcion: string
}

export interface PlantillaGenerada {
  plantilla_id: number
  nombre: string
  expediente_id: number | null
  contenido: string
}

export type SuscripcionEstado
  = | 'trial'
    | 'activa'
    | 'vencida'
    | 'suspendida'
    | 'cancelada'

export interface Plan {
  id: number
  codigo: string
  nombre: string
  descripcion: string
  precio_mensual: number
  limite_usuarios: number | null
  limite_expedientes: number | null
  limite_almacenamiento_mb: number | null
  is_active?: boolean
  orden?: number
}

export interface SuscripcionUso {
  usuarios: number
  usuarios_limite: number | null
  expedientes: number
  expedientes_limite: number | null
  almacenamiento_mb: number
  almacenamiento_limite_mb: number | null
}

export interface Suscripcion {
  plan: Plan
  estado: SuscripcionEstado
  estado_efectivo: SuscripcionEstado
  bloqueado: boolean
  dias_restantes: number | null
  trial_inicio: string | null
  trial_fin: string | null
  periodo_inicio: string | null
  periodo_fin: string | null
  uso: SuscripcionUso
}

export interface PagoSuscripcion {
  id: number
  monto: number
  moneda: string
  meses: number
  metodo: string
  referencia: string
  periodo_inicio: string
  periodo_fin: string
  estado: string
  notas: string
  created_at: string
}

export interface PlataformaEstudio {
  estudio_id: number
  estudio_nombre: string
  estudio_activo: boolean
  suscripcion_id: number | null
  plan_id: number | null
  plan_codigo: string | null
  plan_nombre: string | null
  estado: SuscripcionEstado | null
  estado_efectivo: SuscripcionEstado | null
  bloqueado: boolean
  dias_restantes: number | null
  trial_fin: string | null
  periodo_fin: string | null
  usuarios: number
  expedientes: number
  almacenamiento_mb: number
}

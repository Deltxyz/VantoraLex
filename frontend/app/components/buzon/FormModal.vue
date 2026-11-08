<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type {
  Expediente,
  NotificacionSinoe,
  NotificacionSinoeTipo
} from '~/types'

const props = defineProps<{
  notificacion?: NotificacionSinoe
  expedienteId?: number
}>()

const emit = defineEmits<{ saved: [notificacion: NotificacionSinoe] }>()

const api = useApi()
const toast = useToast()
const open = defineModel<boolean>('open', { default: false })

function hoyISO(): string {
  const hoy = new Date()
  const mes = String(hoy.getMonth() + 1).padStart(2, '0')
  const dia = String(hoy.getDate()).padStart(2, '0')
  return `${hoy.getFullYear()}-${mes}-${dia}`
}

const schema = z.object({
  expediente_id: z.number({ message: 'Selecciona un expediente' }),
  tipo: z.enum([
    'cedula',
    'resolucion',
    'auto',
    'sentencia',
    'decreto',
    'otro'
  ]),
  titulo: z.string().min(3, 'Describe el documento').max(200),
  fecha_notificacion: z.string().regex(
    /^\d{4}-\d{2}-\d{2}$/,
    'Selecciona una fecha'
  ),
  texto: z.string().max(50000).optional()
})
type Schema = z.output<typeof schema>

const cargando = ref(false)
const guardando = ref(false)
const expedientes = ref<Expediente[]>([])
const archivo = ref<File | null>(null)

const state = reactive<Partial<Schema>>({
  tipo: 'cedula',
  fecha_notificacion: hoyISO(),
  texto: ''
})

const tipoItems: { label: string, value: NotificacionSinoeTipo }[] = [
  { label: 'Cédula de notificación', value: 'cedula' },
  { label: 'Resolución', value: 'resolucion' },
  { label: 'Auto', value: 'auto' },
  { label: 'Sentencia', value: 'sentencia' },
  { label: 'Decreto', value: 'decreto' },
  { label: 'Otro', value: 'otro' }
]

const expedienteItems = computed(() =>
  expedientes.value.map(expediente => ({
    label: `${expediente.codigo} · ${expediente.cliente}`,
    value: expediente.id,
    description: expediente.materia
  }))
)

const esEdicion = computed(() => Boolean(props.notificacion))
const expedienteBloqueado = computed(() =>
  Boolean(
    props.notificacion
    && (props.notificacion.actuacion_id || props.notificacion.plazo_id)
  )
)

function reiniciar() {
  state.expediente_id = props.expedienteId
  state.tipo = 'cedula'
  state.titulo = ''
  state.fecha_notificacion = hoyISO()
  state.texto = ''
  archivo.value = null
}

function cargarDesdeNotificacion(notificacion: NotificacionSinoe) {
  state.expediente_id = notificacion.expediente_id
  state.tipo = notificacion.tipo
  state.titulo = notificacion.titulo
  state.fecha_notificacion = notificacion.fecha_notificacion
  state.texto = notificacion.texto
  archivo.value = null
}

async function cargarExpedientes() {
  cargando.value = true
  try {
    expedientes.value = await api.get<Expediente[]>('/expedientes/')
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudieron cargar los expedientes'),
      color: 'error'
    })
  } finally {
    cargando.value = false
  }
}

watch(open, async (abierto) => {
  if (!abierto) return
  if (props.notificacion) cargarDesdeNotificacion(props.notificacion)
  else reiniciar()
  await cargarExpedientes()
})

async function onSubmit(event: FormSubmitEvent<Schema>) {
  const texto = event.data.texto?.trim() ?? ''
  if (!esEdicion.value && !archivo.value && !texto) {
    toast.add({
      title: 'Falta el documento',
      description: 'Sube un PDF o pega el texto de la notificación.',
      color: 'warning'
    })
    return
  }

  guardando.value = true
  try {
    let guardada: NotificacionSinoe
    if (props.notificacion) {
      guardada = await api.patch<NotificacionSinoe>(
        `/notificaciones/${props.notificacion.id}`,
        {
          expediente_id: event.data.expediente_id,
          tipo: event.data.tipo,
          titulo: event.data.titulo.trim(),
          fecha_notificacion: event.data.fecha_notificacion,
          texto
        }
      )
    } else {
      const form = new FormData()
      form.append('expediente_id', String(event.data.expediente_id))
      form.append('tipo', event.data.tipo)
      form.append('titulo', event.data.titulo.trim())
      form.append('fecha_notificacion', event.data.fecha_notificacion)
      form.append('texto', texto)
      if (archivo.value) form.append('archivo', archivo.value)
      guardada = await api.postForm<NotificacionSinoe>('/notificaciones/', form)
    }

    toast.add({
      title: esEdicion.value
        ? 'Notificación actualizada'
        : 'Notificación registrada',
      description: `${guardada.expediente_codigo} · ${guardada.titulo}`,
      color: 'success'
    })
    emit('saved', guardada)
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo guardar la notificación'),
      color: 'error'
    })
  } finally {
    guardando.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="esEdicion ? 'Editar notificación' : 'Registrar notificación SINOE/CEJ'"
    description="Sube el PDF o pega el texto. Luego podrás convertirlo en actuación y/o plazo."
  >
    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Expediente" name="expediente_id">
          <USelectMenu
            v-model="state.expediente_id"
            :items="expedienteItems"
            value-key="value"
            search-input
            placeholder="Busca un expediente"
            class="w-full"
            :loading="cargando"
            :disabled="expedienteBloqueado"
          />
          <template #hint>
            <span v-if="expedienteBloqueado" class="text-xs text-muted">
              Ya generó una actuación o un plazo; el expediente no se puede
              cambiar.
            </span>
          </template>
        </UFormField>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField label="Tipo de documento" name="tipo">
            <USelect v-model="state.tipo" :items="tipoItems" class="w-full" />
          </UFormField>
          <UFormField label="Fecha de la notificación" name="fecha_notificacion">
            <UInput
              v-model="state.fecha_notificacion"
              type="date"
              class="w-full"
            />
          </UFormField>
        </div>

        <UFormField label="Título" name="titulo">
          <UInput
            v-model="state.titulo"
            class="w-full"
            placeholder="Ej. Resolución N° 12 que corre traslado de la demanda"
          />
        </UFormField>

        <UFormField
          v-if="!esEdicion"
          label="PDF de la notificación"
          name="archivo"
        >
          <UFileUpload
            v-model="archivo"
            accept="application/pdf,.pdf"
            :multiple="false"
            label="Arrastra el PDF o haz clic para seleccionarlo"
            description="Máximo 15 MB. También puedes pegar el texto debajo."
            class="w-full"
          />
        </UFormField>

        <UAlert
          v-else-if="notificacion?.tiene_archivo"
          color="neutral"
          variant="subtle"
          icon="i-lucide-paperclip"
          :title="`PDF adjunto: ${notificacion.archivo_nombre}`"
          description="Para reemplazar el archivo, elimina esta notificación y regístrala de nuevo."
        />

        <UFormField label="Texto de la notificación" name="texto">
          <UTextarea
            v-model="state.texto"
            class="w-full"
            :rows="7"
            placeholder="Pega aquí el texto de la cédula o resolución"
          />
        </UFormField>

        <div class="flex justify-end gap-2">
          <UButton
            label="Cancelar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton
            :label="esEdicion ? 'Guardar' : 'Registrar'"
            color="primary"
            type="submit"
            :loading="guardando"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

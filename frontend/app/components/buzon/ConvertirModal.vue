<script setup lang="ts">
import type {
  NotificacionSinoe,
  NotificacionSinoeConvertirPayload,
  PlazoTipo,
  Responsable
} from '~/types'

const props = defineProps<{
  notificacion: NotificacionSinoe
}>()

const emit = defineEmits<{ saved: [notificacion: NotificacionSinoe] }>()

const api = useApi()
const toast = useToast()
const open = defineModel<boolean>('open', { default: false })

const guardando = ref(false)
const cargando = ref(false)
const responsables = ref<Responsable[]>([])

const crearActuacion = ref(true)
const crearPlazo = ref(false)

const actuacion = reactive({
  fecha: props.notificacion.fecha_notificacion,
  tipo: 'notificacion' as const,
  descripcion: props.notificacion.titulo,
  responsable_id: 0
})

const plazo = reactive({
  descripcion: props.notificacion.titulo,
  tipo: 'otro' as PlazoTipo,
  fecha_vencimiento: '',
  responsable_id: 0
})

const yaActuacion = computed(() => Boolean(props.notificacion.actuacion_id))
const yaPlazo = computed(() => Boolean(props.notificacion.plazo_id))
const todoConvertido = computed(() => yaActuacion.value && yaPlazo.value)

const tipoPlazoItems: { label: string, value: PlazoTipo }[] = [
  { label: 'Apelación', value: 'apelacion' },
  { label: 'Contestación', value: 'contestacion' },
  { label: 'Demanda', value: 'demanda' },
  { label: 'Audiencia', value: 'audiencia' },
  { label: 'Otro', value: 'otro' }
]

const responsableItems = computed(() => [
  { label: 'Sin asignar', value: 0 },
  ...responsables.value.map(responsable => ({
    label: `${responsable.nombres} ${responsable.apellidos} (${responsable.role})`,
    value: responsable.id
  }))
])

const tituloBoton = computed(() => {
  const partes = []
  if (crearActuacion.value && !yaActuacion.value) partes.push('actuación')
  if (crearPlazo.value && !yaPlazo.value) partes.push('plazo')
  return partes.length
    ? `Crear ${partes.join(' y ')}`
    : 'Selecciona una conversión'
})

async function cargarResponsables() {
  cargando.value = true
  try {
    responsables.value = await api.get<Responsable[]>('/usuarios/responsables')
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo cargar el personal'),
      color: 'error'
    })
  } finally {
    cargando.value = false
  }
}

watch(open, async (abierto) => {
  if (!abierto) return
  crearActuacion.value = !yaActuacion.value
  crearPlazo.value = false
  actuacion.fecha = props.notificacion.fecha_notificacion
  actuacion.descripcion = props.notificacion.titulo
  actuacion.responsable_id = 0
  plazo.descripcion = props.notificacion.titulo
  plazo.tipo = 'otro'
  plazo.fecha_vencimiento = ''
  plazo.responsable_id = 0
  await cargarResponsables()
})

async function onSubmit() {
  const pideActuacion = crearActuacion.value && !yaActuacion.value
  const pidePlazo = crearPlazo.value && !yaPlazo.value

  if (!pideActuacion && !pidePlazo) {
    toast.add({
      title: 'Nada que convertir',
      description: 'Selecciona actuación, plazo o ambos.',
      color: 'warning'
    })
    return
  }
  if (pidePlazo && !plazo.fecha_vencimiento) {
    toast.add({
      title: 'Falta el vencimiento',
      description: 'Indica la fecha de vencimiento del plazo.',
      color: 'warning'
    })
    return
  }

  const payload: NotificacionSinoeConvertirPayload = {
    crear_actuacion: pideActuacion,
    crear_plazo: pidePlazo
  }

  if (pideActuacion) {
    payload.actuacion = {
      fecha: actuacion.fecha,
      tipo: actuacion.tipo,
      descripcion: actuacion.descripcion.trim(),
      responsable_id: actuacion.responsable_id || null
    }
  }
  if (pidePlazo) {
    payload.plazo = {
      descripcion: plazo.descripcion.trim(),
      tipo: plazo.tipo,
      fecha_vencimiento: plazo.fecha_vencimiento,
      responsable_id: plazo.responsable_id || null
    }
  }

  guardando.value = true
  try {
    const actualizada = await api.post<NotificacionSinoe>(
      `/notificaciones/${props.notificacion.id}/convertir`,
      payload
    )
    toast.add({
      title: 'Notificación convertida',
      description: [
        pideActuacion ? 'Actuación registrada' : '',
        pidePlazo ? 'Plazo fatal registrado' : ''
      ].filter(Boolean).join(' · '),
      color: 'success'
    })
    emit('saved', actualizada)
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo convertir la notificación'),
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
    title="Convertir notificación"
    :description="`${notificacion.expediente_codigo} · ${notificacion.titulo}`"
  >
    <template #body>
      <div class="space-y-4">
        <UAlert
          v-if="todoConvertido"
          color="success"
          variant="subtle"
          icon="i-lucide-circle-check"
          title="Notificación procesada"
          description="Ya generó una actuación y un plazo. Puedes editar esos registros desde el expediente."
        />

        <template v-else>
          <UAlert
            v-if="yaActuacion"
            color="neutral"
            variant="subtle"
            icon="i-lucide-history"
            title="Actuación ya creada"
            description="Esta notificación ya tiene una actuación asociada."
          />
          <UAlert
            v-if="yaPlazo"
            color="neutral"
            variant="subtle"
            icon="i-lucide-alarm-clock"
            title="Plazo ya creado"
            description="Esta notificación ya tiene un plazo asociado."
          />

          <section class="rounded-lg border border-default p-3">
            <UCheckbox
              v-model="crearActuacion"
              :disabled="yaActuacion"
              label="Registrar actuación en el historial"
            />
            <div
              v-if="crearActuacion && !yaActuacion"
              class="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2"
            >
              <UFormField label="Fecha">
                <UInput v-model="actuacion.fecha" type="date" class="w-full" />
              </UFormField>
              <UFormField label="Responsable">
                <USelect
                  v-model="actuacion.responsable_id"
                  :items="responsableItems"
                  class="w-full"
                  :loading="cargando"
                />
              </UFormField>
              <UFormField label="Descripción" class="sm:col-span-2">
                <UTextarea
                  v-model="actuacion.descripcion"
                  class="w-full"
                  :rows="2"
                />
              </UFormField>
            </div>
          </section>

          <section class="rounded-lg border border-default p-3">
            <UCheckbox
              v-model="crearPlazo"
              :disabled="yaPlazo"
              label="Crear plazo fatal"
            />
            <div
              v-if="crearPlazo && !yaPlazo"
              class="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2"
            >
              <UFormField label="Fecha de vencimiento">
                <UInput
                  v-model="plazo.fecha_vencimiento"
                  type="date"
                  class="w-full"
                />
              </UFormField>
              <UFormField label="Tipo">
                <USelect
                  v-model="plazo.tipo"
                  :items="tipoPlazoItems"
                  class="w-full"
                />
              </UFormField>
              <UFormField label="Descripción" class="sm:col-span-2">
                <UInput v-model="plazo.descripcion" class="w-full" />
              </UFormField>
              <UFormField label="Responsable" class="sm:col-span-2">
                <USelect
                  v-model="plazo.responsable_id"
                  :items="responsableItems"
                  class="w-full"
                  :loading="cargando"
                />
              </UFormField>
            </div>
          </section>

          <div class="flex justify-end gap-2">
            <UButton
              label="Cancelar"
              color="neutral"
              variant="subtle"
              @click="open = false"
            />
            <UButton
              :label="tituloBoton"
              color="primary"
              :loading="guardando"
              :disabled="(!crearActuacion || yaActuacion) && (!crearPlazo || yaPlazo)"
              @click="onSubmit"
            />
          </div>
        </template>
      </div>
    </template>
  </UModal>
</template>

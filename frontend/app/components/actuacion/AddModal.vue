<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { Actuacion, Responsable } from '~/types'

const props = defineProps<{
  expedienteId: number
}>()

const api = useApi()
const toast = useToast()

function hoyISO(): string {
  const d = new Date()
  const mes = String(d.getMonth() + 1).padStart(2, '0')
  const dia = String(d.getDate()).padStart(2, '0')
  return `${d.getFullYear()}-${mes}-${dia}`
}

const schema = z.object({
  fecha: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, 'Selecciona una fecha'),
  tipo: z.enum([
    'demanda',
    'contestacion',
    'escrito',
    'resolucion',
    'audiencia',
    'notificacion',
    'otro'
  ]),
  descripcion: z.string().min(3, 'Describe la actuación').max(500),
  responsable_id: z.number().nullable().optional()
})
type Schema = z.output<typeof schema>

const open = ref(false)
const cargando = ref(false)
const state = reactive<Partial<Schema>>({
  fecha: hoyISO(),
  tipo: 'resolucion'
})

const emit = defineEmits<{ created: [actuacion: Actuacion] }>()

const responsables = ref<Responsable[]>([])

const responsableItems = computed(() =>
  responsables.value.map(r => ({
    label: `${r.nombres} ${r.apellidos} (${r.role})`,
    value: r.id
  }))
)

const tipoItems = [
  { label: 'Demanda', value: 'demanda' },
  { label: 'Contestación', value: 'contestacion' },
  { label: 'Escrito', value: 'escrito' },
  { label: 'Resolución', value: 'resolucion' },
  { label: 'Audiencia', value: 'audiencia' },
  { label: 'Notificación', value: 'notificacion' },
  { label: 'Otro', value: 'otro' }
]

async function cargarResponsables() {
  cargando.value = true
  try {
    responsables.value = await api.get<Responsable[]>('/usuarios/responsables')
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo cargar el personal del estudio'),
      color: 'error'
    })
  } finally {
    cargando.value = false
  }
}

watch(open, (isOpen) => {
  if (!isOpen) return
  state.fecha = hoyISO()
  state.tipo = 'resolucion'
  cargarResponsables()
})

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    const actuacion = await api.post<Actuacion>('/actuaciones/', {
      ...event.data,
      expediente_id: props.expedienteId,
      responsable_id: event.data.responsable_id ?? null
    })
    toast.add({
      title: 'Actuación registrada',
      description: actuacion.descripcion,
      color: 'success'
    })
    emit('created', actuacion)
    open.value = false
    state.descripcion = ''
    state.responsable_id = undefined
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo registrar la actuación'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    title="Nueva actuación"
    description="Registra el acto procesal en el historial del expediente"
  >
    <UButton label="Nueva actuación" icon="i-lucide-pen-line" color="primary" />

    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField label="Fecha" name="fecha">
            <UInput v-model="state.fecha" type="date" class="w-full" />
          </UFormField>
          <UFormField label="Tipo" name="tipo">
            <USelect v-model="state.tipo" :items="tipoItems" class="w-full" />
          </UFormField>
        </div>
        <UFormField label="Descripción" name="descripcion">
          <UTextarea
            v-model="state.descripcion"
            class="w-full"
            :rows="3"
            placeholder="Ej. Se notificó la resolución que corre traslado de la demanda"
          />
        </UFormField>
        <UFormField label="Responsable" name="responsable_id">
          <USelect
            v-model="state.responsable_id"
            :items="responsableItems"
            placeholder="Sin asignar"
            class="w-full"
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
            label="Registrar"
            color="primary"
            type="submit"
            :loading="cargando"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

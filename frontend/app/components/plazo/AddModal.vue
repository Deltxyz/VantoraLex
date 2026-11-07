<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { Expediente, Plazo, Responsable } from '~/types'

const props = defineProps<{
  expedienteId?: number
}>()

const api = useApi()
const toast = useToast()

const schema = z.object({
  expediente_id: z.number({ message: 'Selecciona un expediente' }),
  descripcion: z.string().min(3, 'Describe el acto procesal').max(200),
  tipo: z.enum(['apelacion', 'contestacion', 'demanda', 'audiencia', 'otro']),
  fecha_vencimiento: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, 'Selecciona una fecha'),
  responsable_id: z.number().nullable().optional()
})
type Schema = z.output<typeof schema>

const open = ref(false)
const cargando = ref(false)
const state = reactive<Partial<Schema>>({ tipo: 'apelacion' })

const emit = defineEmits<{ created: [plazo: Plazo] }>()

const expedientes = ref<Expediente[]>([])
const responsables = ref<Responsable[]>([])

const expedienteItems = computed(() =>
  expedientes.value.map(e => ({
    label: `${e.codigo} · ${e.cliente}`,
    value: e.id
  }))
)

const responsableItems = computed(() =>
  responsables.value.map(r => ({
    label: `${r.nombres} ${r.apellidos} (${r.role})`,
    value: r.id
  }))
)

const tipoItems = [
  { label: 'Apelación', value: 'apelacion' },
  { label: 'Contestación', value: 'contestacion' },
  { label: 'Demanda', value: 'demanda' },
  { label: 'Audiencia', value: 'audiencia' },
  { label: 'Otro', value: 'otro' }
]

async function cargarOpciones() {
  cargando.value = true
  try {
    const [exps, resps] = await Promise.all([
      api.get<Expediente[]>('/expedientes/?estado=activo'),
      api.get<Responsable[]>('/usuarios/responsables')
    ])
    expedientes.value = exps
    responsables.value = resps
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudieron cargar las opciones'),
      color: 'error'
    })
  } finally {
    cargando.value = false
  }
}

watch(open, (isOpen) => {
  if (!isOpen) return
  cargarOpciones()
  if (props.expedienteId) {
    state.expediente_id = props.expedienteId
  }
})

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    const plazo = await api.post<Plazo>('/plazos/', {
      ...event.data,
      responsable_id: event.data.responsable_id ?? null
    })
    toast.add({
      title: 'Plazo fatal registrado',
      description: `${plazo.expediente_codigo} · vence ${formatFecha(plazo.fecha_vencimiento)}`,
      color: 'success'
    })
    emit('created', plazo)
    open.value = false
    state.descripcion = ''
    state.fecha_vencimiento = undefined
    state.responsable_id = undefined
    state.expediente_id = props.expedienteId
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo registrar el plazo'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    title="Nuevo plazo fatal"
    description="Un vencimiento perdido compromete el proceso: registra la fecha exacta"
  >
    <UButton label="Nuevo plazo" icon="i-lucide-alarm-clock-plus" color="primary" />

    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Expediente" name="expediente_id">
          <USelect
            v-model="state.expediente_id"
            :items="expedienteItems"
            placeholder="Selecciona un expediente"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Acto procesal" name="descripcion">
          <UInput
            v-model="state.descripcion"
            class="w-full"
            placeholder="Ej. Apelar la sentencia"
          />
        </UFormField>
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField label="Tipo" name="tipo">
            <USelect v-model="state.tipo" :items="tipoItems" class="w-full" />
          </UFormField>
          <UFormField label="Fecha de vencimiento" name="fecha_vencimiento">
            <UInput v-model="state.fecha_vencimiento" type="date" class="w-full" />
          </UFormField>
        </div>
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

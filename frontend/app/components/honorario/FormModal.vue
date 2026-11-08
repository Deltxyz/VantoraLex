<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type {
  Cliente,
  ComprobanteTipo,
  Expediente,
  Honorario,
  HonorarioPayload
} from '~/types'

const props = defineProps<{
  honorario?: Honorario
  clienteId?: number
  expedienteId?: number
}>()

const emit = defineEmits<{ saved: [honorario: Honorario] }>()

const api = useApi()
const toast = useToast()
const open = defineModel<boolean>('open', { default: false })

function fechaISO(base: Date): string {
  const mes = String(base.getMonth() + 1).padStart(2, '0')
  const dia = String(base.getDate()).padStart(2, '0')
  return `${base.getFullYear()}-${mes}-${dia}`
}

function hoyISO(): string {
  return fechaISO(new Date())
}

function enDias(dias: number): string {
  const base = new Date()
  base.setDate(base.getDate() + dias)
  return fechaISO(base)
}

const schema = z.object({
  cliente_id: z.number({ message: 'Selecciona un cliente' }),
  expediente_id: z.number().nullable().optional(),
  concepto: z.string().min(3, 'Describe el concepto').max(200),
  monto_total: z.coerce.number().positive('El monto debe ser mayor a 0'),
  fecha_emision: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, 'Selecciona una fecha'),
  fecha_vencimiento: z.string().regex(
    /^\d{4}-\d{2}-\d{2}$/,
    'Selecciona una fecha'
  ),
  comprobante_tipo: z.enum([
    'ninguno',
    'boleta',
    'factura',
    'recibo_honorarios',
    'otro'
  ]),
  comprobante_numero: z.string().max(50).optional(),
  notas: z.string().max(500).optional()
})
type Schema = z.output<typeof schema>

const cargando = ref(false)
const guardando = ref(false)
const clientes = ref<Cliente[]>([])
const expedientes = ref<Expediente[]>([])

const state = reactive<Partial<Schema>>({
  comprobante_tipo: 'ninguno',
  fecha_emision: hoyISO(),
  fecha_vencimiento: enDias(30),
  notas: ''
})

const comprobanteItems: { label: string, value: ComprobanteTipo }[] = [
  { label: 'Sin comprobante', value: 'ninguno' },
  { label: 'Boleta', value: 'boleta' },
  { label: 'Factura', value: 'factura' },
  { label: 'Recibo por honorarios', value: 'recibo_honorarios' },
  { label: 'Otro', value: 'otro' }
]

const clienteItems = computed(() =>
  clientes.value.map(cliente => ({
    label: cliente.nombre,
    value: cliente.id,
    description: cliente.numero_documento
      ? `${cliente.tipo_documento} ${cliente.numero_documento}`
      : cliente.telefono || 'Sin documento'
  }))
)

const expedientesCliente = computed(() => {
  if (!state.cliente_id) return expedientes.value
  return expedientes.value.filter(e => e.cliente_id === state.cliente_id)
})

const expedienteItems = computed(() => [
  { label: 'Sin expediente (cuenta del cliente)', value: 0 },
  ...expedientesCliente.value.map(expediente => ({
    label: `${expediente.codigo} · ${expediente.cliente}`,
    value: expediente.id
  }))
])

watch(state.cliente_id, (nuevo) => {
  if (cargando.value || !nuevo || !state.expediente_id) return
  const expediente = expedientes.value.find(e => e.id === state.expediente_id)
  if (expediente && expediente.cliente_id !== nuevo) {
    state.expediente_id = 0
  }
})

function reiniciar() {
  state.cliente_id = props.clienteId
  state.expediente_id = props.expedienteId ?? 0
  state.concepto = ''
  state.monto_total = undefined
  state.fecha_emision = hoyISO()
  state.fecha_vencimiento = enDias(30)
  state.comprobante_tipo = 'ninguno'
  state.comprobante_numero = ''
  state.notas = ''
}

function cargarDesdeHonorario(honorario: Honorario) {
  state.cliente_id = honorario.cliente_id
  state.expediente_id = honorario.expediente_id ?? 0
  state.concepto = honorario.concepto
  state.monto_total = honorario.monto_total
  state.fecha_emision = honorario.fecha_emision
  state.fecha_vencimiento = honorario.fecha_vencimiento
  state.comprobante_tipo = honorario.comprobante_tipo
  state.comprobante_numero = honorario.comprobante_numero ?? ''
  state.notas = honorario.notas
}

async function cargarOpciones() {
  cargando.value = true
  try {
    const [listaClientes, listaExpedientes] = await Promise.all([
      api.get<Cliente[]>('/clientes/'),
      api.get<Expediente[]>('/expedientes/')
    ])
    clientes.value = listaClientes
    expedientes.value = listaExpedientes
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

watch(open, async (abierto) => {
  if (!abierto) return
  if (props.honorario) cargarDesdeHonorario(props.honorario)
  else reiniciar()

  await cargarOpciones()

  if (props.expedienteId && !props.clienteId) {
    const expediente = expedientes.value.find(e => e.id === props.expedienteId)
    if (expediente) {
      state.cliente_id = expediente.cliente_id
      state.expediente_id = expediente.id
    }
  }
})

async function onSubmit(event: FormSubmitEvent<Schema>) {
  guardando.value = true
  try {
    const payload: HonorarioPayload = {
      cliente_id: event.data.cliente_id,
      expediente_id: event.data.expediente_id || null,
      concepto: event.data.concepto.trim(),
      monto_total: event.data.monto_total,
      fecha_emision: event.data.fecha_emision,
      fecha_vencimiento: event.data.fecha_vencimiento,
      comprobante_tipo: event.data.comprobante_tipo,
      comprobante_numero: event.data.comprobante_tipo === 'ninguno'
        ? null
        : (event.data.comprobante_numero?.trim() || null),
      notas: event.data.notas?.trim() ?? ''
    }

    const guardado = props.honorario
      ? await api.patch<Honorario>(
          `/honorarios/${props.honorario.id}`,
          payload
        )
      : await api.post<Honorario>('/honorarios/', payload)

    toast.add({
      title: props.honorario
        ? 'Honorario actualizado'
        : 'Honorario registrado',
      description: `${guardado.cliente} · ${formatMoneda(guardado.monto_total)}`,
      color: 'success'
    })
    emit('saved', guardado)
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo guardar el honorario'),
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
    :title="honorario ? 'Editar honorario' : 'Nuevo honorario'"
    description="Registra la cuenta por cobrar del cliente o de un expediente concreto"
  >
    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Cliente" name="cliente_id">
          <USelectMenu
            v-model="state.cliente_id"
            :items="clienteItems"
            value-key="value"
            search-input
            placeholder="Busca un cliente"
            class="w-full"
            :loading="cargando"
          />
        </UFormField>

        <UFormField label="Expediente" name="expediente_id">
          <USelect
            v-model="state.expediente_id"
            :items="expedienteItems"
            class="w-full"
          />
          <template #hint>
            <span class="text-xs text-muted">
              Opcional: la cuenta puede ser directa del cliente.
            </span>
          </template>
        </UFormField>

        <UFormField label="Concepto" name="concepto">
          <UInput
            v-model="state.concepto"
            class="w-full"
            placeholder="Ej. Honorarios por patrocinio"
          />
        </UFormField>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <UFormField label="Monto total" name="monto_total">
            <UInput
              v-model="state.monto_total"
              type="number"
              step="0.01"
              min="0.01"
              class="w-full"
              placeholder="0.00"
            />
          </UFormField>
          <UFormField label="Emisión" name="fecha_emision">
            <UInput v-model="state.fecha_emision" type="date" class="w-full" />
          </UFormField>
          <UFormField label="Vencimiento" name="fecha_vencimiento">
            <UInput
              v-model="state.fecha_vencimiento"
              type="date"
              class="w-full"
            />
          </UFormField>
        </div>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField label="Comprobante" name="comprobante_tipo">
            <USelect
              v-model="state.comprobante_tipo"
              :items="comprobanteItems"
              class="w-full"
            />
          </UFormField>
          <UFormField
            v-if="state.comprobante_tipo !== 'ninguno'"
            label="Número de comprobante"
            name="comprobante_numero"
          >
            <UInput
              v-model="state.comprobante_numero"
              class="w-full"
              placeholder="Ej. RH-000123"
            />
          </UFormField>
        </div>

        <UFormField label="Notas" name="notas">
          <UTextarea
            v-model="state.notas"
            class="w-full"
            :rows="3"
            placeholder="Condiciones de pago, cuotas acordadas u observaciones"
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
            :label="honorario ? 'Guardar' : 'Registrar'"
            color="primary"
            type="submit"
            :loading="guardando"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

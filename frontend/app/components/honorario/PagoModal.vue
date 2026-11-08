<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type {
  ComprobanteTipo,
  Honorario,
  Pago,
  PagoMetodo,
  PagoPayload
} from '~/types'

const props = defineProps<{
  honorario: Honorario
}>()

const emit = defineEmits<{ saved: [pago: Pago] }>()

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
  fecha: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, 'Selecciona una fecha'),
  monto: z.coerce.number().positive('El monto debe ser mayor a 0'),
  metodo: z.enum([
    'efectivo',
    'transferencia',
    'yape',
    'plin',
    'tarjeta',
    'cheque',
    'otro'
  ]),
  referencia: z.string().max(100).optional(),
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

const guardando = ref(false)
const state = reactive<Partial<Schema>>({
  fecha: hoyISO(),
  metodo: 'efectivo',
  comprobante_tipo: 'ninguno',
  referencia: '',
  comprobante_numero: '',
  notas: ''
})

const metodoItems: { label: string, value: PagoMetodo }[] = [
  { label: 'Efectivo', value: 'efectivo' },
  { label: 'Transferencia', value: 'transferencia' },
  { label: 'Yape', value: 'yape' },
  { label: 'Plin', value: 'plin' },
  { label: 'Tarjeta', value: 'tarjeta' },
  { label: 'Cheque', value: 'cheque' },
  { label: 'Otro', value: 'otro' }
]

const comprobanteItems: { label: string, value: ComprobanteTipo }[] = [
  { label: 'Sin comprobante', value: 'ninguno' },
  { label: 'Boleta', value: 'boleta' },
  { label: 'Factura', value: 'factura' },
  { label: 'Recibo por honorarios', value: 'recibo_honorarios' },
  { label: 'Otro', value: 'otro' }
]

const yaPagado = computed(() => props.honorario.saldo <= 0)

watch(open, (abierto) => {
  if (!abierto) return
  state.fecha = hoyISO()
  state.monto = props.honorario.saldo > 0 ? props.honorario.saldo : undefined
  state.metodo = 'efectivo'
  state.referencia = ''
  state.comprobante_tipo = 'ninguno'
  state.comprobante_numero = ''
  state.notas = ''
})

async function onSubmit(event: FormSubmitEvent<Schema>) {
  guardando.value = true
  try {
    const payload: PagoPayload = {
      fecha: event.data.fecha,
      monto: event.data.monto,
      metodo: event.data.metodo,
      referencia: event.data.referencia?.trim() ?? '',
      comprobante_tipo: event.data.comprobante_tipo,
      comprobante_numero: event.data.comprobante_tipo === 'ninguno'
        ? null
        : (event.data.comprobante_numero?.trim() || null),
      notas: event.data.notas?.trim() ?? ''
    }

    const pago = await api.post<Pago>(
      `/honorarios/${props.honorario.id}/pagos`,
      payload
    )
    toast.add({
      title: 'Pago registrado',
      description: `${formatMoneda(pago.monto)} · ${metodoLabel(pago.metodo)}`,
      color: 'success'
    })
    emit('saved', pago)
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo registrar el pago'),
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
    title="Registrar pago"
    :description="`Saldo pendiente: ${formatMoneda(honorario.saldo)}`"
  >
    <template #body>
      <UAlert
        v-if="yaPagado"
        color="success"
        variant="subtle"
        icon="i-lucide-circle-check"
        title="Honorario pagado"
        description="Esta cuenta ya no tiene saldo pendiente."
      />

      <UForm
        v-else
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField label="Fecha" name="fecha">
            <UInput v-model="state.fecha" type="date" class="w-full" />
          </UFormField>
          <UFormField label="Monto" name="monto">
            <UInput
              v-model="state.monto"
              type="number"
              step="0.01"
              min="0.01"
              :max="honorario.saldo"
              class="w-full"
              placeholder="0.00"
            />
          </UFormField>
        </div>

        <UFormField label="Método de pago" name="metodo">
          <USelect v-model="state.metodo" :items="metodoItems" class="w-full" />
        </UFormField>

        <UFormField label="Referencia" name="referencia">
          <UInput
            v-model="state.referencia"
            class="w-full"
            placeholder="Nro. de operación, cheque o depósito"
          />
        </UFormField>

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
              placeholder="Ej. B001-000123"
            />
          </UFormField>
        </div>

        <UFormField label="Notas" name="notas">
          <UTextarea
            v-model="state.notas"
            class="w-full"
            :rows="2"
            placeholder="Observaciones del pago"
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
            label="Registrar pago"
            color="primary"
            type="submit"
            :loading="guardando"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

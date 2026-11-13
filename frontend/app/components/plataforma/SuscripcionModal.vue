<script setup lang="ts">
import type { Plan, PlataformaEstudio, SuscripcionEstado } from '~/types'

const props = defineProps<{
  estudio: PlataformaEstudio
  planes: Plan[]
}>()

const open = defineModel<boolean>('open', { default: false })
const emit = defineEmits<{ updated: [] }>()

const api = useApi()
const toast = useToast()

const planId = ref<number | undefined>(undefined)
const estado = ref<SuscripcionEstado>('trial')
const monto = ref<number | undefined>(undefined)
const meses = ref<number>(1)
const metodo = ref('transferencia')
const referencia = ref('')
const notas = ref('')
const guardando = ref(false)
const registrando = ref(false)

const estadoItems: { label: string, value: SuscripcionEstado }[] = [
  { label: 'Periodo de prueba', value: 'trial' },
  { label: 'Activa', value: 'activa' },
  { label: 'Vencida', value: 'vencida' },
  { label: 'Suspendida', value: 'suspendida' },
  { label: 'Cancelada', value: 'cancelada' }
]

const metodoItems = [
  { label: 'Transferencia', value: 'transferencia' },
  { label: 'Yape', value: 'yape' },
  { label: 'Plin', value: 'plin' },
  { label: 'Tarjeta', value: 'tarjeta' },
  { label: 'Efectivo', value: 'efectivo' },
  { label: 'Otro', value: 'otro' }
]

const planItems = computed(() =>
  props.planes.map(plan => ({
    label: `${plan.nombre} — S/ ${plan.precio_mensual.toFixed(2)}`,
    value: plan.id
  }))
)

watch(open, (abierto) => {
  if (!abierto) return
  planId.value = props.estudio.plan_id ?? undefined
  estado.value = props.estudio.estado ?? 'trial'
  monto.value = undefined
  meses.value = 1
  metodo.value = 'transferencia'
  referencia.value = ''
  notas.value = ''
})

async function guardarSuscripcion() {
  if (!planId.value) {
    toast.add({ title: 'Selecciona un plan', color: 'warning' })
    return
  }

  guardando.value = true
  try {
    await api.patch(
      `/plataforma/estudios/${props.estudio.estudio_id}/suscripcion`,
      { plan_id: planId.value, estado: estado.value }
    )
    toast.add({ title: 'Suscripción actualizada', color: 'success' })
    emit('updated')
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo actualizar la suscripción'),
      color: 'error'
    })
  } finally {
    guardando.value = false
  }
}

async function registrarPago() {
  const montoNumero = Number(monto.value)
  const mesesNumero = Number(meses.value)

  if (!Number.isFinite(montoNumero) || montoNumero <= 0) {
    toast.add({ title: 'Ingresa un monto válido', color: 'warning' })
    return
  }

  registrando.value = true
  try {
    await api.post(`/plataforma/estudios/${props.estudio.estudio_id}/pagos`, {
      plan_id: planId.value,
      monto: montoNumero,
      meses: Number.isFinite(mesesNumero) && mesesNumero > 0 ? mesesNumero : 1,
      metodo: metodo.value,
      referencia: referencia.value,
      notas: notas.value
    })
    toast.add({
      title: 'Pago registrado',
      description: 'La suscripción quedó activa y el periodo se extendió.',
      color: 'success'
    })
    emit('updated')
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo registrar el pago'),
      color: 'error'
    })
  } finally {
    registrando.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="`Suscripción · ${estudio.estudio_nombre}`"
    description="Cambia el plan o registra un pago manual."
  >
    <template #body>
      <div class="flex flex-col gap-6">
        <section class="flex flex-col gap-4">
          <p class="text-sm font-medium">
            Plan y estado
          </p>

          <UFormField label="Plan">
            <USelect
              v-model="planId"
              :items="planItems"
              placeholder="Selecciona un plan"
              class="w-full"
            />
          </UFormField>

          <UFormField label="Estado de la suscripción">
            <USelect
              v-model="estado"
              :items="estadoItems"
              class="w-full"
            />
          </UFormField>

          <div class="flex justify-end">
            <UButton
              label="Guardar suscripción"
              color="primary"
              :loading="guardando"
              @click="guardarSuscripcion"
            />
          </div>
        </section>

        <USeparator label="Registrar pago" />

        <section class="flex flex-col gap-4">
          <div class="grid gap-4 sm:grid-cols-2">
            <UFormField label="Monto (S/)">
              <UInput
                v-model.number="monto"
                type="number"
                min="0"
                step="0.01"
                class="w-full"
                placeholder="99.00"
              />
            </UFormField>

            <UFormField label="Meses contratados">
              <UInput
                v-model.number="meses"
                type="number"
                min="1"
                max="36"
                class="w-full"
              />
            </UFormField>
          </div>

          <UFormField label="Método">
            <USelect
              v-model="metodo"
              :items="metodoItems"
              class="w-full"
            />
          </UFormField>

          <UFormField label="Referencia">
            <UInput
              v-model="referencia"
              class="w-full"
              placeholder="Nro. de operación, voucher, etc."
            />
          </UFormField>

          <UFormField label="Notas">
            <UInput
              v-model="notas"
              class="w-full"
              placeholder="Opcional"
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
              color="success"
              :loading="registrando"
              @click="registrarPago"
            />
          </div>
        </section>

        <p class="text-xs text-muted">
          El pago manual extiende el periodo desde la fecha de fin vigente (o
          desde hoy si la suscripción está vencida). La pasarela de pago
          (Culqi/Niubiz/MercadoPago) queda como integración pendiente.
        </p>
      </div>
    </template>
  </UModal>
</template>

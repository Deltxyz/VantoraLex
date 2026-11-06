<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { Cuenta } from '~/types'

const config = useRuntimeConfig()
const toast = useToast()

const schema = z.object({
  cuenta_origen_id: z.number({ message: 'Selecciona la cuenta de origen' }),
  cuenta_destino_id: z.number({ message: 'Selecciona la cuenta de destino' }),
  monto: z.coerce.number().positive('El monto debe ser mayor que 0'),
  motivo: z.string().max(100, 'Máximo 100 caracteres').optional().default('')
})
type Schema = z.output<typeof schema>

const open = ref(false)
const state = reactive<Partial<Schema>>({
  cuenta_origen_id: undefined,
  cuenta_destino_id: undefined,
  motivo: ''
})

const emit = defineEmits<{ created: [] }>()

// Cuentas propias aprobadas (origen) y todas las aprobadas (destino)
const { data: misCuentas } = await useFetch<Cuenta[]>(`${config.public.apiBase}/cuentas/mis-cuentas`, {
  lazy: true,
  credentials: 'include',
  headers: useRequestHeaders(['cookie']) as Record<string, string>
})
const { data: aprobadas } = await useFetch<Cuenta[]>(`${config.public.apiBase}/cuentas/aprobadas`, {
  lazy: true,
  credentials: 'include',
  headers: useRequestHeaders(['cookie']) as Record<string, string>
})

const origenItems = computed(() => (misCuentas.value || [])
  .filter(c => c.estado === 'aprobado')
  .map(c => ({ label: `${c.nro_cuenta} (saldo ${c.saldo})`, value: c.id })))

const destinoItems = computed(() => (aprobadas.value || [])
  .map(c => ({ label: `${c.nro_cuenta} — ${c.username || 'cuenta'}`, value: c.id })))

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    await $fetch(`${config.public.apiBase}/movimientos/`, {
      credentials: 'include',
      method: 'POST',
      body: {
        cuenta_origen_id: event.data.cuenta_origen_id,
        cuenta_destino_id: event.data.cuenta_destino_id,
        monto: event.data.monto,
        motivo: event.data.motivo || ''
      }
    })
    toast.add({
      title: 'Movimiento solicitado',
      description: 'Pendiente de aprobación por un administrador o contador',
      color: 'success'
    })
    emit('created')
    open.value = false
    state.cuenta_origen_id = undefined
    state.cuenta_destino_id = undefined
    state.motivo = ''
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo crear el movimiento'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UModal v-model:open="open" title="Nuevo Movimiento" description="Solicita una transferencia entre cuentas (quedará pendiente de aprobación)">
    <UButton label="Nuevo Movimiento" icon="i-lucide-arrow-left-right" />

    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Cuenta de origen" name="cuenta_origen_id">
          <USelect
            v-model="state.cuenta_origen_id"
            :items="origenItems"
            placeholder="Selecciona tu cuenta"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Cuenta de destino" name="cuenta_destino_id">
          <USelect
            v-model="state.cuenta_destino_id"
            :items="destinoItems"
            placeholder="Selecciona la cuenta destino"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Monto" name="monto">
          <UInput
            v-model="state.monto"
            type="number"
            step="0.01"
            min="0"
            class="w-full"
            placeholder="0.00"
          />
        </UFormField>
        <UFormField label="Motivo" name="motivo">
          <UTextarea v-model="state.motivo" class="w-full" placeholder="Motivo de la transferencia" />
        </UFormField>
        <div class="flex justify-end gap-2">
          <UButton
            label="Cancelar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton
            label="Solicitar"
            color="primary"
            variant="solid"
            type="submit"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

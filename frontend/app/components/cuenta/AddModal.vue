<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'

const config = useRuntimeConfig()

const tiposPermitidos = [
  { label: 'Personal', value: 1 },
  { label: 'Ministerial', value: 2 },
  { label: 'Encuentro', value: 3 }
]

// const idsPermitidos = tiposPermitidos.map(t => t.value) as [number, ...number[]]
const schema = z.object({
  nro_cuenta: z.string().min(2, 'Too short'),
  tipo_cuenta_id: z.number({
    message: 'Selecciona un tipo válido'
  }),
  motivo: z.string().min(2, 'Too short')
})
const open = ref(false)

type Schema = z.output<typeof schema>

const state = reactive<Partial<Schema>>({
  nro_cuenta: '',
  tipo_cuenta_id: 1,
  motivo: ''
})

const toast = useToast()

const emit = defineEmits<{ created: [] }>()

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    await $fetch(`${config.public.apiBase}/cuentas/`, {
      credentials: 'include',
      method: 'POST',
      body: event.data // Aquí viaja el ID seleccionado y los demás campos
    })

    toast.add({ title: 'Success', description: 'Solicitud enviada correctamente', color: 'success' })
    emit('created')
  } catch {
    toast.add({ title: 'Error', description: 'No se pudo enviar la solicitud', color: 'error' })
  }

  open.value = false
  state.nro_cuenta = ''
  state.tipo_cuenta_id = 1
  state.motivo = ''
}
</script>

<template>
  <UModal v-model:open="open" title="Solicitar Cuenta" description="Solicitar la aprobación de una nueva cuenta">
    <UButton label="Solicitar Cuenta" icon="i-lucide-credit-card-plus" />

    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Nombre" name="nro_cuenta">
          <UInput v-model="state.nro_cuenta" class="w-full" placeholder="John Doe" />
        </UFormField>
        <UFormField label="Tipo" name="tipo_cuenta_id">
          <USelect
            v-model="state.tipo_cuenta_id"
            :items="tiposPermitidos"
            placeholder="Tipo de cuenta"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Motivo" name="motivo">
          <UTextarea v-model="state.motivo" class="w-full" placeholder="Motivo de la solicitud" />
        </UFormField>
        <div class="flex justify-end gap-2">
          <UButton
            label="Cancel"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton
            label="Create"
            color="primary"
            variant="solid"
            type="submit"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

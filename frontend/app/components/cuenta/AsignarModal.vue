<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { Cuenta, UsuarioSistema } from '~/types'

const config = useRuntimeConfig()
const toast = useToast()

const tiposPermitidos = [
  { label: 'Personal', value: 1 },
  { label: 'Ministerial', value: 2 },
  { label: 'Encuentro', value: 3 }
]

const schema = z.object({
  usuario_id: z.number({ message: 'Selecciona un usuario' }),
  nro_cuenta: z.string().min(2, 'Número de cuenta demasiado corto'),
  tipo_cuenta_id: z.number({ message: 'Selecciona un tipo válido' }),
  motivo: z.string().min(2, 'Indica un motivo'),
  saldo_inicial: z.coerce.number().min(0, 'El saldo no puede ser negativo')
})
type Schema = z.output<typeof schema>

const open = ref(false)
const state = reactive<Partial<Schema>>({
  nro_cuenta: '',
  tipo_cuenta_id: 1,
  motivo: 'Alta directa por administrador',
  saldo_inicial: 0
})

const emit = defineEmits<{ created: [] }>()

// Lista de usuarios para asignar la cuenta (solo admin puede verla)
const { data: usuarios } = await useFetch<UsuarioSistema[]>(`${config.public.apiBase}/usuarios`, {
  lazy: true,
  credentials: 'include',
  headers: useRequestHeaders(['cookie']) as Record<string, string>
})

const usuarioItems = computed(() => (usuarios.value || []).map(u => ({
  label: `${u.username}${u.role ? ` (${u.role})` : ''}`,
  value: u.id
})))

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    await $fetch<Cuenta>(`${config.public.apiBase}/cuentas/asignar`, {
      credentials: 'include',
      method: 'POST',
      body: event.data
    })
    toast.add({
      title: 'Cuenta creada',
      description: 'La cuenta se ha creado directamente aprobada',
      color: 'success'
    })
    emit('created')
    open.value = false
    state.nro_cuenta = ''
    state.tipo_cuenta_id = 1
    state.motivo = 'Alta directa por administrador'
    state.saldo_inicial = 0
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo crear la cuenta'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UModal v-model:open="open" title="Crear Cuenta" description="Crea una cuenta aprobada para cualquier usuario sin que la solicite">
    <UButton label="Crear Cuenta" icon="i-lucide-credit-card-plus" color="primary" />

    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Usuario" name="usuario_id">
          <USelect
            v-model="state.usuario_id"
            :items="usuarioItems"
            placeholder="Selecciona el usuario"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Nº de cuenta" name="nro_cuenta">
          <UInput v-model="state.nro_cuenta" class="w-full" placeholder="Ej. CTA-0001" />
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
          <UTextarea v-model="state.motivo" class="w-full" placeholder="Motivo de la alta" />
        </UFormField>
        <UFormField label="Saldo inicial" name="saldo_inicial">
          <UInput
            v-model="state.saldo_inicial"
            type="number"
            step="0.01"
            min="0"
            class="w-full"
            placeholder="0.00"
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
            label="Crear"
            color="primary"
            variant="solid"
            type="submit"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

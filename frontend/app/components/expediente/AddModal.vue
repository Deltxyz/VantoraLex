<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { Expediente } from '~/types'

const api = useApi()
const toast = useToast()

const schema = z.object({
  codigo: z.string().min(2, 'Mínimo 2 caracteres').max(50),
  cliente: z.string().min(2, 'Ingresa el cliente').max(150),
  materia: z.string().min(2, 'Ingresa la materia').max(100),
  juzgado: z.string().max(150)
})
type Schema = z.output<typeof schema>

const open = ref(false)
const state = reactive<Partial<Schema>>({
  codigo: '',
  cliente: '',
  materia: '',
  juzgado: ''
})

const emit = defineEmits<{ created: [expediente: Expediente] }>()

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    const expediente = await api.post<Expediente>('/expedientes/', {
      ...event.data,
      estado: 'activo'
    })
    toast.add({
      title: 'Expediente registrado',
      description: `${expediente.codigo} · ${expediente.cliente}`,
      color: 'success'
    })
    emit('created', expediente)
    open.value = false
    state.codigo = ''
    state.cliente = ''
    state.materia = ''
    state.juzgado = ''
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo registrar el expediente'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    title="Nuevo expediente"
    description="Registra el expediente para poder controlar sus plazos fatales"
  >
    <UButton label="Nuevo expediente" icon="i-lucide-folder-plus" color="primary" />

    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Código del expediente" name="codigo">
          <UInput
            v-model="state.codigo"
            class="w-full"
            placeholder="Ej. 00123-2026-0-3101-JR-LA-01"
          />
        </UFormField>
        <UFormField label="Cliente" name="cliente">
          <UInput v-model="state.cliente" class="w-full" placeholder="Nombre del cliente" />
        </UFormField>
        <UFormField label="Materia" name="materia">
          <UInput v-model="state.materia" class="w-full" placeholder="Ej. Laboral, Civil, Penal" />
        </UFormField>
        <UFormField label="Juzgado" name="juzgado">
          <UInput
            v-model="state.juzgado"
            class="w-full"
            placeholder="Juzgado o sala (opcional)"
          />
        </UFormField>
        <div class="flex justify-end gap-2">
          <UButton
            label="Cancelar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton label="Registrar" color="primary" type="submit" />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

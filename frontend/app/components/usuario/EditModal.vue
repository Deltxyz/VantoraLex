<script setup lang="ts">
// app/components/usuario/EditModal.vue
// Edita nombres/apellidos y permite resetear la contraseña de un usuario.
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { UsuarioSistema } from '~/types'

const props = defineProps<{
  user: UsuarioSistema
}>()

const emit = defineEmits<{
  updated: []
}>()

const api = useApi()
const toast = useToast()

const open = defineModel<boolean>('open', { default: false })

const schema = z.object({
  nombres: z.string().min(1, 'Ingresa los nombres').max(100),
  apellidos: z.string().min(1, 'Ingresa los apellidos').max(100),
  password: z.union([
    z.literal(''),
    z.string().min(6, 'Mínimo 6 caracteres').max(128)
  ]).optional()
})
type Schema = z.output<typeof schema>

const state = reactive<Partial<Schema>>({})

// Rellenar el formulario cada vez que se abre con el usuario seleccionado
watch(open, (isOpen) => {
  if (isOpen) {
    state.nombres = props.user.nombres
    state.apellidos = props.user.apellidos
    state.password = ''
  }
})

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    const payload: { nombres: string, apellidos: string, password?: string } = {
      nombres: event.data.nombres,
      apellidos: event.data.apellidos
    }
    if (event.data.password) {
      payload.password = event.data.password
    }

    await api.patch(`/usuarios/${props.user.id}`, payload)
    toast.add({
      title: 'Usuario actualizado',
      description: `${event.data.nombres} ${event.data.apellidos} guardado correctamente`,
      color: 'success'
    })
    emit('updated')
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo actualizar el usuario'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    title="Editar usuario"
    :description="`Editando datos de ${user.username}`"
  >
    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Nombres" name="nombres">
          <UInput v-model="state.nombres" class="w-full" placeholder="nombres" />
        </UFormField>
        <UFormField label="Apellidos" name="apellidos">
          <UInput v-model="state.apellidos" class="w-full" placeholder="apellidos" />
        </UFormField>
        <UFormField label="Nueva contraseña" name="password">
          <UInput
            v-model="state.password"
            type="password"
            class="w-full"
            placeholder="Dejar vacío para no cambiarla"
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
            label="Guardar"
            color="primary"
            variant="solid"
            type="submit"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

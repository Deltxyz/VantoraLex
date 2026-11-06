<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { Rol } from '~/types'

const config = useRuntimeConfig()
const toast = useToast()

const schema = z.object({
  username: z.string().min(3, 'Mínimo 3 caracteres').max(50),
  nombres: z.string().min(1, 'Ingresa los nombres').max(100),
  apellidos: z.string().min(1, 'Ingresa los apellidos').max(100),
  password: z.string().min(6, 'La contraseña debe tener al menos 6 caracteres'),
  role_id: z.number({ message: 'Selecciona un rol' })
})
type Schema = z.output<typeof schema>

const open = ref(false)
const state = reactive<Partial<Schema>>({})

const emit = defineEmits<{ created: [] }>()

// Lista de roles disponibles (solo admin)
const { data: roles } = await useFetch<Rol[]>(`${config.public.apiBase}/usuarios/roles`, {
  lazy: true,
  credentials: 'include',
  headers: useRequestHeaders(['cookie']) as Record<string, string>
})

const rolItems = computed(() => (roles.value || []).map(r => ({
  label: r.name,
  value: r.id
})))

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    await $fetch(`${config.public.apiBase}/usuarios/`, {
      credentials: 'include',
      method: 'POST',
      body: event.data
    })
    toast.add({ title: 'Usuario creado', description: `Rol asignado correctamente`, color: 'success' })
    emit('created')
    open.value = false
    state.username = ''
    state.nombres = ''
    state.apellidos = ''
    state.password = ''
    state.role_id = undefined
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo crear el usuario'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UModal v-model:open="open" title="Nuevo Usuario" description="Crea un usuario y asígnale un rol">
    <UButton label="Nuevo Usuario" icon="i-lucide-user-plus" color="primary" />

    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Usuario" name="username">
          <UInput v-model="state.username" class="w-full" placeholder="nombre de usuario" />
        </UFormField>
        <UFormField label="Nombres" name="nombres">
          <UInput v-model="state.nombres" class="w-full" placeholder="nombres" />
        </UFormField>
        <UFormField label="Apellidos" name="apellidos">
          <UInput v-model="state.apellidos" class="w-full" placeholder="apellidos" />
        </UFormField>
        <UFormField label="Contraseña" name="password">
          <UInput
            v-model="state.password"
            type="password"
            class="w-full"
            placeholder="mínimo 6 caracteres"
          />
        </UFormField>
        <UFormField label="Rol" name="role_id">
          <USelect
            v-model="state.role_id"
            :items="rolItems"
            placeholder="Selecciona un rol"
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

<script setup lang="ts">
// app/pages/register.vue
import * as z from 'zod'
import type { FormSubmitEvent, AuthFormField } from '@nuxt/ui'
import type { RegistroPayload } from '~/types'

const toast = useToast()
const router = useRouter()

definePageMeta({
  layout: false
})

const { register } = useAuth()

const fields: AuthFormField[] = [{
  name: 'nombre_estudio',
  type: 'string',
  label: 'Nombre del estudio',
  placeholder: 'Ej. Estudio Jurídico Pérez',
  required: true
}, {
  name: 'nombres',
  type: 'string',
  label: 'Nombres',
  placeholder: 'Tus nombres',
  required: true
}, {
  name: 'apellidos',
  type: 'string',
  label: 'Apellidos',
  placeholder: 'Tus apellidos',
  required: true
}, {
  name: 'username',
  type: 'string',
  label: 'Usuario',
  placeholder: 'Nombre de usuario para iniciar sesión',
  required: true
}, {
  name: 'password',
  type: 'password',
  label: 'Contraseña',
  placeholder: 'Mínimo 6 caracteres',
  required: true
}, {
  name: 'confirmar',
  type: 'password',
  label: 'Repetir contraseña',
  placeholder: 'Repite la contraseña',
  required: true
}]

const schema = z.object({
  nombre_estudio: z.string('El nombre del estudio es obligatorio').min(2, 'Debe tener al menos 2 caracteres').max(150),
  nombres: z.string('Los nombres son obligatorios').min(1, 'Ingresa tus nombres').max(100),
  apellidos: z.string('Los apellidos son obligatorios').min(1, 'Ingresa tus apellidos').max(100),
  username: z.string('El usuario es obligatorio').min(3, 'Debe tener al menos 3 caracteres').max(50),
  password: z.string('La contraseña es obligatoria').min(6, 'Debe tener al menos 6 caracteres').max(128),
  confirmar: z.string('Repite la contraseña').min(6, 'Debe tener al menos 6 caracteres')
}).refine(data => data.password === data.confirmar, {
  message: 'Las contraseñas no coinciden',
  path: ['confirmar']
})

type Schema = z.output<typeof schema>

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    const payload: RegistroPayload = {
      nombre_estudio: event.data.nombre_estudio,
      username: event.data.username,
      nombres: event.data.nombres,
      apellidos: event.data.apellidos,
      password: event.data.password
    }
    await register(payload)

    toast.add({
      title: 'Estudio creado',
      description: `Bienvenido, ${payload.nombres}. Ya puedes administrar tu estudio.`,
      color: 'success',
      icon: 'i-lucide-circle-check'
    })

    await router.push('/home')
  } catch (error) {
    toast.add({
      title: 'No se pudo crear el estudio',
      description: apiErrorDetail(error, 'Revisa los datos e inténtalo de nuevo'),
      color: 'error',
      icon: 'i-lucide-circle-x'
    })
  }
}
</script>

<template>
  <div class="flex flex-col items-center justify-center gap-4 p-4">
    <UPageCard class="w-full max-w-md">
      <UAuthForm
        :schema="schema"
        :fields="fields"
        title="Registra tu estudio"
        description="Crea la cuenta del estudio y serás su administrador."
        icon="i-lucide-building-2"
        @submit="onSubmit"
      >
        <template #footer>
          ¿Ya tienes cuenta?
          <ULink to="/login" class="text-primary font-medium">
            Inicia sesión
          </ULink>
        </template>
      </UAuthForm>
    </UPageCard>
    <div class="flex gap-4 text-xs text-muted">
      <NuxtLink to="/privacidad" class="hover:text-highlighted">
        Privacidad
      </NuxtLink>
      <NuxtLink to="/terminos" class="hover:text-highlighted">
        Términos
      </NuxtLink>
      <NuxtLink to="/contacto" class="hover:text-highlighted">
        Contacto
      </NuxtLink>
    </div>
  </div>
</template>

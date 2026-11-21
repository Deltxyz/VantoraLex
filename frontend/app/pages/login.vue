<script setup lang="ts">
// app/pages/login.vue
import * as z from 'zod'
import type { FormSubmitEvent, AuthFormField } from '@nuxt/ui'

const toast = useToast()
const router = useRouter()
const route = useRoute()

definePageMeta({
  layout: false
})

const { user, login } = useAuth()

const fields: AuthFormField[] = [{
  name: 'username',
  type: 'string',
  label: 'Usuario',
  placeholder: 'Ingrese su usuario',
  required: true
}, {
  name: 'password',
  label: 'Contraseña',
  type: 'password',
  placeholder: 'Ingrese su contraseña',
  required: true
}]

const schema = z.object({
  username: z.string('El usuario es obligatorio').min(3, 'Debe tener al menos 3 caracteres'),
  password: z.string('La contraseña es obligatoria').min(3, 'Debe tener al menos 3 caracteres')
})

type Schema = z.output<typeof schema>

async function onSubmit(event: FormSubmitEvent<Schema>) {
  try {
    // 1. Esperamos a que el login y la obtención del usuario terminen
    await login({
      username: event.data.username,
      password: event.data.password
    })

    toast.add({
      title: 'Sesión iniciada',
      description: `Bienvenido de nuevo, ${user.value?.username}.`,
      color: 'success',
      icon: 'i-lucide-circle-check'
    })

    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/home'
    await router.push(redirect)
  } catch (error) {
    toast.add({
      title: 'Error de autenticación',
      description: apiErrorDetail(error, 'Credenciales incorrectas'),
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
        title="Inicio de sesión"
        icon="i-lucide-user"
        @submit="onSubmit"
      >
        <template #description>
          Ingresa tus credenciales para acceder a tu cuenta.
        </template>
        <!-- <template #validation>
          <UAlert color="error" icon="i-lucide-info" title="Error signing in" />
        </template> -->
        <template #footer>
          ¿Aún no tienes cuenta?
          <ULink to="/register" class="text-primary font-medium">
            Registra tu estudio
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

<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const router = useRouter()
const toast = useToast()
const {
  user: me,
  updateProfile,
  changePassword,
  logout
} = useAuth()

const nombreCompleto = computed(() =>
  [me.value?.nombres, me.value?.apellidos].filter(Boolean).join(' ')
  || me.value?.username
  || 'Usuario'
)

const iniciales = computed(() =>
  nombreCompleto.value
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map(parte => parte[0]?.toUpperCase() ?? '')
    .join('')
)

const perfilSchema = z.object({
  nombres: z.string().min(1, 'Ingresa tus nombres').max(100),
  apellidos: z.string().min(1, 'Ingresa tus apellidos').max(100)
})
type PerfilSchema = z.output<typeof perfilSchema>

const perfilState = reactive<PerfilSchema>({
  nombres: '',
  apellidos: ''
})

watch(me, (usuario) => {
  if (!usuario) return
  perfilState.nombres = usuario.nombres
  perfilState.apellidos = usuario.apellidos
}, { immediate: true })

const guardandoPerfil = ref(false)

async function onSubmitPerfil(event: FormSubmitEvent<PerfilSchema>) {
  guardandoPerfil.value = true
  try {
    await updateProfile(event.data)
    toast.add({
      title: 'Perfil actualizado',
      description: 'Tus datos personales se guardaron correctamente.',
      color: 'success',
      icon: 'i-lucide-circle-check'
    })
  } catch (error) {
    toast.add({
      title: 'No se pudo actualizar el perfil',
      description: apiErrorDetail(error, 'Revisa los datos e inténtalo de nuevo'),
      color: 'error',
      icon: 'i-lucide-circle-x'
    })
  } finally {
    guardandoPerfil.value = false
  }
}

const passwordSchema = z.object({
  current_password: z.string().min(1, 'Ingresa tu contraseña actual'),
  new_password: z.string().min(6, 'Mínimo 6 caracteres').max(128),
  confirmar: z.string().min(6, 'Repite la nueva contraseña')
}).refine(data => data.new_password === data.confirmar, {
  message: 'Las contraseñas no coinciden',
  path: ['confirmar']
}).refine(data => data.new_password !== data.current_password, {
  message: 'La nueva contraseña debe ser distinta a la actual',
  path: ['new_password']
})
type PasswordSchema = z.output<typeof passwordSchema>

const passwordState = reactive<PasswordSchema>({
  current_password: '',
  new_password: '',
  confirmar: ''
})

const cambiandoPassword = ref(false)

async function onSubmitPassword(event: FormSubmitEvent<PasswordSchema>) {
  cambiandoPassword.value = true
  try {
    await changePassword({
      current_password: event.data.current_password,
      new_password: event.data.new_password
    })
    toast.add({
      title: 'Contraseña actualizada',
      description: 'Tu contraseña se cambió correctamente.',
      color: 'success',
      icon: 'i-lucide-circle-check'
    })
    passwordState.current_password = ''
    passwordState.new_password = ''
    passwordState.confirmar = ''
  } catch (error) {
    toast.add({
      title: 'No se pudo cambiar la contraseña',
      description: apiErrorDetail(error, 'Verifica tu contraseña actual'),
      color: 'error',
      icon: 'i-lucide-circle-x'
    })
  } finally {
    cambiandoPassword.value = false
  }
}

async function cerrarSesion() {
  await logout()
  await router.push('/login')
}
</script>

<template>
  <UDashboardPanel id="perfil">
    <template #header>
      <UDashboardNavbar title="Mi perfil">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex w-full max-w-3xl flex-col gap-4">
        <UCard>
          <div class="flex flex-col items-start gap-4 sm:flex-row sm:items-center">
            <UAvatar
              :alt="nombreCompleto"
              :text="iniciales"
              size="3xl"
            />
            <div class="min-w-0">
              <p class="text-xl font-semibold text-highlighted">
                {{ nombreCompleto }}
              </p>
              <p class="text-sm text-muted">
                @{{ me?.username }}
              </p>
              <div class="mt-2 flex flex-wrap gap-2">
                <UBadge color="primary" variant="subtle" class="capitalize">
                  {{ me?.role }}
                </UBadge>
                <UBadge
                  :color="me?.is_active ? 'success' : 'error'"
                  variant="subtle"
                >
                  {{ me?.is_active ? 'Cuenta activa' : 'Cuenta desactivada' }}
                </UBadge>
                <UBadge color="neutral" variant="subtle">
                  {{ me?.estudio_nombre }}
                </UBadge>
              </div>
            </div>
          </div>
        </UCard>

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <UCard :ui="{ body: 'flex-1' }">
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Datos personales
              </h2>
              <p class="text-xs text-muted">
                Este nombre aparece en la aplicación y en la bitácora.
              </p>
            </template>

            <UForm
              id="perfil-datos"
              :schema="perfilSchema"
              :state="perfilState"
              class="flex flex-col gap-4"
              @submit="onSubmitPerfil"
            >
              <div class="flex flex-col gap-1.5">
                <label class="text-sm font-medium">Usuario</label>
                <UInput
                  :model-value="me?.username"
                  disabled
                  class="w-full"
                />
                <p class="text-xs text-muted">
                  El nombre de usuario no se puede cambiar.
                </p>
              </div>

              <UFormField label="Nombres" name="nombres">
                <UInput
                  v-model="perfilState.nombres"
                  autocomplete="given-name"
                  class="w-full"
                />
              </UFormField>

              <UFormField label="Apellidos" name="apellidos">
                <UInput
                  v-model="perfilState.apellidos"
                  autocomplete="family-name"
                  class="w-full"
                />
              </UFormField>
            </UForm>

            <template #footer>
              <div class="flex justify-end">
                <UButton
                  form="perfil-datos"
                  type="submit"
                  label="Guardar cambios"
                  icon="i-lucide-save"
                  :loading="guardandoPerfil"
                />
              </div>
            </template>
          </UCard>

          <UCard :ui="{ body: 'flex-1' }">
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Contraseña
              </h2>
              <p class="text-xs text-muted">
                Confirma tu contraseña actual para cambiarla.
              </p>
            </template>

            <UForm
              id="perfil-password"
              :schema="passwordSchema"
              :state="passwordState"
              class="flex flex-col gap-4"
              @submit="onSubmitPassword"
            >
              <UFormField
                label="Contraseña actual"
                name="current_password"
              >
                <UInput
                  v-model="passwordState.current_password"
                  type="password"
                  autocomplete="current-password"
                  class="w-full"
                />
              </UFormField>

              <UFormField label="Nueva contraseña" name="new_password">
                <UInput
                  v-model="passwordState.new_password"
                  type="password"
                  autocomplete="new-password"
                  class="w-full"
                />
              </UFormField>

              <UFormField label="Repetir nueva contraseña" name="confirmar">
                <UInput
                  v-model="passwordState.confirmar"
                  type="password"
                  autocomplete="new-password"
                  class="w-full"
                />
              </UFormField>
            </UForm>

            <template #footer>
              <div class="flex justify-end">
                <UButton
                  form="perfil-password"
                  type="submit"
                  label="Actualizar contraseña"
                  icon="i-lucide-key-round"
                  :loading="cambiandoPassword"
                />
              </div>
            </template>
          </UCard>
        </div>

        <UCard>
          <template #header>
            <h2 class="font-semibold text-highlighted">
              Sesión
            </h2>
          </template>

          <div class="flex flex-col gap-4 text-sm sm:flex-row sm:items-center sm:justify-between">
            <p class="text-muted">
              Tu sesión se mantiene mediante una cookie HttpOnly emitida por el
              servidor.
            </p>
            <UButton
              label="Cerrar sesión"
              icon="i-lucide-log-out"
              color="neutral"
              variant="subtle"
              class="w-fit"
              @click="cerrarSesion"
            />
          </div>
        </UCard>
      </div>
    </template>
  </UDashboardPanel>
</template>

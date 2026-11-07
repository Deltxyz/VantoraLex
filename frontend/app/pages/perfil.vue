<script setup lang="ts">
definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const router = useRouter()
const { user: me, logout } = useAuth()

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
              </div>
            </div>
          </div>
        </UCard>

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <UCard>
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Datos de la cuenta
              </h2>
            </template>

            <dl class="flex flex-col gap-3 text-sm">
              <div class="flex items-center justify-between gap-4">
                <dt class="text-muted">
                  Usuario
                </dt>
                <dd class="font-medium">
                  {{ me?.username }}
                </dd>
              </div>
              <USeparator />
              <div class="flex items-center justify-between gap-4">
                <dt class="text-muted">
                  Nombres
                </dt>
                <dd class="font-medium">
                  {{ me?.nombres }}
                </dd>
              </div>
              <USeparator />
              <div class="flex items-center justify-between gap-4">
                <dt class="text-muted">
                  Apellidos
                </dt>
                <dd class="font-medium">
                  {{ me?.apellidos }}
                </dd>
              </div>
              <USeparator />
              <div class="flex items-center justify-between gap-4">
                <dt class="text-muted">
                  Rol
                </dt>
                <dd class="font-medium capitalize">
                  {{ me?.role }}
                </dd>
              </div>
              <USeparator />
              <div class="flex items-center justify-between gap-4">
                <dt class="text-muted">
                  Estudio
                </dt>
                <dd class="text-right font-medium">
                  {{ me?.estudio_nombre }}
                </dd>
              </div>
            </dl>
          </UCard>

          <UCard>
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Sesión
              </h2>
            </template>

            <div class="flex flex-col gap-4 text-sm">
              <p class="text-muted">
                Tu sesión se mantiene mediante una cookie HttpOnly emitida por
                el servidor.
              </p>
              <p class="text-muted">
                El cambio de contraseña se gestiona desde la administración de
                tu estudio.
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
      </div>
    </template>
  </UDashboardPanel>
</template>

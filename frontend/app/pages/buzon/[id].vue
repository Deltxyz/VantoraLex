<script setup lang="ts">
import type { NotificacionSinoe } from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const route = useRoute()
const api = useApi()
const toast = useToast()
const config = useRuntimeConfig()
const { user: me } = useAuth()

const notificacionId = Number(route.params.id)

const {
  data: notificacion,
  status,
  error,
  refresh
} = await useApiFetch<NotificacionSinoe>(
  `/notificaciones/${notificacionId}`
)

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const editOpen = ref(false)
const convertirOpen = ref(false)

const convertida = computed(() =>
  Boolean(notificacion.value?.actuacion_id || notificacion.value?.plazo_id)
)

function verArchivo() {
  if (!notificacion.value?.tiene_archivo) return
  window.open(
    `${config.public.apiBase}/notificaciones/${notificacionId}/archivo`,
    '_blank',
    'noopener'
  )
}

async function archivar() {
  if (!notificacion.value) return
  try {
    await api.patch(`/notificaciones/${notificacionId}`, {
      archivada: notificacion.value.estado !== 'archivada'
    })
    toast.add({
      title: notificacion.value.estado === 'archivada'
        ? 'Notificación reactivada'
        : 'Notificación archivada',
      description: notificacion.value.titulo,
      color: 'neutral'
    })
    await refresh()
  } catch (err) {
    toast.add({
      title: 'No se pudo actualizar',
      description: apiErrorDetail(err, 'Intenta nuevamente'),
      color: 'error'
    })
  }
}

async function eliminar() {
  if (!notificacion.value) return
  if (!window.confirm(
    `¿Eliminar la notificación "${notificacion.value.titulo}"?`
  )) return

  try {
    await api.del(`/notificaciones/${notificacionId}`)
    toast.add({
      title: 'Notificación eliminada',
      description: notificacion.value.titulo,
      color: 'neutral'
    })
    await navigateTo('/buzon')
  } catch (err) {
    toast.add({
      title: 'No se pudo eliminar',
      description: apiErrorDetail(err, 'Intenta nuevamente'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UDashboardPanel id="buzon-detalle">
    <template #header>
      <UDashboardNavbar :title="notificacion?.titulo ?? 'Notificación'">
        <template #leading>
          <div class="flex items-center gap-2">
            <UDashboardSidebarCollapse />
            <UButton
              to="/buzon"
              icon="i-lucide-arrow-left"
              color="neutral"
              variant="ghost"
              aria-label="Volver al buzón"
            />
          </div>
        </template>

        <template #right>
          <div
            v-if="puedeGestionar && notificacion"
            class="flex items-center gap-2"
          >
            <UButton
              label="Editar"
              icon="i-lucide-pencil"
              color="neutral"
              variant="subtle"
              @click="editOpen = true"
            />
            <UButton
              v-if="!notificacion.actuacion_id || !notificacion.plazo_id"
              label="Convertir"
              icon="i-lucide-wand-sparkles"
              color="primary"
              @click="convertirOpen = true"
            />
            <UButton
              :label="notificacion.estado === 'archivada' ? 'Reactivar' : 'Archivar'"
              :icon="notificacion.estado === 'archivada'
                ? 'i-lucide-archive-restore'
                : 'i-lucide-archive'"
              color="neutral"
              variant="subtle"
              @click="archivar"
            />
            <UButton
              icon="i-lucide-trash-2"
              color="error"
              variant="ghost"
              aria-label="Eliminar notificación"
              :disabled="convertida"
              @click="eliminar"
            />
          </div>
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div v-if="notificacion" class="flex flex-col gap-4">
        <UAlert
          v-if="notificacion.estado === 'pendiente'"
          color="warning"
          variant="subtle"
          icon="i-lucide-inbox"
          title="Notificación pendiente de conversión"
          description="Conviértela en actuación y/o plazo para dejar constancia en el expediente."
        />

        <UAlert
          v-if="convertida"
          color="success"
          variant="subtle"
          icon="i-lucide-link"
          title="Documento trazable"
          description="Esta notificación está vinculada con los registros que generó en el expediente."
        />

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <UCard class="lg:col-span-2">
            <div class="grid grid-cols-2 gap-4 lg:grid-cols-3">
              <div>
                <p class="text-xs uppercase text-muted">
                  Expediente
                </p>
                <NuxtLink
                  :to="`/expedientes/${notificacion.expediente_id}`"
                  class="font-medium hover:underline"
                >
                  {{ notificacion.expediente_codigo }}
                </NuxtLink>
                <p class="text-xs text-muted">
                  {{ notificacion.expediente_cliente }}
                </p>
              </div>
              <div>
                <p class="text-xs uppercase text-muted">
                  Tipo
                </p>
                <UBadge
                  :color="notificacionTipoColor(notificacion.tipo)"
                  variant="subtle"
                >
                  {{ notificacionTipoLabel(notificacion.tipo) }}
                </UBadge>
              </div>
              <div>
                <p class="text-xs uppercase text-muted">
                  Estado
                </p>
                <UBadge
                  :color="notificacionEstadoColor(notificacion.estado)"
                  variant="subtle"
                >
                  {{ notificacionEstadoLabel(notificacion.estado) }}
                </UBadge>
              </div>
              <div>
                <p class="text-xs uppercase text-muted">
                  Fecha de notificación
                </p>
                <p class="font-medium">
                  {{ formatFecha(notificacion.fecha_notificacion) }}
                </p>
              </div>
              <div>
                <p class="text-xs uppercase text-muted">
                  Registrado por
                </p>
                <p class="font-medium">
                  {{ notificacion.registrado_por_nombre ?? '—' }}
                </p>
                <p class="text-xs text-muted">
                  {{ formatFechaHora(notificacion.created_at) }}
                </p>
              </div>
            </div>
          </UCard>

          <UCard>
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Documento original
              </h2>
            </template>

            <div v-if="notificacion.tiene_archivo" class="flex flex-col gap-3">
              <div class="flex items-start gap-3">
                <UIcon name="i-lucide-file-text" class="size-8 text-error" />
                <div class="min-w-0">
                  <p class="truncate font-medium">
                    {{ notificacion.archivo_nombre }}
                  </p>
                  <p class="text-xs text-muted">
                    PDF · {{ formatBytes(notificacion.archivo_tamano) }}
                  </p>
                </div>
              </div>
              <UButton
                label="Ver PDF"
                icon="i-lucide-external-link"
                color="neutral"
                variant="subtle"
                block
                @click="verArchivo"
              />
            </div>
            <p v-else class="text-sm text-muted">
              Esta notificación se registró solo con texto.
            </p>
          </UCard>
        </div>

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <UCard class="lg:col-span-2">
            <template #header>
              <div class="flex items-center justify-between gap-2">
                <h2 class="font-semibold text-highlighted">
                  Texto de la notificación
                </h2>
                <UBadge color="neutral" variant="subtle">
                  {{ notificacion.texto.length }} caracteres
                </UBadge>
              </div>
            </template>

            <pre
              v-if="notificacion.texto"
              class="max-h-96 overflow-auto whitespace-pre-wrap break-words font-sans text-sm text-muted"
            >{{ notificacion.texto }}</pre>
            <p v-else class="text-sm text-muted">
              Sin texto transcrito. Puedes agregarlo con el botón Editar.
            </p>
          </UCard>

          <UCard>
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Conversiones
              </h2>
            </template>

            <div class="flex flex-col gap-3">
              <div
                v-if="notificacion.actuacion_id"
                class="rounded-lg border border-default p-3"
              >
                <div class="flex items-center gap-2">
                  <UIcon name="i-lucide-history" class="size-4 text-info" />
                  <p class="font-medium">
                    Actuación #{{ notificacion.actuacion_id }}
                  </p>
                </div>
                <NuxtLink
                  :to="`/expedientes/${notificacion.expediente_id}`"
                  class="mt-1 inline-block text-xs text-primary hover:underline"
                >
                  Ver en el expediente
                </NuxtLink>
              </div>

              <div
                v-if="notificacion.plazo_id"
                class="rounded-lg border border-default p-3"
              >
                <div class="flex items-center gap-2">
                  <UIcon name="i-lucide-alarm-clock" class="size-4 text-warning" />
                  <p class="font-medium">
                    Plazo #{{ notificacion.plazo_id }}
                  </p>
                </div>
                <NuxtLink
                  :to="`/expedientes/${notificacion.expediente_id}`"
                  class="mt-1 inline-block text-xs text-primary hover:underline"
                >
                  Ver plazos del expediente
                </NuxtLink>
              </div>

              <p
                v-if="!notificacion.actuacion_id && !notificacion.plazo_id"
                class="text-sm text-muted"
              >
                Aún no se creó ninguna actuación ni plazo.
              </p>

              <UButton
                v-if="puedeGestionar && (!notificacion.actuacion_id || !notificacion.plazo_id)"
                label="Convertir ahora"
                icon="i-lucide-wand-sparkles"
                color="primary"
                variant="subtle"
                block
                @click="convertirOpen = true"
              />
            </div>
          </UCard>
        </div>
      </div>

      <UAlert
        v-else-if="error || status !== 'pending'"
        color="error"
        variant="subtle"
        icon="i-lucide-inbox"
        title="Notificación no encontrada"
        description="El documento no existe o pertenece a otro estudio."
      />

      <BuzonFormModal
        v-if="puedeGestionar && notificacion"
        v-model:open="editOpen"
        :notificacion="notificacion"
        @saved="refresh()"
      />
      <BuzonConvertirModal
        v-if="puedeGestionar && notificacion"
        v-model:open="convertirOpen"
        :notificacion="notificacion"
        @saved="refresh()"
      />
    </template>
  </UDashboardPanel>
</template>

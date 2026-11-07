<script setup lang="ts">
import type { Actuacion, Expediente, Plazo } from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const route = useRoute()
const api = useApi()
const toast = useToast()
const { user: me } = useAuth()

const expedienteId = Number(route.params.id)

const {
  data: expediente,
  status: expedienteStatus,
  error: expedienteError,
  refresh: refreshExpediente
} = await useApiFetch<Expediente>(`/expedientes/${expedienteId}`)

const {
  data: actuaciones,
  status: actuacionesStatus,
  refresh: refreshActuaciones
} = await useApiFetch<Actuacion[]>(
  `/actuaciones/?expediente_id=${expedienteId}`
)

const {
  data: plazos,
  status: plazosStatus,
  refresh: refreshPlazos
} = await useApiFetch<Plazo[]>(
  `/plazos/?expediente_id=${expedienteId}`
)

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const pendientes = computed(() =>
  (plazos.value ?? []).filter(p => p.estado === 'pendiente')
)
const vencidos = computed(() =>
  pendientes.value.filter(p => p.prioridad === 'vencido')
)
const siguiente = computed(() => pendientes.value[0] ?? null)

async function refrescarTodo() {
  await Promise.all([
    refreshExpediente(),
    refreshActuaciones(),
    refreshPlazos()
  ])
}

async function toggleCumplido(plazo: Plazo) {
  const nuevo = plazo.estado === 'pendiente' ? 'cumplido' : 'pendiente'
  try {
    await api.patch(`/plazos/${plazo.id}`, { estado: nuevo })
    toast.add({
      title: nuevo === 'cumplido' ? 'Plazo marcado como cumplido' : 'Plazo reabierto',
      description: plazo.descripcion,
      color: nuevo === 'cumplido' ? 'success' : 'neutral'
    })
    await refrescarTodo()
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo actualizar el plazo'),
      color: 'error'
    })
  }
}

async function toggleEstadoExpediente() {
  if (!expediente.value) return
  const nuevo = expediente.value.estado === 'activo' ? 'archivado' : 'activo'
  try {
    await api.patch(`/expedientes/${expedienteId}`, { estado: nuevo })
    toast.add({
      title: nuevo === 'archivado' ? 'Expediente archivado' : 'Expediente reactivado',
      description: expediente.value.codigo,
      color: 'neutral'
    })
    await refrescarTodo()
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo actualizar el expediente'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UDashboardPanel id="expediente-detalle">
    <template #header>
      <UDashboardNavbar :title="expediente?.codigo ?? 'Expediente'">
        <template #leading>
          <div class="flex items-center gap-2">
            <UDashboardSidebarCollapse />
            <UButton
              to="/expedientes"
              icon="i-lucide-arrow-left"
              color="neutral"
              variant="ghost"
              aria-label="Volver a expedientes"
            />
          </div>
        </template>

        <template #right>
          <div v-if="puedeGestionar" class="flex items-center gap-2">
            <ActuacionAddModal
              v-if="expediente"
              :expediente-id="expedienteId"
              @created="refrescarTodo"
            />
            <PlazoAddModal
              v-if="expediente"
              :expediente-id="expedienteId"
              @created="refrescarTodo"
            />
            <UButton
              v-if="expediente"
              :label="expediente.estado === 'activo' ? 'Archivar' : 'Reactivar'"
              :icon="expediente.estado === 'activo' ? 'i-lucide-archive' : 'i-lucide-archive-restore'"
              :color="expediente.estado === 'activo' ? 'warning' : 'success'"
              variant="subtle"
              @click="toggleEstadoExpediente"
            />
          </div>
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div v-if="expediente" class="flex flex-col gap-4">
        <UAlert
          v-if="vencidos.length > 0"
          color="error"
          variant="subtle"
          icon="i-lucide-triangle-alert"
          :title="`${vencidos.length} plazo(s) fatal(es) vencido(s) sin cumplir`"
          description="Atiende estos plazos de inmediato antes de continuar con el historial."
        />

        <UCard>
          <div class="grid grid-cols-2 gap-4 lg:grid-cols-5">
            <div>
              <p class="text-xs uppercase text-muted">
                Cliente
              </p>
              <p class="font-medium">
                {{ expediente.cliente }}
              </p>
            </div>
            <div>
              <p class="text-xs uppercase text-muted">
                Materia
              </p>
              <p class="font-medium">
                {{ expediente.materia }}
              </p>
            </div>
            <div>
              <p class="text-xs uppercase text-muted">
                Juzgado
              </p>
              <p class="font-medium">
                {{ expediente.juzgado || '—' }}
              </p>
            </div>
            <div>
              <p class="text-xs uppercase text-muted">
                Estado
              </p>
              <UBadge
                :color="expediente.estado === 'activo' ? 'success' : 'neutral'"
                variant="subtle"
              >
                {{ expediente.estado === 'activo' ? 'Activo' : 'Archivado' }}
              </UBadge>
            </div>
            <div>
              <p class="text-xs uppercase text-muted">
                Próximo vencimiento
              </p>
              <p class="font-medium">
                {{ siguiente ? formatFecha(siguiente.fecha_vencimiento) : 'Sin plazos' }}
              </p>
              <p v-if="siguiente" class="text-xs text-muted">
                {{ diasLabel(siguiente.dias_restantes, siguiente.estado) }}
              </p>
            </div>
          </div>
        </UCard>

        <div class="grid grid-cols-1 gap-4 xl:grid-cols-3">
          <section class="flex flex-col gap-3 xl:col-span-2">
            <div class="flex items-center justify-between">
              <h2 class="text-lg font-semibold">
                Historial de actuaciones
              </h2>
              <UBadge color="neutral" variant="subtle">
                {{ actuaciones?.length ?? 0 }} registro(s)
              </UBadge>
            </div>

            <UCard>
              <p
                v-if="actuacionesStatus === 'pending'"
                class="text-sm text-muted"
              >
                Cargando actuaciones…
              </p>
              <p
                v-else-if="!actuaciones || actuaciones.length === 0"
                class="text-sm text-muted"
              >
                Aún no hay actuaciones registradas. Usa “Nueva actuación” para
                dejar constancia del primer acto procesal.
              </p>
              <ol v-else class="relative ms-3 border-s border-default">
                <li
                  v-for="actuacion in actuaciones"
                  :key="actuacion.id"
                  class="relative ms-6 pb-6 last:pb-0"
                >
                  <span
                    class="absolute -start-9 top-0 flex size-7 items-center justify-center rounded-full bg-elevated ring-1 ring-default"
                  >
                    <UIcon
                      :name="actuacionIcon(actuacion.tipo)"
                      class="size-3.5"
                    />
                  </span>
                  <div class="flex flex-wrap items-center gap-2">
                    <UBadge
                      :color="actuacionColor(actuacion.tipo)"
                      variant="subtle"
                    >
                      {{ actuacionLabel(actuacion.tipo) }}
                    </UBadge>
                    <span class="text-xs text-muted">
                      {{ formatFecha(actuacion.fecha) }}
                    </span>
                  </div>
                  <p class="mt-1 text-sm">
                    {{ actuacion.descripcion }}
                  </p>
                  <p class="mt-1 text-xs text-muted">
                    {{ actuacion.responsable ?? 'Sin responsable' }}
                  </p>
                </li>
              </ol>
            </UCard>
          </section>

          <section class="flex flex-col gap-3">
            <div class="flex items-center justify-between">
              <h2 class="text-lg font-semibold">
                Plazos fatales
              </h2>
              <UBadge
                :color="pendientes.length > 0 ? 'warning' : 'success'"
                variant="subtle"
              >
                {{ pendientes.length }} pendiente(s)
              </UBadge>
            </div>

            <UCard>
              <p
                v-if="plazosStatus === 'pending'"
                class="text-sm text-muted"
              >
                Cargando plazos…
              </p>
              <p
                v-else-if="!plazos || plazos.length === 0"
                class="text-sm text-muted"
              >
                Este expediente no tiene plazos registrados.
              </p>
              <div v-else class="flex flex-col gap-3">
                <div
                  v-for="plazo in plazos"
                  :key="plazo.id"
                  class="rounded-lg border border-default p-3"
                >
                  <div class="flex items-start justify-between gap-2">
                    <p class="text-sm font-medium">
                      {{ plazo.descripcion }}
                    </p>
                    <UBadge
                      :color="plazoColor(plazo.prioridad)"
                      variant="subtle"
                    >
                      {{ plazoLabel(plazo.prioridad) }}
                    </UBadge>
                  </div>
                  <p class="mt-1 text-xs text-muted">
                    {{ tipoLabel(plazo.tipo) }} · {{ formatFecha(plazo.fecha_vencimiento) }}
                  </p>
                  <p class="text-xs text-muted">
                    {{ diasLabel(plazo.dias_restantes, plazo.estado) }}
                    <span v-if="plazo.responsable"> · {{ plazo.responsable }}</span>
                  </p>
                  <UButton
                    v-if="puedeGestionar"
                    class="mt-2"
                    size="xs"
                    variant="subtle"
                    :color="plazo.estado === 'pendiente' ? 'success' : 'neutral'"
                    :icon="plazo.estado === 'pendiente' ? 'i-lucide-circle-check' : 'i-lucide-rotate-ccw'"
                    :label="plazo.estado === 'pendiente' ? 'Marcar cumplido' : 'Reabrir'"
                    @click="toggleCumplido(plazo)"
                  />
                </div>
              </div>
            </UCard>
          </section>
        </div>
      </div>

      <UAlert
        v-else-if="expedienteError || expedienteStatus !== 'pending'"
        color="error"
        variant="subtle"
        icon="i-lucide-folder-x"
        title="Expediente no encontrado"
        description="El expediente no existe o pertenece a otro estudio."
      />
    </template>
  </UDashboardPanel>
</template>

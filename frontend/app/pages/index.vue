<script setup lang="ts">
import type {
  Actuacion,
  Expediente,
  HonorarioResumen,
  NotificacionSinoeResumen,
  Plazo,
  PlazoPrioridad
} from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const { user: me } = useAuth()

const ahora = new Date()
const hoyISO = [
  ahora.getFullYear(),
  String(ahora.getMonth() + 1).padStart(2, '0'),
  String(ahora.getDate()).padStart(2, '0')
].join('-')

const [
  plazosRes,
  expedientesRes,
  actuacionesRes,
  audienciasRes,
  honorariosRes,
  buzonRes
] = await Promise.all([
  useApiFetch<Plazo[]>('/plazos/'),
  useApiFetch<Expediente[]>('/expedientes/'),
  useApiFetch<Actuacion[]>('/actuaciones/?limit=6'),
  useApiFetch<Actuacion[]>(
    `/actuaciones/?tipo=audiencia&desde=${hoyISO}&hasta=${hoyISO}`
  ),
  useApiFetch<HonorarioResumen>('/honorarios/resumen'),
  useApiFetch<NotificacionSinoeResumen>('/notificaciones/resumen')
])

const {
  data: plazos,
  status: plazosStatus,
  refresh: refreshPlazos
} = plazosRes

const {
  data: expedientes,
  status: expedientesStatus,
  refresh: refreshExpedientes
} = expedientesRes

const {
  data: actuaciones,
  status: actuacionesStatus,
  refresh: refreshActuaciones
} = actuacionesRes

const {
  data: audienciasHoy,
  status: audienciasStatus,
  refresh: refreshAudiencias
} = audienciasRes

const {
  data: resumenHonorarios,
  status: honorariosStatus,
  refresh: refreshHonorarios
} = honorariosRes

const {
  data: resumenBuzon,
  status: buzonStatus,
  refresh: refreshBuzon
} = buzonRes

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const cargando = computed(() =>
  [plazosStatus.value, expedientesStatus.value, actuacionesStatus.value,
    audienciasStatus.value, honorariosStatus.value, buzonStatus.value].some(
    estado => estado === 'pending'
  )
)

const pendientes = computed(() =>
  (plazos.value ?? []).filter(p => p.estado === 'pendiente')
)
const vencidos = computed(() =>
  pendientes.value.filter(p => p.prioridad === 'vencido')
)
const criticos = computed(() =>
  pendientes.value.filter(p => p.prioridad === 'critico')
)
const proximos = computed(() =>
  pendientes.value.filter(p => p.prioridad === 'proximo')
)
const cumplidos = computed(() =>
  (plazos.value ?? []).filter(p => p.estado === 'cumplido')
)

const expedientesActivos = computed(() =>
  (expedientes.value ?? []).filter(e => e.estado === 'activo')
)
const expedientesArchivados = computed(() =>
  (expedientes.value ?? []).filter(e => e.estado === 'archivado')
)

const ordenPrioridad: Record<PlazoPrioridad, number> = {
  vencido: 0,
  critico: 1,
  proximo: 2,
  normal: 3,
  cumplido: 4
}

const atencion = computed(() =>
  [...pendientes.value]
    .sort((a, b) =>
      ordenPrioridad[a.prioridad] - ordenPrioridad[b.prioridad]
      || a.dias_restantes - b.dias_restantes
    )
    .slice(0, 6)
)

const miId = computed(() => me.value?.id ?? null)
const plazosPropios = computed(() =>
  pendientes.value.filter(p => p.responsable_id === miId.value)
)
const usandoRespaldo = computed(() => plazosPropios.value.length === 0)
const baseAgenda = computed(() =>
  usandoRespaldo.value ? pendientes.value : plazosPropios.value
)

const agendaHoy = computed(() =>
  [...baseAgenda.value]
    .filter(p => p.dias_restantes <= 0)
    .sort((a, b) => a.dias_restantes - b.dias_restantes)
)
const proximosMios = computed(() =>
  [...baseAgenda.value]
    .filter(p => p.dias_restantes > 0 && p.dias_restantes <= 7)
    .sort((a, b) => a.dias_restantes - b.dias_restantes)
    .slice(0, 4)
)
const audienciasDelDia = computed(() => audienciasHoy.value ?? [])
const totalAgenda = computed(() =>
  audienciasDelDia.value.length
  + agendaHoy.value.length
  + proximosMios.value.length
)

const resumen = computed(() => [
  {
    label: 'Expedientes activos',
    value: expedientesActivos.value.length,
    icon: 'i-lucide-folder-open'
  },
  {
    label: 'Expedientes archivados',
    value: expedientesArchivados.value.length,
    icon: 'i-lucide-archive'
  },
  {
    label: 'Plazos pendientes',
    value: pendientes.value.length,
    icon: 'i-lucide-alarm-clock'
  },
  {
    label: 'Plazos cumplidos',
    value: cumplidos.value.length,
    icon: 'i-lucide-circle-check'
  },
  {
    label: 'Por cobrar',
    value: formatMoneda(resumenHonorarios.value?.total_por_cobrar ?? 0),
    icon: 'i-lucide-wallet'
  },
  {
    label: 'Cuentas vencidas',
    value: resumenHonorarios.value?.cuentas_vencidas ?? 0,
    icon: 'i-lucide-triangle-alert'
  },
  {
    label: 'Buzón pendiente',
    value: resumenBuzon.value?.pendientes ?? 0,
    icon: 'i-lucide-inbox'
  }
])

const saludo = computed(() => {
  const hora = new Date().getHours()
  if (hora < 12) return 'Buenos días'
  if (hora < 19) return 'Buenas tardes'
  return 'Buenas noches'
})
const nombre = computed(() =>
  me.value?.nombres?.trim() || me.value?.username || ''
)
const fechaHoy = new Date().toLocaleDateString('es-PE', {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
  year: 'numeric'
})

async function refrescarTodo() {
  await Promise.all([
    refreshPlazos(),
    refreshExpedientes(),
    refreshActuaciones(),
    refreshAudiencias(),
    refreshHonorarios(),
    refreshBuzon()
  ])
}
</script>

<template>
  <UDashboardPanel id="inicio">
    <template #header>
      <UDashboardNavbar title="Inicio">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <UButton
            icon="i-lucide-refresh-cw"
            color="neutral"
            variant="subtle"
            aria-label="Actualizar dashboard"
            :loading="cargando"
            @click="refrescarTodo()"
          />
          <ExpedienteAddModal
            v-if="puedeGestionar"
            @created="refrescarTodo()"
          />
          <PlazoAddModal
            v-if="puedeGestionar"
            @created="refrescarTodo()"
          />
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <div class="flex flex-col gap-1">
          <h1 class="text-2xl font-semibold text-highlighted">
            {{ saludo }}, {{ nombre }}
          </h1>
          <p class="text-sm first-letter:uppercase text-muted">
            {{ fechaHoy }} · {{ me?.estudio_nombre }}
          </p>
        </div>

        <UAlert
          v-if="vencidos.length > 0"
          color="error"
          variant="subtle"
          icon="i-lucide-triangle-alert"
          :title="vencidos.length === 1
            ? '1 plazo fatal vencido sin cumplir'
            : `${vencidos.length} plazos fatales vencidos sin cumplir`"
          description="Revisa de inmediato estos expedientes y registra la actuación correspondiente."
        />

        <UAlert
          v-if="(resumenHonorarios?.total_vencido ?? 0) > 0"
          color="warning"
          variant="subtle"
          icon="i-lucide-wallet"
          :title="`${formatMoneda(resumenHonorarios?.total_vencido)} en honorarios vencidos`"
          description="Hay cuentas por cobrar que pasaron su fecha de vencimiento."
        />

        <UAlert
          v-if="(resumenBuzon?.pendientes ?? 0) > 0"
          color="info"
          variant="subtle"
          icon="i-lucide-inbox"
          :title="`${resumenBuzon?.pendientes} notificación(es) SINOE/CEJ sin procesar`"
          description="Conviértelas en actuación o plazo para no perder el vencimiento."
        />

        <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <NuxtLink to="/plazos" class="block rounded-lg">
            <UCard class="h-full transition hover:ring-primary/40">
              <div class="flex items-start justify-between gap-2">
                <div>
                  <p class="text-sm text-muted">
                    Vencidos
                  </p>
                  <p class="mt-1 text-3xl font-semibold text-error">
                    {{ vencidos.length }}
                  </p>
                  <p class="mt-1 text-xs text-muted">
                    Requieren acción inmediata
                  </p>
                </div>
                <UIcon
                  name="i-lucide-triangle-alert"
                  class="size-5 text-error"
                />
              </div>
            </UCard>
          </NuxtLink>

          <NuxtLink to="/plazos" class="block rounded-lg">
            <UCard class="h-full transition hover:ring-primary/40">
              <div class="flex items-start justify-between gap-2">
                <div>
                  <p class="text-sm text-muted">
                    Críticos
                  </p>
                  <p class="mt-1 text-3xl font-semibold text-warning">
                    {{ criticos.length }}
                  </p>
                  <p class="mt-1 text-xs text-muted">
                    Vencen en 2 días o menos
                  </p>
                </div>
                <UIcon
                  name="i-lucide-alarm-clock"
                  class="size-5 text-warning"
                />
              </div>
            </UCard>
          </NuxtLink>

          <NuxtLink to="/plazos" class="block rounded-lg">
            <UCard class="h-full transition hover:ring-primary/40">
              <div class="flex items-start justify-between gap-2">
                <div>
                  <p class="text-sm text-muted">
                    Próximos
                  </p>
                  <p class="mt-1 text-3xl font-semibold text-info">
                    {{ proximos.length }}
                  </p>
                  <p class="mt-1 text-xs text-muted">
                    Vencen en 7 días o menos
                  </p>
                </div>
                <UIcon
                  name="i-lucide-calendar-clock"
                  class="size-5 text-info"
                />
              </div>
            </UCard>
          </NuxtLink>

          <NuxtLink to="/expedientes" class="block rounded-lg">
            <UCard class="h-full transition hover:ring-primary/40">
              <div class="flex items-start justify-between gap-2">
                <div>
                  <p class="text-sm text-muted">
                    Expedientes activos
                  </p>
                  <p class="mt-1 text-3xl font-semibold">
                    {{ expedientesActivos.length }}
                  </p>
                  <p class="mt-1 text-xs text-muted">
                    {{ expedientesArchivados.length }} archivado(s)
                  </p>
                </div>
                <UIcon
                  name="i-lucide-folder-open"
                  class="size-5 text-muted"
                />
              </div>
            </UCard>
          </NuxtLink>
        </div>

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <UCard
            class="lg:col-span-2"
            :ui="{ body: 'p-0 sm:p-0' }"
          >
            <template #header>
              <div class="flex items-center justify-between gap-3">
                <div>
                  <h2 class="font-semibold text-highlighted">
                    Plazos que requieren atención
                  </h2>
                  <p class="text-xs text-muted">
                    Ordenados por urgencia
                  </p>
                </div>
                <UButton
                  to="/plazos"
                  label="Ver todos"
                  icon="i-lucide-arrow-right"
                  trailing
                  color="neutral"
                  variant="subtle"
                  size="sm"
                />
              </div>
            </template>

            <div v-if="atencion.length > 0" class="divide-y divide-default">
              <NuxtLink
                v-for="plazo in atencion"
                :key="plazo.id"
                :to="`/expedientes/${plazo.expediente_id}`"
                class="flex items-center gap-3 px-4 py-3 transition hover:bg-elevated/50"
              >
                <UBadge
                  :color="plazoColor(plazo.prioridad)"
                  variant="subtle"
                  class="shrink-0"
                >
                  {{ plazoLabel(plazo.prioridad) }}
                </UBadge>

                <div class="min-w-0 flex-1">
                  <p class="truncate font-medium">
                    {{ plazo.descripcion }}
                  </p>
                  <p class="truncate text-xs text-muted">
                    {{ plazo.expediente_codigo }} · {{ plazo.expediente_cliente }}
                  </p>
                </div>

                <div class="shrink-0 text-right">
                  <p class="text-sm">
                    {{ formatFecha(plazo.fecha_vencimiento) }}
                  </p>
                  <p
                    class="text-xs"
                    :class="plazo.prioridad === 'vencido'
                      ? 'font-medium text-error'
                      : 'text-muted'"
                  >
                    {{ diasLabel(plazo.dias_restantes, plazo.estado) }}
                  </p>
                </div>
              </NuxtLink>
            </div>

            <div v-else class="flex flex-col items-center gap-2 px-4 py-10 text-center">
              <UIcon
                name="i-lucide-circle-check"
                class="size-8 text-success"
              />
              <p class="text-sm font-medium">
                No hay plazos pendientes
              </p>
              <p class="text-xs text-muted">
                Todo el estudio está al día.
              </p>
            </div>
          </UCard>

          <UCard :ui="{ body: 'p-0 sm:p-0' }">
            <template #header>
              <div class="flex items-start justify-between gap-2">
                <div>
                  <h2 class="font-semibold text-highlighted">
                    Mi agenda
                  </h2>
                  <p class="text-xs text-muted">
                    {{ usandoRespaldo
                      ? 'Sin plazos asignados a ti: mostrando los del estudio'
                      : 'Tus plazos asignados, hoy y próximos 7 días' }}
                  </p>
                </div>
                <UBadge
                  v-if="totalAgenda > 0"
                  color="warning"
                  variant="subtle"
                >
                  {{ totalAgenda }}
                </UBadge>
              </div>
            </template>

            <div v-if="totalAgenda > 0" class="flex flex-col">
              <div
                v-if="audienciasDelDia.length > 0"
                class="border-b border-default p-4"
              >
                <p class="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
                  Audiencias de hoy
                </p>
                <NuxtLink
                  v-for="audiencia in audienciasDelDia"
                  :key="`audiencia-${audiencia.id}`"
                  :to="`/expedientes/${audiencia.expediente_id}`"
                  class="flex items-start gap-2 rounded-md px-2 py-1.5 hover:bg-elevated/50"
                >
                  <UIcon
                    name="i-lucide-gavel"
                    class="mt-0.5 size-4 shrink-0 text-primary"
                  />
                  <div class="min-w-0">
                    <p class="truncate text-sm">
                      {{ audiencia.descripcion }}
                    </p>
                    <p class="truncate text-xs text-muted">
                      {{ audiencia.expediente_codigo }} · {{ audiencia.expediente_cliente }}
                    </p>
                  </div>
                </NuxtLink>
              </div>

              <div
                v-if="agendaHoy.length > 0"
                class="border-b border-default p-4"
              >
                <p class="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
                  Vencen hoy o ya vencieron
                </p>
                <NuxtLink
                  v-for="plazo in agendaHoy"
                  :key="`hoy-${plazo.id}`"
                  :to="`/expedientes/${plazo.expediente_id}`"
                  class="flex items-start gap-2 rounded-md px-2 py-1.5 hover:bg-elevated/50"
                >
                  <UIcon
                    name="i-lucide-alarm-clock"
                    class="mt-0.5 size-4 shrink-0"
                    :class="plazo.prioridad === 'vencido'
                      ? 'text-error'
                      : 'text-warning'"
                  />
                  <div class="min-w-0 flex-1">
                    <p class="truncate text-sm">
                      {{ plazo.descripcion }}
                    </p>
                    <p class="truncate text-xs text-muted">
                      {{ plazo.expediente_codigo }} ·
                      {{ diasLabel(plazo.dias_restantes, plazo.estado) }}
                    </p>
                  </div>
                </NuxtLink>
              </div>

              <div v-if="proximosMios.length > 0" class="p-4">
                <p class="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
                  Próximos 7 días
                </p>
                <NuxtLink
                  v-for="plazo in proximosMios"
                  :key="`proximo-${plazo.id}`"
                  :to="`/expedientes/${plazo.expediente_id}`"
                  class="flex items-start gap-2 rounded-md px-2 py-1.5 hover:bg-elevated/50"
                >
                  <UIcon
                    name="i-lucide-calendar-clock"
                    class="mt-0.5 size-4 shrink-0 text-info"
                  />
                  <div class="min-w-0 flex-1">
                    <p class="truncate text-sm">
                      {{ plazo.descripcion }}
                    </p>
                    <p class="truncate text-xs text-muted">
                      {{ formatFecha(plazo.fecha_vencimiento) }} ·
                      {{ diasLabel(plazo.dias_restantes, plazo.estado) }}
                    </p>
                  </div>
                </NuxtLink>
              </div>
            </div>

            <div v-else class="flex flex-col items-center gap-2 px-4 py-10 text-center">
              <UIcon
                name="i-lucide-calendar-check"
                class="size-8 text-muted"
              />
              <p class="text-sm font-medium">
                Sin pendientes para hoy
              </p>
              <p class="text-xs text-muted">
                No tienes plazos ni audiencias programadas.
              </p>
              <UButton
                to="/plazos"
                label="Ver plazos"
                color="neutral"
                variant="subtle"
                size="xs"
              />
            </div>
          </UCard>
        </div>

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <UCard
            class="lg:col-span-2"
            :ui="{ body: 'p-0 sm:p-0' }"
          >
            <template #header>
              <div class="flex items-center justify-between gap-3">
                <div>
                  <h2 class="font-semibold text-highlighted">
                    Actuaciones recientes
                  </h2>
                  <p class="text-xs text-muted">
                    Últimos movimientos registrados
                  </p>
                </div>
                <UButton
                  to="/expedientes"
                  label="Ver expedientes"
                  color="neutral"
                  variant="subtle"
                  size="sm"
                />
              </div>
            </template>

            <div
              v-if="(actuaciones?.length ?? 0) > 0"
              class="divide-y divide-default"
            >
              <NuxtLink
                v-for="actuacion in actuaciones ?? []"
                :key="actuacion.id"
                :to="`/expedientes/${actuacion.expediente_id}`"
                class="flex items-start gap-3 px-4 py-3 transition hover:bg-elevated/50"
              >
                <div class="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full bg-elevated">
                  <UIcon
                    :name="actuacionIcon(actuacion.tipo)"
                    class="size-4 text-muted"
                  />
                </div>

                <div class="min-w-0 flex-1">
                  <div class="flex flex-wrap items-center gap-2">
                    <UBadge
                      :color="actuacionColor(actuacion.tipo)"
                      variant="subtle"
                      size="sm"
                    >
                      {{ actuacionLabel(actuacion.tipo) }}
                    </UBadge>
                    <span class="text-xs text-muted">
                      {{ formatFecha(actuacion.fecha) }}
                    </span>
                  </div>
                  <p class="mt-1 truncate text-sm">
                    {{ actuacion.descripcion }}
                  </p>
                  <p class="truncate text-xs text-muted">
                    {{ actuacion.expediente_codigo }} · {{ actuacion.expediente_cliente }}
                  </p>
                </div>
              </NuxtLink>
            </div>

            <div v-else class="flex flex-col items-center gap-2 px-4 py-10 text-center">
              <UIcon
                name="i-lucide-history"
                class="size-8 text-muted"
              />
              <p class="text-sm font-medium">
                Aún no hay actuaciones
              </p>
              <p class="text-xs text-muted">
                El historial aparecerá aquí al registrar movimientos.
              </p>
            </div>
          </UCard>

          <UCard>
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Resumen del estudio
              </h2>
            </template>

            <div class="flex flex-col gap-3">
              <div
                v-for="item in resumen"
                :key="item.label"
                class="flex items-center justify-between gap-3"
              >
                <div class="flex items-center gap-2">
                  <UIcon
                    :name="item.icon"
                    class="size-4 text-muted"
                  />
                  <span class="text-sm">{{ item.label }}</span>
                </div>
                <span class="font-semibold">{{ item.value }}</span>
              </div>
            </div>

            <template #footer>
              <div class="grid grid-cols-2 gap-2">
                <UButton
                  to="/expedientes"
                  label="Expedientes"
                  icon="i-lucide-folder-open"
                  color="neutral"
                  variant="subtle"
                  block
                  size="sm"
                />
                <UButton
                  to="/plazos"
                  label="Plazos"
                  icon="i-lucide-alarm-clock"
                  color="neutral"
                  variant="subtle"
                  block
                  size="sm"
                />
                <UButton
                  to="/honorarios"
                  label="Honorarios"
                  icon="i-lucide-wallet"
                  color="neutral"
                  variant="subtle"
                  block
                  size="sm"
                />
                <UButton
                  to="/buzon"
                  label="Buzón SINOE"
                  icon="i-lucide-inbox"
                  color="neutral"
                  variant="subtle"
                  block
                  size="sm"
                />
              </div>
            </template>
          </UCard>
        </div>
      </div>
    </template>
  </UDashboardPanel>
</template>

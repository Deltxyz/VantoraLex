<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import type {
  PagoSuscripcion,
  Plan,
  Suscripcion,
  SuscripcionEstado
} from '~/types'

definePageMeta({
  roles: ['administrador']
})

const UBadge = resolveComponent('UBadge')

const {
  data: suscripcion,
  status,
  refresh
} = await useApiFetch<Suscripcion>('/suscripcion/')
const { data: planes } = await useApiFetch<Plan[]>('/suscripcion/planes')
const {
  data: pagos,
  refresh: refreshPagos
} = await useApiFetch<PagoSuscripcion[]>('/suscripcion/pagos')
const { cargar: cargarResumen } = useSuscripcion()

const ESTADO_INFO: Record<
  SuscripcionEstado,
  { label: string, color: 'info' | 'success' | 'warning' | 'error' | 'neutral' }
> = {
  trial: { label: 'Periodo de prueba', color: 'info' },
  activa: { label: 'Activa', color: 'success' },
  vencida: { label: 'Vencida', color: 'warning' },
  suspendida: { label: 'Suspendida', color: 'error' },
  cancelada: { label: 'Cancelada', color: 'neutral' }
}

const estado = computed(() =>
  suscripcion.value
    ? ESTADO_INFO[suscripcion.value.estado_efectivo]
    : null
)

const esTrial = computed(() => suscripcion.value?.estado === 'trial')

const vigencia = computed(() => {
  if (!suscripcion.value) return null
  return esTrial.value
    ? suscripcion.value.trial_fin
    : suscripcion.value.periodo_fin
})

function porcentaje(uso: number, limite: number | null): number {
  if (!limite) return 0
  return Math.min(Math.round((uso / limite) * 100), 100)
}

function colorUso(porcentajeUso: number): 'primary' | 'warning' | 'error' {
  if (porcentajeUso >= 100) return 'error'
  if (porcentajeUso >= 80) return 'warning'
  return 'primary'
}

function limiteTexto(limite: number | null, sufijo = ''): string {
  return limite === null ? 'Ilimitado' : `${limite}${sufijo}`
}

const columnasPagos: TableColumn<PagoSuscripcion>[] = [
  {
    accessorKey: 'created_at',
    header: 'Registrado',
    cell: ({ row }) => formatFechaHora(row.original.created_at)
  },
  {
    accessorKey: 'monto',
    header: 'Monto',
    cell: ({ row }) => formatMoneda(row.original.monto)
  },
  { accessorKey: 'meses', header: 'Meses' },
  { accessorKey: 'metodo', header: 'Método' },
  {
    id: 'periodo',
    header: 'Periodo',
    cell: ({ row }) =>
      `${formatFecha(row.original.periodo_inicio)} — ${formatFecha(row.original.periodo_fin)}`
  },
  { accessorKey: 'referencia', header: 'Referencia' },
  {
    accessorKey: 'estado',
    header: 'Estado',
    cell: ({ row }) => h(
      UBadge,
      {
        variant: 'subtle',
        color: row.original.estado === 'confirmado' ? 'success' : 'neutral'
      },
      () => row.original.estado
    )
  }
]

async function recargar() {
  await Promise.all([refresh(), refreshPagos()])
  await cargarResumen(true)
}
</script>

<template>
  <UDashboardPanel id="suscripcion">
    <template #header>
      <UDashboardNavbar title="Suscripción">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <UButton
            icon="i-lucide-refresh-cw"
            color="neutral"
            variant="subtle"
            label="Actualizar"
            @click="recargar"
          />
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <UAlert
          v-if="status === 'error' || !suscripcion"
          color="warning"
          variant="subtle"
          icon="i-lucide-triangle-alert"
          title="Sin suscripción configurada"
          description="Este estudio todavía no tiene un plan asignado. Contacta al operador de la plataforma."
        />

        <template v-else>
          <UAlert
            v-if="suscripcion.bloqueado"
            color="error"
            variant="subtle"
            icon="i-lucide-lock"
            title="El estudio está en modo solo lectura"
            description="Puedes consultar y exportar tus datos, pero no crear ni editar registros hasta regularizar el pago."
          />

          <UAlert
            v-else-if="esTrial && (suscripcion.dias_restantes ?? 0) <= 5"
            color="warning"
            variant="subtle"
            icon="i-lucide-clock"
            :title="`Quedan ${suscripcion.dias_restantes} día(s) de prueba`"
            description="Activa un plan antes de que termine para no perder la posibilidad de editar."
          />

          <div class="grid gap-4 lg:grid-cols-3">
            <UCard class="lg:col-span-2">
              <div class="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p class="text-sm text-muted">
                    Plan actual
                  </p>
                  <p class="mt-1 text-2xl font-semibold">
                    {{ suscripcion.plan.nombre }}
                  </p>
                  <p class="mt-1 text-sm text-muted">
                    {{ suscripcion.plan.descripcion }}
                  </p>
                </div>
                <UBadge
                  v-if="estado"
                  :color="estado.color"
                  variant="subtle"
                  size="lg"
                >
                  {{ estado.label }}
                </UBadge>
              </div>

              <div class="mt-6 grid gap-4 sm:grid-cols-3">
                <div>
                  <p class="text-xs uppercase text-muted">
                    Precio mensual
                  </p>
                  <p class="mt-1 text-lg font-medium">
                    {{ formatMoneda(suscripcion.plan.precio_mensual) }}
                  </p>
                </div>
                <div>
                  <p class="text-xs uppercase text-muted">
                    {{ esTrial ? 'Prueba hasta' : 'Periodo pagado hasta' }}
                  </p>
                  <p class="mt-1 text-lg font-medium">
                    {{ formatFecha(vigencia) }}
                  </p>
                </div>
                <div>
                  <p class="text-xs uppercase text-muted">
                    Días restantes
                  </p>
                  <p
                    class="mt-1 text-lg font-medium"
                    :class="suscripcion.bloqueado ? 'text-error' : ''"
                  >
                    {{ suscripcion.dias_restantes ?? '—' }}
                  </p>
                </div>
              </div>
            </UCard>

            <UCard>
              <p class="text-sm font-medium">
                Uso del plan
              </p>

              <div class="mt-4 flex flex-col gap-4">
                <div>
                  <div class="flex items-center justify-between text-sm">
                    <span>Usuarios activos</span>
                    <span class="text-muted">
                      {{ suscripcion.uso.usuarios }} /
                      {{ limiteTexto(suscripcion.uso.usuarios_limite) }}
                    </span>
                  </div>
                  <UProgress
                    class="mt-2"
                    :model-value="porcentaje(
                      suscripcion.uso.usuarios,
                      suscripcion.uso.usuarios_limite
                    )"
                    :color="colorUso(porcentaje(
                      suscripcion.uso.usuarios,
                      suscripcion.uso.usuarios_limite
                    ))"
                  />
                </div>

                <div>
                  <div class="flex items-center justify-between text-sm">
                    <span>Expedientes activos</span>
                    <span class="text-muted">
                      {{ suscripcion.uso.expedientes }} /
                      {{ limiteTexto(suscripcion.uso.expedientes_limite) }}
                    </span>
                  </div>
                  <UProgress
                    class="mt-2"
                    :model-value="porcentaje(
                      suscripcion.uso.expedientes,
                      suscripcion.uso.expedientes_limite
                    )"
                    :color="colorUso(porcentaje(
                      suscripcion.uso.expedientes,
                      suscripcion.uso.expedientes_limite
                    ))"
                  />
                </div>

                <div>
                  <div class="flex items-center justify-between text-sm">
                    <span>Almacenamiento</span>
                    <span class="text-muted">
                      {{ suscripcion.uso.almacenamiento_mb }} MB /
                      {{ limiteTexto(
                        suscripcion.uso.almacenamiento_limite_mb,
                        ' MB'
                      ) }}
                    </span>
                  </div>
                  <UProgress
                    class="mt-2"
                    :model-value="porcentaje(
                      suscripcion.uso.almacenamiento_mb,
                      suscripcion.uso.almacenamiento_limite_mb
                    )"
                    :color="colorUso(porcentaje(
                      suscripcion.uso.almacenamiento_mb,
                      suscripcion.uso.almacenamiento_limite_mb
                    ))"
                  />
                </div>
              </div>
            </UCard>
          </div>

          <UCard>
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p class="text-sm font-medium">
                  Planes disponibles
                </p>
                <p class="text-xs text-muted">
                  El cambio de plan y el registro de pagos los gestiona el
                  operador de la plataforma.
                </p>
              </div>
            </div>

            <div class="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              <div
                v-for="plan in (planes ?? [])"
                :key="plan.id"
                class="flex flex-col rounded-lg border p-4"
                :class="plan.id === suscripcion.plan.id
                  ? 'border-primary ring-1 ring-primary'
                  : 'border-default'"
              >
                <div class="flex items-center justify-between gap-2">
                  <p class="font-semibold">
                    {{ plan.nombre }}
                  </p>
                  <UBadge
                    v-if="plan.id === suscripcion.plan.id"
                    color="primary"
                    variant="subtle"
                  >
                    Actual
                  </UBadge>
                </div>
                <p class="mt-2 text-2xl font-semibold">
                  {{ formatMoneda(plan.precio_mensual) }}
                  <span class="text-xs font-normal text-muted">/ mes</span>
                </p>
                <p class="mt-2 flex-1 text-sm text-muted">
                  {{ plan.descripcion }}
                </p>
                <ul class="mt-3 space-y-1 text-sm">
                  <li class="flex items-center gap-2">
                    <UIcon name="i-lucide-users" class="size-4 text-muted" />
                    {{ limiteTexto(plan.limite_usuarios, ' usuarios') }}
                  </li>
                  <li class="flex items-center gap-2">
                    <UIcon name="i-lucide-folder-open" class="size-4 text-muted" />
                    {{ limiteTexto(plan.limite_expedientes, ' expedientes') }}
                  </li>
                  <li class="flex items-center gap-2">
                    <UIcon name="i-lucide-hard-drive" class="size-4 text-muted" />
                    {{ limiteTexto(plan.limite_almacenamiento_mb, ' MB') }}
                  </li>
                </ul>
              </div>
            </div>
          </UCard>

          <UCard>
            <p class="text-sm font-medium">
              Historial de pagos
            </p>

            <UTable
              class="mt-2"
              :data="pagos ?? []"
              :columns="columnasPagos"
            >
              <template #empty>
                <div class="py-6 text-center text-sm text-muted">
                  Todavía no hay pagos registrados.
                </div>
              </template>
            </UTable>
          </UCard>
        </template>
      </div>
    </template>
  </UDashboardPanel>
</template>

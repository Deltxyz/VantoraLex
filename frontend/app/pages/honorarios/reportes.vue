<script setup lang="ts">
import type { ReporteIngresos } from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

function fechaISO(fecha: Date): string {
  const mes = String(fecha.getMonth() + 1).padStart(2, '0')
  const dia = String(fecha.getDate()).padStart(2, '0')
  return `${fecha.getFullYear()}-${mes}-${dia}`
}

const hoy = new Date()
const primeroDelMes = new Date(hoy.getFullYear(), hoy.getMonth(), 1)

const { user: me } = useAuth()

const desde = ref(fechaISO(primeroDelMes))
const hasta = ref(fechaISO(hoy))
const agrupacion = ref<'dia' | 'mes'>('mes')

const query = computed(() => ({
  desde: desde.value,
  hasta: hasta.value,
  agrupacion: agrupacion.value
}))

const { data, status, refresh } = await useApiFetch<ReporteIngresos>(
  '/honorarios/reportes/ingresos',
  {
    query,
    watch: [desde, hasta, agrupacion]
  }
)

const agrupacionItems = [
  { label: 'Por mes', value: 'mes' },
  { label: 'Por día', value: 'dia' }
]

const maxPeriodo = computed(() => {
  const montos = (data.value?.por_periodo ?? []).map(item => item.monto)
  return montos.length ? Math.max(...montos) : 0
})

const rangoLabel = computed(() =>
  `${formatFecha(desde.value)} — ${formatFecha(hasta.value)}`
)

function periodoLabel(periodo: string): string {
  if (agrupacion.value === 'dia') return formatFecha(periodo)
  const [anio, mes] = periodo.split('-').map(Number)
  return new Date(anio, (mes || 1) - 1, 1).toLocaleDateString('es-PE', {
    month: 'long',
    year: 'numeric'
  })
}

function anchoBarra(monto: number): string {
  if (maxPeriodo.value <= 0) return '0%'
  return `${Math.max(2, Math.round((monto / maxPeriodo.value) * 100))}%`
}

function setRango(meses: number) {
  const ahora = new Date()
  desde.value = fechaISO(
    new Date(ahora.getFullYear(), ahora.getMonth() - meses + 1, 1)
  )
  hasta.value = fechaISO(ahora)
}
</script>

<template>
  <UDashboardPanel id="honorarios-reportes">
    <template #header>
      <UDashboardNavbar title="Reporte de ingresos">
        <template #leading>
          <div class="flex items-center gap-2">
            <UDashboardSidebarCollapse />
            <UButton
              to="/honorarios"
              icon="i-lucide-arrow-left"
              color="neutral"
              variant="ghost"
              aria-label="Volver a honorarios"
            />
          </div>
        </template>

        <template #right>
          <UButton
            icon="i-lucide-refresh-cw"
            color="neutral"
            variant="subtle"
            aria-label="Actualizar reporte"
            :loading="status === 'pending'"
            @click="refresh()"
          />
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <p class="text-sm text-muted">
          Ingresos cobrados y estado de cartera de
          <strong>{{ me?.estudio_nombre }}</strong>.
          Ajusta el periodo para analizar la evolución de los pagos.
        </p>

        <div class="flex flex-col gap-3 sm:flex-row sm:items-end">
          <UFormField label="Desde" class="w-full sm:max-w-44">
            <UInput v-model="desde" type="date" class="w-full" />
          </UFormField>
          <UFormField label="Hasta" class="w-full sm:max-w-44">
            <UInput v-model="hasta" type="date" class="w-full" />
          </UFormField>
          <UFormField label="Agrupar" class="w-full sm:max-w-40">
            <USelect
              v-model="agrupacion"
              :items="agrupacionItems"
              class="w-full"
            />
          </UFormField>
          <div class="flex flex-wrap gap-2">
            <UButton
              label="Este mes"
              color="neutral"
              variant="subtle"
              size="sm"
              @click="setRango(1)"
            />
            <UButton
              label="3 meses"
              color="neutral"
              variant="subtle"
              size="sm"
              @click="setRango(3)"
            />
            <UButton
              label="Este año"
              color="neutral"
              variant="subtle"
              size="sm"
              @click="setRango(12)"
            />
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <UCard>
            <p class="text-sm text-muted">
              Cobrado en el periodo
            </p>
            <p class="mt-1 text-2xl font-semibold text-success">
              {{ formatMoneda(data?.total_cobrado ?? 0) }}
            </p>
            <p class="text-xs text-muted">
              {{ data?.total_pagos ?? 0 }} pago(s)
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Facturado histórico
            </p>
            <p class="mt-1 text-2xl font-semibold">
              {{ formatMoneda(data?.total_facturado ?? 0) }}
            </p>
            <p class="text-xs text-muted">
              {{ data?.cuentas_pendientes ?? 0 }} cuenta(s) abierta(s)
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Por cobrar
            </p>
            <p class="mt-1 text-2xl font-semibold text-warning">
              {{ formatMoneda(data?.total_por_cobrar ?? 0) }}
            </p>
            <p class="text-xs text-muted">
              Saldo de todas las cuentas
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Vencido
            </p>
            <p class="mt-1 text-2xl font-semibold text-error">
              {{ formatMoneda(data?.total_vencido ?? 0) }}
            </p>
            <p class="text-xs text-muted">
              {{ data?.cuentas_vencidas ?? 0 }} cuenta(s) en mora
            </p>
          </UCard>
        </div>

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <UCard class="lg:col-span-2">
            <template #header>
              <div class="flex items-center justify-between gap-2">
                <div>
                  <h2 class="font-semibold text-highlighted">
                    Ingresos por periodo
                  </h2>
                  <p class="text-xs text-muted">
                    {{ rangoLabel }}
                  </p>
                </div>
                <UBadge color="neutral" variant="subtle">
                  {{ data?.por_periodo.length ?? 0 }} periodo(s)
                </UBadge>
              </div>
            </template>

            <p
              v-if="status === 'pending'"
              class="text-sm text-muted"
            >
              Cargando ingresos…
            </p>
            <div
              v-else-if="!data || data.por_periodo.length === 0"
              class="flex flex-col items-center gap-2 py-10 text-center"
            >
              <UIcon name="i-lucide-chart-no-axes-column" class="size-8 text-muted" />
              <p class="text-sm font-medium">
                Sin pagos en el periodo
              </p>
              <p class="text-xs text-muted">
                Prueba con un rango de fechas más amplio.
              </p>
            </div>
            <div v-else class="flex flex-col gap-3">
              <div
                v-for="item in data.por_periodo"
                :key="item.periodo"
                class="flex flex-col gap-1"
              >
                <div class="flex items-center justify-between gap-3 text-sm">
                  <span class="first-letter:uppercase">
                    {{ periodoLabel(item.periodo) }}
                  </span>
                  <span class="font-medium">
                    {{ formatMoneda(item.monto) }}
                  </span>
                </div>
                <div class="h-2 overflow-hidden rounded-full bg-elevated">
                  <div
                    class="h-2 rounded-full bg-primary"
                    :style="{ width: anchoBarra(item.monto) }"
                  />
                </div>
                <p class="text-xs text-muted">
                  {{ item.pagos }} pago(s)
                </p>
              </div>
            </div>
          </UCard>

          <UCard>
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Por método de pago
              </h2>
            </template>

            <div
              v-if="data && data.por_metodo.length > 0"
              class="flex flex-col gap-3"
            >
              <div
                v-for="item in data.por_metodo"
                :key="item.metodo"
                class="flex items-center justify-between gap-3"
              >
                <div class="flex items-center gap-2">
                  <UIcon name="i-lucide-banknote" class="size-4 text-muted" />
                  <span class="text-sm">{{ metodoLabel(item.metodo) }}</span>
                </div>
                <div class="text-right">
                  <p class="font-medium">
                    {{ formatMoneda(item.monto) }}
                  </p>
                  <p class="text-xs text-muted">
                    {{ item.pagos }} pago(s)
                  </p>
                </div>
              </div>
            </div>
            <p v-else class="text-sm text-muted">
              Sin pagos registrados en el periodo.
            </p>
          </UCard>
        </div>
      </div>
    </template>
  </UDashboardPanel>
</template>

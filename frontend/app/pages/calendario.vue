<script setup lang="ts">
import {
  DateFormatter,
  endOfMonth,
  endOfWeek,
  getLocalTimeZone,
  isSameMonth,
  isToday,
  startOfMonth,
  startOfWeek,
  today
} from '@internationalized/date'
import type { CalendarDate } from '@internationalized/date'
import type { Actuacion, Plazo } from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const LOCALE = 'es-PE'
const DIAS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'] as const

const tz = getLocalTimeZone()
const { user: me } = useAuth()

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const { data: plazos, refresh: refreshPlazos } = await useApiFetch<Plazo[]>(
  '/plazos/'
)
const { data: audiencias, refresh: refreshAudiencias } = await useApiFetch<
  Actuacion[]
>('/actuaciones/?tipo=audiencia')

const vista = ref<'mes' | 'semana'>('mes')
const fechaBase = shallowRef(today(tz))
const mostrarCumplidos = ref(false)

interface EventoCalendario {
  id: string
  fecha: string
  titulo: string
  subtitulo: string
  color: 'error' | 'warning' | 'info' | 'neutral' | 'success' | 'primary'
  to: string
}

const eventos = computed<EventoCalendario[]>(() => {
  const lista: EventoCalendario[] = []
  for (const plazo of plazos.value ?? []) {
    if (plazo.estado === 'cumplido' && !mostrarCumplidos.value) continue
    lista.push({
      id: `plazo-${plazo.id}`,
      fecha: plazo.fecha_vencimiento,
      titulo: plazo.descripcion,
      subtitulo: plazo.expediente_codigo,
      color: plazoColor(plazo.prioridad),
      to: `/expedientes/${plazo.expediente_id}`
    })
  }
  for (const audiencia of audiencias.value ?? []) {
    lista.push({
      id: `audiencia-${audiencia.id}`,
      fecha: audiencia.fecha,
      titulo: audiencia.descripcion,
      subtitulo: audiencia.expediente_codigo,
      color: 'primary',
      to: `/expedientes/${audiencia.expediente_id}`
    })
  }
  return lista
})

const eventosPorDia = computed(() => {
  const mapa = new Map<string, EventoCalendario[]>()
  for (const evento of eventos.value) {
    const lista = mapa.get(evento.fecha) ?? []
    lista.push(evento)
    mapa.set(evento.fecha, lista)
  }
  return mapa
})

function eventosDelDia(dia: CalendarDate): EventoCalendario[] {
  return eventosPorDia.value.get(dia.toString()) ?? []
}

const inicioMes = computed(() => startOfMonth(fechaBase.value))
const finMes = computed(() => endOfMonth(fechaBase.value))
const inicioGrilla = computed(() =>
  startOfWeek(inicioMes.value, LOCALE, 'mon')
)

const diasMes = computed<CalendarDate[]>(() => {
  const dias: CalendarDate[] = []
  const fin = endOfWeek(finMes.value, LOCALE, 'mon')
  let dia = inicioGrilla.value
  while (dia.compare(fin) <= 0) {
    dias.push(dia)
    dia = dia.add({ days: 1 })
  }
  return dias
})

const inicioSemana = computed(() =>
  startOfWeek(fechaBase.value, LOCALE, 'mon')
)
const diasSemana = computed<CalendarDate[]>(() =>
  Array.from({ length: 7 }, (_, i) => inicioSemana.value.add({ days: i }))
)

const formatoMes = new DateFormatter(LOCALE, {
  month: 'long',
  year: 'numeric',
  timeZone: tz
})
const formatoDia = new DateFormatter(LOCALE, {
  day: '2-digit',
  month: 'short',
  timeZone: tz
})

function capitalizar(texto: string): string {
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

const titulo = computed(() => {
  if (vista.value === 'mes') {
    return capitalizar(formatoMes.format(inicioMes.value.toDate(tz)))
  }
  const desde = formatoDia.format(inicioSemana.value.toDate(tz))
  const hasta = formatoDia.format(
    inicioSemana.value.add({ days: 6 }).toDate(tz)
  )
  return `${desde} – ${hasta}`
})

const plazosPendientes = computed(() =>
  (plazos.value ?? []).filter(p => p.estado === 'pendiente')
)
const vencidos = computed(() =>
  plazosPendientes.value.filter(p => p.prioridad === 'vencido')
)

function mover(delta: number) {
  fechaBase.value = vista.value === 'mes'
    ? fechaBase.value.set({ day: 1 }).add({ months: delta })
    : fechaBase.value.add({ weeks: delta })
}

function irHoy() {
  fechaBase.value = today(tz)
}

function esHoy(dia: CalendarDate): boolean {
  return isToday(dia, tz)
}

function esDelMes(dia: CalendarDate): boolean {
  return isSameMonth(dia, inicioMes.value)
}

async function recargar() {
  await Promise.all([refreshPlazos(), refreshAudiencias()])
}
</script>

<template>
  <UDashboardPanel id="calendario">
    <template #header>
      <UDashboardNavbar title="Calendario">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <UButton
            icon="i-lucide-refresh-cw"
            color="neutral"
            variant="subtle"
            aria-label="Actualizar calendario"
            @click="recargar()"
          />
          <PlazoAddModal
            v-if="puedeGestionar"
            @created="recargar()"
          />
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <UCard>
            <p class="text-sm text-muted">
              Plazos pendientes
            </p>
            <p class="text-2xl font-semibold">
              {{ plazosPendientes.length }}
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Plazos vencidos
            </p>
            <p class="text-2xl font-semibold text-error">
              {{ vencidos.length }}
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Audiencias registradas
            </p>
            <p class="text-2xl font-semibold">
              {{ audiencias?.length ?? 0 }}
            </p>
          </UCard>
        </div>

        <div class="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div class="flex items-center gap-2">
            <UButton
              icon="i-lucide-chevron-left"
              color="neutral"
              variant="subtle"
              aria-label="Periodo anterior"
              @click="mover(-1)"
            />
            <UButton
              label="Hoy"
              color="neutral"
              variant="subtle"
              @click="irHoy"
            />
            <UButton
              icon="i-lucide-chevron-right"
              color="neutral"
              variant="subtle"
              aria-label="Periodo siguiente"
              @click="mover(1)"
            />
            <p class="ms-2 text-lg font-semibold text-highlighted">
              {{ titulo }}
            </p>
          </div>

          <div class="flex flex-wrap items-center gap-3">
            <UCheckbox
              v-model="mostrarCumplidos"
              label="Incluir cumplidos"
            />
            <div class="inline-flex rounded-md border border-default p-0.5">
              <UButton
                label="Mes"
                size="sm"
                :color="vista === 'mes' ? 'primary' : 'neutral'"
                :variant="vista === 'mes' ? 'solid' : 'ghost'"
                @click="vista = 'mes'"
              />
              <UButton
                label="Semana"
                size="sm"
                :color="vista === 'semana' ? 'primary' : 'neutral'"
                :variant="vista === 'semana' ? 'solid' : 'ghost'"
                @click="vista = 'semana'"
              />
            </div>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-2 text-xs text-muted">
          <UBadge color="error" variant="subtle" size="xs">
            Vencido
          </UBadge>
          <UBadge color="warning" variant="subtle" size="xs">
            Crítico
          </UBadge>
          <UBadge color="info" variant="subtle" size="xs">
            Próximo
          </UBadge>
          <UBadge color="neutral" variant="subtle" size="xs">
            Al día
          </UBadge>
          <UBadge color="primary" variant="subtle" size="xs">
            Audiencia
          </UBadge>
        </div>

        <div
          v-if="vista === 'mes'"
          class="overflow-hidden rounded-lg border border-default"
        >
          <div class="grid grid-cols-7 border-b border-default bg-elevated/50">
            <div
              v-for="dia in DIAS"
              :key="dia"
              class="px-2 py-2 text-center text-xs font-medium text-muted"
            >
              {{ dia }}
            </div>
          </div>

          <div class="grid grid-cols-7">
            <div
              v-for="dia in diasMes"
              :key="dia.toString()"
              class="min-h-24 border-e border-b border-default p-1.5"
            >
              <div class="mb-1 flex items-center justify-between">
                <span
                  class="flex size-6 items-center justify-center rounded-full text-xs"
                  :class="[
                    esHoy(dia) ? 'bg-primary font-semibold text-inverted' : '',
                    esDelMes(dia) ? 'text-highlighted' : 'text-dimmed'
                  ]"
                >
                  {{ dia.day }}
                </span>
              </div>

              <div class="flex flex-col gap-1">
                <NuxtLink
                  v-for="evento in eventosDelDia(dia).slice(0, 3)"
                  :key="evento.id"
                  :to="evento.to"
                  :title="`${evento.titulo} · ${evento.subtitulo}`"
                  class="block"
                >
                  <UBadge
                    :color="evento.color"
                    variant="subtle"
                    size="xs"
                    class="w-full justify-start truncate"
                  >
                    {{ evento.titulo }}
                  </UBadge>
                </NuxtLink>
                <p
                  v-if="eventosDelDia(dia).length > 3"
                  class="px-1 text-xs text-muted"
                >
                  +{{ eventosDelDia(dia).length - 3 }} más
                </p>
              </div>
            </div>
          </div>
        </div>

        <div v-else class="grid grid-cols-1 gap-3 sm:grid-cols-7">
          <div
            v-for="(dia, index) in diasSemana"
            :key="dia.toString()"
            class="flex flex-col gap-2 rounded-lg border border-default p-2"
            :class="esHoy(dia) ? 'ring-2 ring-primary' : ''"
          >
            <div class="flex items-baseline justify-between">
              <p class="text-xs font-medium text-muted">
                {{ DIAS[index] ?? '' }}
              </p>
              <p
                class="text-lg font-semibold"
                :class="esHoy(dia) ? 'text-primary' : 'text-highlighted'"
              >
                {{ dia.day }}
              </p>
            </div>

            <div class="flex flex-1 flex-col gap-1.5">
              <NuxtLink
                v-for="evento in eventosDelDia(dia)"
                :key="evento.id"
                :to="evento.to"
                :title="`${evento.titulo} · ${evento.subtitulo}`"
                class="block"
              >
                <UBadge
                  :color="evento.color"
                  variant="subtle"
                  size="xs"
                  class="w-full justify-start"
                >
                  {{ evento.titulo }}
                </UBadge>
                <p class="mt-1 truncate text-xs text-muted">
                  {{ evento.subtitulo }}
                </p>
              </NuxtLink>
              <p
                v-if="eventosDelDia(dia).length === 0"
                class="text-xs text-dimmed"
              >
                Sin eventos
              </p>
            </div>
          </div>
        </div>
      </div>
    </template>
  </UDashboardPanel>
</template>

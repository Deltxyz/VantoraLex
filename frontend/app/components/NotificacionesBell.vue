<script setup lang="ts">
import type { Notificacion } from '~/types'

defineProps<{
  collapsed?: boolean
}>()

const api = useApi()
const toast = useToast()
const abierto = ref(false)

const {
  data: notificaciones,
  status,
  refresh
} = await useApiFetch<Notificacion[]>('/recordatorios/?limit=20')

const noLeidas = computed(() =>
  (notificaciones.value ?? []).filter(n => !n.leida).length
)

watch(abierto, (valor) => {
  if (valor) refresh()
})

async function marcarLeida(notificacion: Notificacion) {
  if (notificacion.leida) return
  try {
    await api.patch(`/recordatorios/${notificacion.id}/leer`, {})
    await refresh()
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo marcar el recordatorio'),
      color: 'error'
    })
  }
}

async function marcarTodas() {
  try {
    await api.post('/recordatorios/leer-todas', {})
    await refresh()
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(
        error,
        'No se pudieron marcar los recordatorios'
      ),
      color: 'error'
    })
  }
}

function icono(tipo: string): string {
  return tipo === 'resumen_semanal'
    ? 'i-lucide-calendar-range'
    : 'i-lucide-calendar-check'
}
</script>

<template>
  <UPopover v-model:open="abierto">
    <div class="relative">
      <UButton
        :label="collapsed ? undefined : 'Recordatorios'"
        icon="i-lucide-bell"
        color="neutral"
        variant="ghost"
        block
        :square="collapsed"
        aria-label="Recordatorios"
      />
      <UBadge
        v-if="noLeidas > 0"
        :label="String(noLeidas)"
        color="error"
        size="xs"
        class="pointer-events-none absolute -top-1 -right-1"
      />
    </div>

    <template #content>
      <div class="flex w-80 max-w-[calc(100vw-2rem)] flex-col">
        <div class="flex items-center justify-between gap-2 border-b border-default px-3 py-2">
          <p class="text-sm font-semibold">
            Recordatorios
          </p>
          <UButton
            v-if="noLeidas > 0"
            label="Marcar todas"
            size="xs"
            color="neutral"
            variant="ghost"
            @click="marcarTodas"
          />
        </div>

        <p
          v-if="status === 'pending'"
          class="px-3 py-4 text-sm text-muted"
        >
          Cargando…
        </p>
        <p
          v-else-if="!notificaciones || notificaciones.length === 0"
          class="px-3 py-6 text-center text-sm text-muted"
        >
          Sin recordatorios. El resumen diario o semanal aparecerá aquí.
        </p>
        <ul v-else class="max-h-96 divide-y divide-default overflow-y-auto">
          <li
            v-for="notificacion in notificaciones"
            :key="notificacion.id"
            class="px-3 py-3"
          >
            <div class="flex items-start gap-2">
              <UIcon
                :name="icono(notificacion.tipo)"
                class="mt-0.5 size-4 shrink-0 text-primary"
              />
              <div class="min-w-0 flex-1">
                <p class="text-sm font-medium">
                  {{ notificacion.titulo }}
                </p>
                <p class="text-xs text-muted">
                  {{ notificacion.detalle }}
                </p>
                <p class="mt-0.5 text-xs text-dimmed">
                  {{ formatFechaHora(notificacion.created_at) }}
                </p>
              </div>
              <UButton
                v-if="!notificacion.leida"
                icon="i-lucide-check"
                color="neutral"
                variant="ghost"
                size="xs"
                aria-label="Marcar como leída"
                @click="marcarLeida(notificacion)"
              />
            </div>

            <div
              v-if="notificacion.plazos.length"
              class="mt-2 flex flex-col gap-1 ps-6"
            >
              <NuxtLink
                v-for="plazo in notificacion.plazos.slice(0, 3)"
                :key="plazo.id"
                :to="`/expedientes/${plazo.expediente_id}`"
                class="flex items-center justify-between gap-2 rounded bg-elevated/40 px-2 py-1 text-xs hover:bg-elevated"
              >
                <span class="truncate">{{ plazo.descripcion }}</span>
                <span class="shrink-0 text-muted">
                  {{ formatFecha(plazo.fecha_vencimiento) }}
                </span>
              </NuxtLink>
              <p
                v-if="notificacion.plazos.length > 3"
                class="text-xs text-dimmed"
              >
                +{{ notificacion.plazos.length - 3 }} más
              </p>
            </div>
          </li>
        </ul>
      </div>
    </template>
  </UPopover>
</template>

<script setup lang="ts">
import type { Cliente, Expediente, Honorario } from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const route = useRoute()
const clienteId = Number(route.params.id)
const { user: me } = useAuth()

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const {
  data: cliente,
  status: clienteStatus,
  error: clienteError,
  refresh: refreshCliente
} = await useApiFetch<Cliente>(`/clientes/${clienteId}`)

const {
  data: expedientes,
  status: expedientesStatus,
  refresh: refreshExpedientes
} = await useApiFetch<Expediente[]>(
  `/expedientes/?cliente_id=${clienteId}`
)

const {
  data: honorarios,
  status: honorariosStatus,
  refresh: refreshHonorarios
} = await useApiFetch<Honorario[]>(
  `/honorarios/?cliente_id=${clienteId}`
)

const honorarioOpen = ref(false)

const activos = computed(() =>
  (expedientes.value ?? []).filter(e => e.estado === 'activo')
)

const saldoHonorarios = computed(() =>
  (honorarios.value ?? []).reduce((total, h) => total + h.saldo, 0)
)

function iniciales(nombre: string): string {
  return nombre
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map(parte => parte[0]?.toUpperCase() ?? '')
    .join('')
}
</script>

<template>
  <UDashboardPanel id="cliente-detalle">
    <template #header>
      <UDashboardNavbar :title="cliente?.nombre ?? 'Cliente'">
        <template #leading>
          <div class="flex items-center gap-2">
            <UDashboardSidebarCollapse />
            <UButton
              to="/clientes"
              icon="i-lucide-arrow-left"
              color="neutral"
              variant="ghost"
              aria-label="Volver a clientes"
            />
          </div>
        </template>

        <template #right>
          <div v-if="cliente && puedeGestionar" class="flex items-center gap-2">
            <ClienteAddModal :cliente="cliente" @saved="refreshCliente" />
            <ExpedienteAddModal
              :cliente-id="cliente.id"
              @created="refreshExpedientes"
            />
            <UButton
              label="Honorario"
              icon="i-lucide-wallet"
              color="primary"
              variant="subtle"
              @click="honorarioOpen = true"
            />
          </div>
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div v-if="cliente" class="flex flex-col gap-4">
        <UCard>
          <div class="flex flex-col items-start gap-4 sm:flex-row sm:items-center">
            <UAvatar
              :alt="cliente.nombre"
              :text="iniciales(cliente.nombre)"
              size="3xl"
            />
            <div class="min-w-0 flex-1">
              <p class="text-xl font-semibold text-highlighted">
                {{ cliente.nombre }}
              </p>
              <p class="text-sm text-muted">
                {{ cliente.numero_documento
                  ? `${cliente.tipo_documento} ${cliente.numero_documento}`
                  : 'Sin documento registrado' }}
              </p>
            </div>
            <div class="flex gap-2">
              <UBadge color="primary" variant="subtle">
                {{ activos.length }} activo(s)
              </UBadge>
              <UBadge color="neutral" variant="subtle">
                {{ cliente.expedientes_count }} expediente(s)
              </UBadge>
            </div>
          </div>
        </UCard>

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <UCard>
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Contacto
              </h2>
            </template>

            <dl class="flex flex-col gap-3 text-sm">
              <div class="flex items-center justify-between gap-4">
                <dt class="text-muted">
                  Teléfono
                </dt>
                <dd class="font-medium">
                  {{ cliente.telefono || '—' }}
                </dd>
              </div>
              <USeparator />
              <div class="flex items-center justify-between gap-4">
                <dt class="text-muted">
                  Correo
                </dt>
                <dd class="truncate font-medium">
                  {{ cliente.email || '—' }}
                </dd>
              </div>
              <USeparator />
              <div class="flex items-start justify-between gap-4">
                <dt class="text-muted">
                  Dirección
                </dt>
                <dd class="text-right font-medium">
                  {{ cliente.direccion || '—' }}
                </dd>
              </div>
            </dl>
          </UCard>

          <UCard class="lg:col-span-2">
            <template #header>
              <h2 class="font-semibold text-highlighted">
                Notas
              </h2>
            </template>

            <p class="text-sm text-muted">
              {{ cliente.notas || 'Sin notas. Puedes agregar referencias o cómo llegó el cliente.' }}
            </p>
          </UCard>
        </div>

        <section class="flex flex-col gap-3">
          <div class="flex items-center justify-between">
            <h2 class="text-lg font-semibold">
              Expedientes del cliente
            </h2>
            <UBadge color="neutral" variant="subtle">
              {{ expedientes?.length ?? 0 }} registro(s)
            </UBadge>
          </div>

          <UCard>
            <p
              v-if="expedientesStatus === 'pending'"
              class="text-sm text-muted"
            >
              Cargando expedientes…
            </p>
            <div v-else-if="!expedientes || expedientes.length === 0" class="flex flex-col gap-3">
              <p class="text-sm text-muted">
                Este cliente aún no tiene expedientes. Registra el primero para
                controlar sus plazos fatales.
              </p>
              <ExpedienteAddModal
                v-if="puedeGestionar"
                :cliente-id="cliente.id"
                @created="refreshExpedientes"
              />
            </div>
            <div v-else class="grid grid-cols-1 gap-3 md:grid-cols-2">
              <NuxtLink
                v-for="expediente in expedientes"
                :key="expediente.id"
                :to="`/expedientes/${expediente.id}`"
                class="rounded-lg border border-default p-3 transition hover:bg-elevated/50"
              >
                <div class="flex items-start justify-between gap-2">
                  <p class="font-medium">
                    {{ expediente.codigo }}
                  </p>
                  <UBadge
                    :color="expediente.estado === 'activo' ? 'success' : 'neutral'"
                    variant="subtle"
                  >
                    {{ expediente.estado === 'activo' ? 'Activo' : 'Archivado' }}
                  </UBadge>
                </div>
                <p class="mt-1 text-sm text-muted">
                  {{ expediente.materia }} · {{ expediente.juzgado || 'Sin juzgado' }}
                </p>
                <p class="mt-1 text-xs text-muted">
                  {{ expediente.plazos_pendientes }} plazo(s) pendiente(s)
                  <span v-if="expediente.proximo_vencimiento">
                    · vence {{ formatFecha(expediente.proximo_vencimiento) }}
                  </span>
                </p>
              </NuxtLink>
            </div>
          </UCard>
        </section>

        <section class="flex flex-col gap-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 class="text-lg font-semibold">
                Honorarios del cliente
              </h2>
              <p class="text-xs text-muted">
                Saldo pendiente: {{ formatMoneda(saldoHonorarios) }}
              </p>
            </div>
            <div class="flex items-center gap-2">
              <UBadge color="neutral" variant="subtle">
                {{ honorarios?.length ?? 0 }} cuenta(s)
              </UBadge>
              <UButton
                v-if="puedeGestionar"
                label="Nuevo honorario"
                icon="i-lucide-plus"
                color="primary"
                variant="subtle"
                size="sm"
                @click="honorarioOpen = true"
              />
            </div>
          </div>

          <UCard>
            <p
              v-if="honorariosStatus === 'pending'"
              class="text-sm text-muted"
            >
              Cargando honorarios…
            </p>
            <p
              v-else-if="!honorarios || honorarios.length === 0"
              class="text-sm text-muted"
            >
              Este cliente aún no tiene honorarios registrados.
            </p>
            <div v-else class="grid grid-cols-1 gap-3 md:grid-cols-2">
              <NuxtLink
                v-for="honorario in honorarios"
                :key="honorario.id"
                :to="`/honorarios/${honorario.id}`"
                class="rounded-lg border border-default p-3 transition hover:bg-elevated/50"
              >
                <div class="flex items-start justify-between gap-2">
                  <p class="font-medium">
                    {{ honorario.concepto }}
                  </p>
                  <UBadge
                    :color="honorarioColor(honorario.estado)"
                    variant="subtle"
                  >
                    {{ honorarioLabel(honorario.estado) }}
                  </UBadge>
                </div>
                <p class="mt-1 text-sm text-muted">
                  {{ honorario.expediente_codigo ?? 'Cuenta directa' }}
                  · vence {{ formatFecha(honorario.fecha_vencimiento) }}
                </p>
                <p class="mt-1 text-sm">
                  Saldo:
                  <strong
                    :class="honorario.saldo > 0 ? 'text-warning' : 'text-success'"
                  >
                    {{ formatMoneda(honorario.saldo) }}
                  </strong>
                </p>
              </NuxtLink>
            </div>
          </UCard>
        </section>

        <HonorarioFormModal
          v-if="cliente && puedeGestionar"
          v-model:open="honorarioOpen"
          :cliente-id="cliente.id"
          @saved="refreshHonorarios"
        />
      </div>

      <UAlert
        v-else-if="clienteError || clienteStatus !== 'pending'"
        color="error"
        variant="subtle"
        icon="i-lucide-contact-round"
        title="Cliente no encontrado"
        description="El cliente no existe o pertenece a otro estudio."
      />
    </template>
  </UDashboardPanel>
</template>

<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import type { Honorario, Pago } from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const UButton = resolveComponent('UButton')

const route = useRoute()
const api = useApi()
const toast = useToast()
const { user: me } = useAuth()

const honorarioId = Number(route.params.id)

const {
  data: honorario,
  status: honorarioStatus,
  error: honorarioError,
  refresh: refreshHonorario
} = await useApiFetch<Honorario>(`/honorarios/${honorarioId}`)

const {
  data: pagos,
  status: pagosStatus,
  refresh: refreshPagos
} = await useApiFetch<Pago[]>(`/honorarios/${honorarioId}/pagos`)

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const puedePagar = computed(() =>
  puedeGestionar.value && (honorario.value?.saldo ?? 0) > 0
)

const porcentajePagado = computed(() => {
  const actual = honorario.value
  if (!actual || actual.monto_total <= 0) return 0
  return Math.min(100, Math.round(
    (actual.monto_pagado / actual.monto_total) * 100
  ))
})

const editOpen = ref(false)
const pagoOpen = ref(false)

async function refrescarTodo() {
  await Promise.all([refreshHonorario(), refreshPagos()])
}

async function eliminarPago(pago: Pago) {
  if (!window.confirm(
    `¿Eliminar el pago de ${formatMoneda(pago.monto)}?`
  )) return

  try {
    await api.del(`/honorarios/${honorarioId}/pagos/${pago.id}`)
    toast.add({
      title: 'Pago eliminado',
      description: formatMoneda(pago.monto),
      color: 'neutral'
    })
    await refrescarTodo()
  } catch (error) {
    toast.add({
      title: 'No se pudo eliminar el pago',
      description: apiErrorDetail(error, 'Intenta nuevamente'),
      color: 'error'
    })
  }
}

async function eliminarHonorario() {
  if (!honorario.value) return
  if (!window.confirm(
    `¿Eliminar el honorario "${honorario.value.concepto}"?`
  )) return

  try {
    await api.del(`/honorarios/${honorarioId}`)
    toast.add({
      title: 'Honorario eliminado',
      description: honorario.value.concepto,
      color: 'neutral'
    })
    await navigateTo('/honorarios')
  } catch (error) {
    toast.add({
      title: 'No se pudo eliminar el honorario',
      description: apiErrorDetail(error, 'Intenta nuevamente'),
      color: 'error'
    })
  }
}

const columns: TableColumn<Pago>[] = [
  {
    accessorKey: 'fecha',
    header: 'Fecha',
    cell: ({ row }) => formatFecha(row.original.fecha)
  },
  {
    accessorKey: 'monto',
    header: 'Monto',
    cell: ({ row }) => h(
      'span',
      { class: 'font-semibold text-success' },
      formatMoneda(row.original.monto)
    )
  },
  {
    accessorKey: 'metodo',
    header: 'Método',
    cell: ({ row }) => metodoLabel(row.original.metodo)
  },
  {
    accessorKey: 'referencia',
    header: 'Referencia',
    cell: ({ row }) => h('div', {}, [
      h('p', {}, row.original.referencia || '—'),
      h(
        'p',
        { class: 'text-xs text-muted' },
        row.original.comprobante_numero
          ? `${comprobanteLabel(row.original.comprobante_tipo)} ${row.original.comprobante_numero}`
          : comprobanteLabel(row.original.comprobante_tipo)
      )
    ])
  },
  {
    accessorKey: 'registrado_por_nombre',
    header: 'Registrado por',
    cell: ({ row }) => row.original.registrado_por_nombre ?? '—'
  },
  {
    header: '',
    id: 'actions',
    cell: ({ row }) => h(
      'div',
      { class: 'text-right' },
      h(UButton, {
        'icon': 'i-lucide-trash-2',
        'color': 'error',
        'variant': 'ghost',
        'size': 'xs',
        'class': 'ml-auto',
        'aria-label': 'Eliminar pago',
        'disabled': !puedeGestionar.value,
        'onClick': () => eliminarPago(row.original)
      })
    )
  }
]
</script>

<template>
  <UDashboardPanel id="honorario-detalle">
    <template #header>
      <UDashboardNavbar :title="honorario?.concepto ?? 'Honorario'">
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
          <div v-if="puedeGestionar && honorario" class="flex items-center gap-2">
            <UButton
              label="Editar"
              icon="i-lucide-pencil"
              color="neutral"
              variant="subtle"
              @click="editOpen = true"
            />
            <UButton
              v-if="puedePagar"
              label="Registrar pago"
              icon="i-lucide-hand-coins"
              color="primary"
              @click="pagoOpen = true"
            />
            <UButton
              icon="i-lucide-trash-2"
              color="error"
              variant="ghost"
              aria-label="Eliminar honorario"
              :disabled="honorario.pagos_count > 0"
              @click="eliminarHonorario"
            />
          </div>
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div v-if="honorario" class="flex flex-col gap-4">
        <UAlert
          v-if="honorario.estado === 'vencido'"
          color="error"
          variant="subtle"
          icon="i-lucide-triangle-alert"
          :title="`Cuenta vencida: ${formatMoneda(honorario.saldo)} pendientes`"
          :description="`${honorarioDiasLabel(honorario)}. Registra el pago o contacta al cliente.`"
        />

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <UCard class="lg:col-span-2">
            <div class="grid grid-cols-2 gap-4 lg:grid-cols-3">
              <div>
                <p class="text-xs uppercase text-muted">
                  Cliente
                </p>
                <NuxtLink
                  :to="`/clientes/${honorario.cliente_id}`"
                  class="font-medium hover:underline"
                >
                  {{ honorario.cliente }}
                </NuxtLink>
              </div>
              <div>
                <p class="text-xs uppercase text-muted">
                  Expediente
                </p>
                <NuxtLink
                  v-if="honorario.expediente_id"
                  :to="`/expedientes/${honorario.expediente_id}`"
                  class="font-medium hover:underline"
                >
                  {{ honorario.expediente_codigo }}
                </NuxtLink>
                <p v-else class="font-medium">
                  Cuenta directa del cliente
                </p>
              </div>
              <div>
                <p class="text-xs uppercase text-muted">
                  Estado
                </p>
                <UBadge
                  :color="honorarioColor(honorario.estado)"
                  variant="subtle"
                >
                  {{ honorarioLabel(honorario.estado) }}
                </UBadge>
              </div>
              <div>
                <p class="text-xs uppercase text-muted">
                  Emisión
                </p>
                <p class="font-medium">
                  {{ formatFecha(honorario.fecha_emision) }}
                </p>
              </div>
              <div>
                <p class="text-xs uppercase text-muted">
                  Vencimiento
                </p>
                <p class="font-medium">
                  {{ formatFecha(honorario.fecha_vencimiento) }}
                </p>
                <p class="text-xs text-muted">
                  {{ honorarioDiasLabel(honorario) }}
                </p>
              </div>
              <div>
                <p class="text-xs uppercase text-muted">
                  Comprobante
                </p>
                <p class="font-medium">
                  {{ comprobanteLabel(honorario.comprobante_tipo) }}
                </p>
                <p
                  v-if="honorario.comprobante_numero"
                  class="text-xs text-muted"
                >
                  {{ honorario.comprobante_numero }}
                </p>
              </div>
            </div>
          </UCard>

          <UCard>
            <div class="flex flex-col gap-3">
              <div class="flex items-center justify-between gap-2">
                <p class="text-sm text-muted">
                  Total
                </p>
                <p class="text-xl font-semibold">
                  {{ formatMoneda(honorario.monto_total) }}
                </p>
              </div>
              <USeparator />
              <div class="flex items-center justify-between gap-2">
                <p class="text-sm text-muted">
                  Pagado
                </p>
                <p class="font-medium text-success">
                  {{ formatMoneda(honorario.monto_pagado) }}
                </p>
              </div>
              <div class="flex items-center justify-between gap-2">
                <p class="text-sm text-muted">
                  Saldo
                </p>
                <p
                  class="text-lg font-semibold"
                  :class="honorario.saldo > 0 ? 'text-warning' : 'text-success'"
                >
                  {{ formatMoneda(honorario.saldo) }}
                </p>
              </div>
              <div class="h-2 overflow-hidden rounded-full bg-elevated">
                <div
                  class="h-2 rounded-full bg-primary transition-all"
                  :style="{ width: `${porcentajePagado}%` }"
                />
              </div>
              <p class="text-xs text-muted">
                {{ porcentajePagado }}% cobrado · {{ honorario.pagos_count }} pago(s)
              </p>
            </div>
          </UCard>
        </div>

        <UCard v-if="honorario.notas">
          <template #header>
            <h2 class="font-semibold text-highlighted">
              Notas
            </h2>
          </template>
          <p class="text-sm text-muted">
            {{ honorario.notas }}
          </p>
        </UCard>

        <section class="flex flex-col gap-3">
          <div class="flex items-center justify-between">
            <div>
              <h2 class="text-lg font-semibold">
                Pagos registrados
              </h2>
              <p class="text-xs text-muted">
                Los pagos parciales actualizan el saldo y el estado de la cuenta.
              </p>
            </div>
            <UButton
              v-if="puedePagar"
              label="Registrar pago"
              icon="i-lucide-plus"
              color="primary"
              variant="subtle"
              size="sm"
              @click="pagoOpen = true"
            />
          </div>

          <UCard :ui="{ body: 'p-0 sm:p-0' }">
            <div
              v-if="pagosStatus === 'pending'"
              class="px-4 py-6 text-center text-sm text-muted"
            >
              Cargando pagos…
            </div>
            <div
              v-else-if="!pagos || pagos.length === 0"
              class="flex flex-col items-center gap-2 px-4 py-10 text-center"
            >
              <UIcon name="i-lucide-hand-coins" class="size-8 text-muted" />
              <p class="text-sm font-medium">
                Sin pagos registrados
              </p>
              <p class="text-xs text-muted">
                Registra el primer pago total o parcial de este honorario.
              </p>
              <UButton
                v-if="puedePagar"
                label="Registrar pago"
                icon="i-lucide-plus"
                color="primary"
                variant="subtle"
                size="xs"
                @click="pagoOpen = true"
              />
            </div>
            <UTable
              v-else
              :data="pagos"
              :columns="columns"
              :ui="{
                base: 'border-separate border-spacing-0',
                thead: '[&>tr]:bg-elevated/50 [&>tr]:after:content-none',
                tbody: '[&>tr]:last:[&>td]:border-b-0',
                th: 'py-2 first:rounded-l-lg last:rounded-r-lg border-y border-default first:border-l last:border-r',
                td: 'border-b border-default',
                separator: 'h-0'
              }"
            />
          </UCard>
        </section>
      </div>

      <UAlert
        v-else-if="honorarioError || honorarioStatus !== 'pending'"
        color="error"
        variant="subtle"
        icon="i-lucide-wallet"
        title="Honorario no encontrado"
        description="La cuenta no existe o pertenece a otro estudio."
      />

      <HonorarioFormModal
        v-if="puedeGestionar && honorario"
        v-model:open="editOpen"
        :honorario="honorario"
        @saved="refrescarTodo"
      />
      <HonorarioPagoModal
        v-if="puedeGestionar && honorario"
        v-model:open="pagoOpen"
        :honorario="honorario"
        @saved="refrescarTodo"
      />
    </template>
  </UDashboardPanel>
</template>

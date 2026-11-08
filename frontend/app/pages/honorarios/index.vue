<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import { getPaginationRowModel } from '@tanstack/table-core'
import type {
  Cliente,
  Honorario,
  HonorarioEstado,
  HonorarioResumen
} from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const UBadge = resolveComponent('UBadge')
const UButton = resolveComponent('UButton')
const UDropdownMenu = resolveComponent('UDropdownMenu')
const NuxtLink = resolveComponent('NuxtLink')

const api = useApi()
const toast = useToast()
const table = useTemplateRef('table')
const { user: me } = useAuth()

const {
  data,
  status,
  refresh
} = await useApiFetch<Honorario[]>('/honorarios/')
const {
  data: resumen,
  refresh: refreshResumen
} = await useApiFetch<HonorarioResumen>('/honorarios/resumen')
const { data: clientes } = await useApiFetch<Cliente[]>('/clientes/')

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const busqueda = ref('')
const filtroEstado = ref<'todos' | HonorarioEstado>('todos')
const filtroCliente = ref(0)

const crearOpen = ref(false)
const editarOpen = ref(false)
const pagoOpen = ref(false)
const seleccionado = ref<Honorario | null>(null)

const estadoItems = [
  { label: 'Todos los estados', value: 'todos' },
  { label: 'Pendientes', value: 'pendiente' },
  { label: 'Parciales', value: 'parcial' },
  { label: 'Vencidos', value: 'vencido' },
  { label: 'Pagados', value: 'pagado' }
]

const clienteItems = computed(() => [
  { label: 'Todos los clientes', value: 0 },
  ...(clientes.value ?? []).map(cliente => ({
    label: cliente.nombre,
    value: cliente.id
  }))
])

const filtrados = computed(() => {
  const termino = busqueda.value.trim().toLowerCase()
  return (data.value ?? []).filter((honorario) => {
    if (filtroEstado.value !== 'todos' && honorario.estado !== filtroEstado.value) {
      return false
    }
    if (filtroCliente.value && honorario.cliente_id !== filtroCliente.value) {
      return false
    }
    if (!termino) return true
    return `${honorario.cliente} ${honorario.concepto} `
      .concat(`${honorario.expediente_codigo ?? ''} `)
      .concat(`${honorario.comprobante_numero ?? ''}`)
      .toLowerCase()
      .includes(termino)
  })
})

const porCobrar = computed(() => resumen.value?.total_por_cobrar ?? 0)
const vencido = computed(() => resumen.value?.total_vencido ?? 0)
const cobrado = computed(() => resumen.value?.total_cobrado ?? 0)
const pendientes = computed(() => resumen.value?.cuentas_pendientes ?? 0)

async function refrescar() {
  await Promise.all([refresh(), refreshResumen()])
}

function abrirEdicion(honorario: Honorario) {
  seleccionado.value = honorario
  editarOpen.value = true
}

function abrirPago(honorario: Honorario) {
  seleccionado.value = honorario
  pagoOpen.value = true
}

async function eliminar(honorario: Honorario) {
  if (!window.confirm(
    `¿Eliminar el honorario "${honorario.concepto}"?`
  )) return

  try {
    await api.del(`/honorarios/${honorario.id}`)
    toast.add({
      title: 'Honorario eliminado',
      description: honorario.concepto,
      color: 'neutral'
    })
    await refrescar()
  } catch (error) {
    toast.add({
      title: 'No se pudo eliminar',
      description: apiErrorDetail(error, 'Intenta nuevamente'),
      color: 'error'
    })
  }
}

function getRowItems(honorario: Honorario): DropdownMenuItem[][] {
  return [
    [
      {
        label: 'Ver detalle',
        icon: 'i-lucide-eye',
        onSelect: () => navigateTo(`/honorarios/${honorario.id}`)
      },
      {
        label: 'Registrar pago',
        icon: 'i-lucide-hand-coins',
        disabled: !puedeGestionar.value || honorario.saldo <= 0,
        onSelect: () => abrirPago(honorario)
      },
      {
        label: 'Editar',
        icon: 'i-lucide-pencil',
        disabled: !puedeGestionar.value,
        onSelect: () => abrirEdicion(honorario)
      }
    ],
    [
      {
        label: 'Eliminar',
        icon: 'i-lucide-trash-2',
        color: 'error',
        disabled: !puedeGestionar.value || honorario.pagos_count > 0,
        onSelect: () => eliminar(honorario)
      }
    ]
  ]
}

const columns: TableColumn<Honorario>[] = [
  {
    accessorKey: 'cliente',
    header: 'Cliente',
    cell: ({ row }) => h('div', {}, [
      h(
        NuxtLink,
        {
          to: `/clientes/${row.original.cliente_id}`,
          class: 'font-medium hover:underline'
        },
        () => row.original.cliente
      ),
      h(
        'p',
        { class: 'text-xs text-muted' },
        row.original.expediente_id
          ? row.original.expediente_codigo
          : 'Cuenta directa del cliente'
      )
    ])
  },
  {
    accessorKey: 'concepto',
    header: 'Concepto',
    cell: ({ row }) => h('div', {}, [
      h(
        NuxtLink,
        {
          to: `/honorarios/${row.original.id}`,
          class: 'font-medium hover:underline'
        },
        () => row.original.concepto
      ),
      h(
        'p',
        { class: 'text-xs text-muted' },
        `${row.original.pagos_count} pago(s) · ${comprobanteLabel(row.original.comprobante_tipo)}`
      )
    ])
  },
  {
    accessorKey: 'monto_total',
    header: 'Monto',
    cell: ({ row }) => h('div', {}, [
      h('p', { class: 'font-medium' }, formatMoneda(row.original.monto_total)),
      h(
        'p',
        { class: 'text-xs text-muted' },
        `Pagado: ${formatMoneda(row.original.monto_pagado)}`
      )
    ])
  },
  {
    accessorKey: 'saldo',
    header: 'Saldo',
    cell: ({ row }) => h(
      'p',
      {
        class: row.original.saldo > 0
          ? 'font-semibold text-warning'
          : 'font-semibold text-success'
      },
      formatMoneda(row.original.saldo)
    )
  },
  {
    accessorKey: 'fecha_vencimiento',
    header: 'Vencimiento',
    cell: ({ row }) => h('div', {}, [
      h('p', {}, formatFecha(row.original.fecha_vencimiento)),
      h(
        'p',
        {
          class: row.original.estado === 'vencido'
            ? 'text-xs font-medium text-error'
            : 'text-xs text-muted'
        },
        honorarioDiasLabel(row.original)
      )
    ])
  },
  {
    accessorKey: 'estado',
    header: 'Estado',
    cell: ({ row }) => h(
      UBadge,
      {
        color: honorarioColor(row.original.estado),
        variant: 'subtle'
      },
      () => honorarioLabel(row.original.estado)
    )
  },
  {
    header: '',
    id: 'actions',
    cell: ({ row }) => h(
      'div',
      { class: 'text-right' },
      h(
        UDropdownMenu,
        {
          content: { align: 'end' },
          items: getRowItems(row.original)
        },
        () => h(UButton, {
          'icon': 'i-lucide-ellipsis-vertical',
          'color': 'neutral',
          'variant': 'ghost',
          'class': 'ml-auto',
          'aria-label': 'Acciones'
        })
      )
    )
  }
]

const pagination = ref({ pageIndex: 0, pageSize: 10 })
</script>

<template>
  <UDashboardPanel id="honorarios">
    <template #header>
      <UDashboardNavbar title="Honorarios y pagos">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <div class="flex items-center gap-2">
            <ExportMenu
              recurso="honorarios"
              :query="{
                estado: filtroEstado === 'todos' ? undefined : filtroEstado,
                cliente_id: filtroCliente || undefined
              }"
            />
            <UButton
              to="/honorarios/reportes"
              label="Reporte"
              icon="i-lucide-chart-no-axes-column"
              color="neutral"
              variant="subtle"
            />
            <UButton
              v-if="puedeGestionar"
              label="Nuevo honorario"
              icon="i-lucide-plus"
              color="primary"
              @click="crearOpen = true"
            />
          </div>
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <p class="text-sm text-muted">
          Cuentas por cobrar de <strong>{{ me?.estudio_nombre }}</strong>.
          Registra honorarios por cliente o expediente, sus pagos parciales y
          los comprobantes emitidos.
        </p>

        <UAlert
          v-if="vencido > 0"
          color="error"
          variant="subtle"
          icon="i-lucide-triangle-alert"
          :title="`${formatMoneda(vencido)} en cuentas vencidas`"
          :description="`${resumen?.cuentas_vencidas ?? 0} honorario(s) pasaron su fecha de vencimiento sin pagarse por completo.`"
        />

        <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <UCard>
            <div class="flex items-start justify-between gap-2">
              <div>
                <p class="text-sm text-muted">
                  Por cobrar
                </p>
                <p class="mt-1 text-2xl font-semibold text-warning">
                  {{ formatMoneda(porCobrar) }}
                </p>
                <p class="text-xs text-muted">
                  {{ pendientes }} cuenta(s) abierta(s)
                </p>
              </div>
              <UIcon name="i-lucide-wallet" class="size-5 text-warning" />
            </div>
          </UCard>
          <UCard>
            <div class="flex items-start justify-between gap-2">
              <div>
                <p class="text-sm text-muted">
                  Vencido
                </p>
                <p class="mt-1 text-2xl font-semibold text-error">
                  {{ formatMoneda(vencido) }}
                </p>
                <p class="text-xs text-muted">
                  {{ resumen?.cuentas_vencidas ?? 0 }} cuenta(s)
                </p>
              </div>
              <UIcon
                name="i-lucide-triangle-alert"
                class="size-5 text-error"
              />
            </div>
          </UCard>
          <UCard>
            <div class="flex items-start justify-between gap-2">
              <div>
                <p class="text-sm text-muted">
                  Cobrado histórico
                </p>
                <p class="mt-1 text-2xl font-semibold text-success">
                  {{ formatMoneda(cobrado) }}
                </p>
                <p class="text-xs text-muted">
                  {{ resumen?.cuentas_pagadas ?? 0 }} cuenta(s) pagada(s)
                </p>
              </div>
              <UIcon
                name="i-lucide-circle-check"
                class="size-5 text-success"
              />
            </div>
          </UCard>
          <UCard>
            <div class="flex items-start justify-between gap-2">
              <div>
                <p class="text-sm text-muted">
                  Facturado
                </p>
                <p class="mt-1 text-2xl font-semibold">
                  {{ formatMoneda(resumen?.total_facturado ?? 0) }}
                </p>
                <p class="text-xs text-muted">
                  Total de honorarios registrados
                </p>
              </div>
              <UIcon name="i-lucide-receipt" class="size-5 text-muted" />
            </div>
          </UCard>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <UInput
            v-model="busqueda"
            icon="i-lucide-search"
            placeholder="Buscar por cliente, concepto o comprobante"
            class="w-full"
          />
          <USelect
            v-model="filtroEstado"
            :items="estadoItems"
            class="w-full"
          />
          <USelect
            v-model="filtroCliente"
            :items="clienteItems"
            class="w-full"
          />
        </div>

        <UTable
          ref="table"
          v-model:pagination="pagination"
          :pagination-options="{ getPaginationRowModel: getPaginationRowModel() }"
          class="shrink-0"
          :data="filtrados"
          :columns="columns"
          :loading="status === 'pending'"
          :ui="{
            base: 'table-fixed border-separate border-spacing-0',
            thead: '[&>tr]:bg-elevated/50 [&>tr]:after:content-none',
            tbody: '[&>tr]:last:[&>td]:border-b-0',
            th: 'py-2 first:rounded-l-lg last:rounded-r-lg border-y border-default first:border-l last:border-r',
            td: 'border-b border-default',
            separator: 'h-0'
          }"
        />

        <div class="mt-auto flex items-center justify-end gap-1.5 border-t border-default pt-4">
          <UPagination
            :default-page="(table?.tableApi?.getState().pagination.pageIndex || 0) + 1"
            :items-per-page="table?.tableApi?.getState().pagination.pageSize"
            :total="table?.tableApi?.getFilteredRowModel().rows.length"
            @update:page="(p: number) => table?.tableApi?.setPageIndex(p - 1)"
          />
        </div>
      </div>

      <HonorarioFormModal
        v-if="puedeGestionar"
        v-model:open="crearOpen"
        @saved="refrescar"
      />
      <HonorarioFormModal
        v-if="puedeGestionar && seleccionado"
        v-model:open="editarOpen"
        :honorario="seleccionado"
        @saved="refrescar"
      />
      <HonorarioPagoModal
        v-if="puedeGestionar && seleccionado"
        v-model:open="pagoOpen"
        :honorario="seleccionado"
        @saved="refrescar"
      />
    </template>
  </UDashboardPanel>
</template>

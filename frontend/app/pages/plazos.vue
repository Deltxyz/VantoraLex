<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import { getPaginationRowModel } from '@tanstack/table-core'
import type { Expediente, Plazo, PlazoPrioridad } from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const UBadge = resolveComponent('UBadge')
const UButton = resolveComponent('UButton')
const UDropdownMenu = resolveComponent('UDropdownMenu')
const NuxtLink = resolveComponent('NuxtLink')

const api = useApi()
const toast = useToast()
const route = useRoute()
const table = useTemplateRef('table')
const { user: me } = useAuth()

const { data: plazos, status, refresh } = await useApiFetch<Plazo[]>('/plazos/')
const { data: expedientes } = await useApiFetch<Expediente[]>('/expedientes/')

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const expedienteQuery = Number(route.query.expediente)
const filtroExpediente = ref<number>(
  Number.isInteger(expedienteQuery) && expedienteQuery > 0 ? expedienteQuery : 0
)
const filtroEstado = ref<'todos' | 'pendiente' | 'cumplido' | 'vencido'>('todos')
const busqueda = ref('')

const expedienteItems = computed(() => [
  { label: 'Todos los expedientes', value: 0 },
  ...(expedientes.value ?? []).map(e => ({
    label: `${e.codigo} · ${e.cliente}`,
    value: e.id
  }))
])

const estadoItems = [
  { label: 'Todos', value: 'todos' },
  { label: 'Pendientes', value: 'pendiente' },
  { label: 'Vencidos', value: 'vencido' },
  { label: 'Cumplidos', value: 'cumplido' }
]

const ordenPrioridad: Record<PlazoPrioridad, number> = {
  vencido: 0,
  critico: 1,
  proximo: 2,
  normal: 3,
  cumplido: 4
}

// El resumen respeta el filtro de expediente, pero no el de estado/búsqueda.
const porExpediente = computed(() => {
  if (!filtroExpediente.value) return plazos.value ?? []
  return (plazos.value ?? []).filter(p => p.expediente_id === filtroExpediente.value)
})

const pendientes = computed(() => porExpediente.value.filter(p => p.estado === 'pendiente'))
const vencidos = computed(() => porExpediente.value.filter(p => p.prioridad === 'vencido'))
const criticos = computed(() => porExpediente.value.filter(p => p.prioridad === 'critico'))
const proximos = computed(() => porExpediente.value.filter(p => p.prioridad === 'proximo'))

const filtrados = computed(() => {
  const termino = busqueda.value.trim().toLowerCase()
  return porExpediente.value
    .filter((p) => {
      if (filtroEstado.value === 'vencido' && p.prioridad !== 'vencido') return false
      if (
        (filtroEstado.value === 'pendiente' || filtroEstado.value === 'cumplido')
        && p.estado !== filtroEstado.value
      ) return false
      if (!termino) return true
      return `${p.descripcion} ${p.expediente_codigo} ${p.expediente_cliente} ${p.responsable ?? ''}`
        .toLowerCase()
        .includes(termino)
    })
    .sort((a, b) =>
      ordenPrioridad[a.prioridad] - ordenPrioridad[b.prioridad]
      || a.dias_restantes - b.dias_restantes
    )
})

async function toggleCumplido(plazo: Plazo) {
  const nuevo = plazo.estado === 'pendiente' ? 'cumplido' : 'pendiente'
  try {
    await api.patch(`/plazos/${plazo.id}`, { estado: nuevo })
    toast.add({
      title: nuevo === 'cumplido' ? 'Plazo marcado como cumplido' : 'Plazo reabierto',
      description: plazo.descripcion,
      color: nuevo === 'cumplido' ? 'success' : 'neutral'
    })
    refresh()
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo actualizar el plazo'),
      color: 'error'
    })
  }
}

function getRowItems(plazo: Plazo): DropdownMenuItem[][] {
  return [[
    {
      label: plazo.estado === 'pendiente' ? 'Marcar cumplido' : 'Reabrir plazo',
      icon: plazo.estado === 'pendiente' ? 'i-lucide-circle-check' : 'i-lucide-rotate-ccw',
      color: plazo.estado === 'pendiente' ? 'success' : 'neutral',
      disabled: !puedeGestionar.value,
      onSelect: () => toggleCumplido(plazo)
    }
  ]]
}

const columns: TableColumn<Plazo>[] = [
  {
    accessorKey: 'prioridad',
    header: 'Alerta',
    cell: ({ row }) => h(UBadge, {
      color: plazoColor(row.original.prioridad),
      variant: 'subtle'
    }, () => plazoLabel(row.original.prioridad))
  },
  {
    accessorKey: 'descripcion',
    header: 'Acto procesal',
    cell: ({ row }) => h('div', {}, [
      h('p', { class: 'font-medium' }, row.original.descripcion),
      h('p', { class: 'text-xs text-muted' }, tipoLabel(row.original.tipo))
    ])
  },
  {
    accessorKey: 'expediente_codigo',
    header: 'Expediente',
    cell: ({ row }) => h('div', {}, [
      h(
        NuxtLink,
        {
          to: `/expedientes/${row.original.expediente_id}`,
          class: 'font-medium hover:underline'
        },
        () => row.original.expediente_codigo
      ),
      h('p', { class: 'text-xs text-muted' }, row.original.expediente_cliente)
    ])
  },
  {
    accessorKey: 'fecha_vencimiento',
    header: 'Vencimiento',
    cell: ({ row }) => h('div', {}, [
      h('p', {}, formatFecha(row.original.fecha_vencimiento)),
      h(
        'p',
        {
          class: row.original.prioridad === 'vencido'
            ? 'text-xs font-medium text-error'
            : 'text-xs text-muted'
        },
        diasLabel(row.original.dias_restantes, row.original.estado)
      )
    ])
  },
  {
    accessorKey: 'responsable',
    header: 'Responsable',
    cell: ({ row }) => row.original.responsable ?? '—'
  },
  {
    accessorKey: 'estado',
    header: 'Estado',
    cell: ({ row }) => h(UBadge, {
      color: row.original.estado === 'cumplido' ? 'success' : 'warning',
      variant: 'subtle'
    }, () => row.original.estado === 'cumplido' ? 'Cumplido' : 'Pendiente')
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
  <UDashboardPanel id="plazos">
    <template #header>
      <UDashboardNavbar title="Plazos fatales">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <div class="flex items-center gap-2">
            <ExportMenu
              recurso="plazos"
              :query="{
                estado: filtroEstado === 'todos' ? undefined : filtroEstado,
                expediente_id: filtroExpediente || undefined,
                q: busqueda
              }"
            />
            <PlazoAddModal
              v-if="puedeGestionar"
              :expediente-id="filtroExpediente || undefined"
              @created="refresh()"
            />
          </div>
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <p class="text-sm text-muted">
          Control de vencimientos de <strong>{{ me?.estudio_nombre }}</strong>.
          Prioriza los plazos en rojo: un vencimiento perdido compromete el proceso.
        </p>

        <UAlert
          v-if="vencidos.length > 0"
          color="error"
          variant="subtle"
          icon="i-lucide-triangle-alert"
          :title="`${vencidos.length} plazo(s) fatal(es) vencido(s) sin cumplir`"
          description="Revisa de inmediato estos expedientes y registra la actuación correspondiente."
        />

        <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <UCard>
            <p class="text-sm text-muted">
              Vencidos
            </p>
            <p class="text-2xl font-semibold text-error">
              {{ vencidos.length }}
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Críticos (≤ 2 días)
            </p>
            <p class="text-2xl font-semibold text-warning">
              {{ criticos.length }}
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Próximos (≤ 7 días)
            </p>
            <p class="text-2xl font-semibold text-info">
              {{ proximos.length }}
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Pendientes
            </p>
            <p class="text-2xl font-semibold">
              {{ pendientes.length }}
            </p>
          </UCard>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <UInput
            v-model="busqueda"
            icon="i-lucide-search"
            placeholder="Buscar acto, expediente o responsable"
            class="w-full"
          />
          <USelect v-model="filtroEstado" :items="estadoItems" class="w-full" />
          <USelect
            v-model="filtroExpediente"
            :items="expedienteItems"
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

        <div class="flex items-center justify-end gap-1.5 border-t border-default pt-4 mt-auto">
          <UPagination
            :default-page="(table?.tableApi?.getState().pagination.pageIndex || 0) + 1"
            :items-per-page="table?.tableApi?.getState().pagination.pageSize"
            :total="table?.tableApi?.getFilteredRowModel().rows.length"
            @update:page="(p: number) => table?.tableApi?.setPageIndex(p - 1)"
          />
        </div>
      </div>
    </template>
  </UDashboardPanel>
</template>

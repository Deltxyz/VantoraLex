<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import { getPaginationRowModel } from '@tanstack/table-core'
import type { Expediente } from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const UBadge = resolveComponent('UBadge')
const UButton = resolveComponent('UButton')
const UDropdownMenu = resolveComponent('UDropdownMenu')

const api = useApi()
const toast = useToast()
const table = useTemplateRef('table')
const { user: me } = useAuth()

const { data, status, refresh } = await useApiFetch<Expediente[]>('/expedientes/')

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const busqueda = ref('')
const importOpen = ref(false)

const filtrados = computed(() => {
  const termino = busqueda.value.trim().toLowerCase()
  if (!termino) return data.value ?? []
  return (data.value ?? []).filter(e =>
    `${e.codigo} ${e.cliente} ${e.materia} ${e.juzgado}`.toLowerCase().includes(termino)
  )
})

const activos = computed(() => (data.value ?? []).filter(e => e.estado === 'activo'))
const conPlazos = computed(() => (data.value ?? []).filter(e => e.plazos_pendientes > 0))
const totalPlazos = computed(() =>
  (data.value ?? []).reduce((total, e) => total + e.plazos_pendientes, 0)
)

function esVencido(fecha: string | null): boolean {
  if (!fecha) return false
  const hoy = new Date()
  hoy.setHours(0, 0, 0, 0)
  return new Date(`${fecha}T00:00:00`) < hoy
}

async function toggleEstado(expediente: Expediente) {
  const nuevo = expediente.estado === 'activo' ? 'archivado' : 'activo'
  try {
    await api.patch(`/expedientes/${expediente.id}`, { estado: nuevo })
    toast.add({
      title: nuevo === 'archivado' ? 'Expediente archivado' : 'Expediente reactivado',
      description: expediente.codigo,
      color: 'neutral'
    })
    refresh()
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo actualizar el expediente'),
      color: 'error'
    })
  }
}

function getRowItems(expediente: Expediente): DropdownMenuItem[][] {
  return [[
    {
      label: 'Abrir expediente',
      icon: 'i-lucide-folder-open',
      onSelect: () => navigateTo(`/expedientes/${expediente.id}`)
    },
    {
      label: 'Ver plazos',
      icon: 'i-lucide-alarm-clock',
      onSelect: () => navigateTo({
        path: '/plazos',
        query: { expediente: expediente.id }
      })
    }
  ], [
    {
      label: expediente.estado === 'activo' ? 'Archivar' : 'Reactivar',
      icon: expediente.estado === 'activo' ? 'i-lucide-archive' : 'i-lucide-archive-restore',
      color: expediente.estado === 'activo' ? 'warning' : 'success',
      disabled: !puedeGestionar.value,
      onSelect: () => toggleEstado(expediente)
    }
  ]]
}

const columns: TableColumn<Expediente>[] = [
  { accessorKey: 'codigo', header: 'Código' },
  { accessorKey: 'cliente', header: 'Cliente' },
  { accessorKey: 'materia', header: 'Materia' },
  { accessorKey: 'juzgado', header: 'Juzgado' },
  {
    accessorKey: 'plazos_pendientes',
    header: 'Plazos',
    cell: ({ row }) => h(UBadge, {
      color: row.original.plazos_pendientes > 0 ? 'warning' : 'neutral',
      variant: 'subtle'
    }, () => `${row.original.plazos_pendientes} pendiente(s)`)
  },
  {
    accessorKey: 'proximo_vencimiento',
    header: 'Próximo vencimiento',
    cell: ({ row }) => h(UBadge, {
      color: esVencido(row.original.proximo_vencimiento) ? 'error' : 'neutral',
      variant: 'subtle'
    }, () => formatFecha(row.original.proximo_vencimiento))
  },
  {
    accessorKey: 'estado',
    header: 'Estado',
    cell: ({ row }) => h(UBadge, {
      color: row.original.estado === 'activo' ? 'success' : 'neutral',
      variant: 'subtle'
    }, () => row.original.estado === 'activo' ? 'Activo' : 'Archivado')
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
  <UDashboardPanel id="expedientes">
    <template #header>
      <UDashboardNavbar title="Expedientes">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <div class="flex items-center gap-2">
            <ExportMenu recurso="expedientes" :query="{ q: busqueda }" />
            <UButton
              v-if="puedeGestionar"
              label="Importar CSV"
              icon="i-lucide-upload"
              color="neutral"
              variant="subtle"
              @click="importOpen = true"
            />
            <ExpedienteAddModal v-if="puedeGestionar" @created="refresh()" />
          </div>
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <p class="text-sm text-muted">
          Expedientes de <strong>{{ me?.estudio_nombre }}</strong>. Cada expediente
          concentra sus plazos fatales; archivarlo no elimina su historial.
        </p>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <UCard>
            <p class="text-sm text-muted">
              Expedientes activos
            </p>
            <p class="text-2xl font-semibold">
              {{ activos.length }}
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Con plazos pendientes
            </p>
            <p class="text-2xl font-semibold">
              {{ conPlazos.length }}
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Plazos pendientes
            </p>
            <p class="text-2xl font-semibold">
              {{ totalPlazos }}
            </p>
          </UCard>
        </div>

        <UInput
          v-model="busqueda"
          icon="i-lucide-search"
          placeholder="Buscar por código, cliente, materia o juzgado"
          class="w-full sm:max-w-md"
        />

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

  <ExpedienteImportModal v-model:open="importOpen" @imported="refresh()" />
</template>

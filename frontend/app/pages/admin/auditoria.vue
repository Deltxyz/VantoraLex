<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import { getPaginationRowModel } from '@tanstack/table-core'
import type { Auditoria, AuditoriaAccion } from '~/types'

definePageMeta({
  roles: ['administrador']
})

const UBadge = resolveComponent('UBadge')

const table = useTemplateRef('table')
const { user: me } = useAuth()

const { data, status, refresh } = await useApiFetch<Auditoria[]>(
  '/auditoria/?limit=200'
)

const busqueda = ref('')
const filtroAccion = ref<'todas' | AuditoriaAccion>('todas')
const filtroEntidad = ref('todas')

const accionItems = [
  { label: 'Todas las acciones', value: 'todas' },
  { label: 'Creó', value: 'crear' },
  { label: 'Actualizó', value: 'actualizar' },
  { label: 'Eliminó', value: 'eliminar' },
  { label: 'Inició sesión', value: 'login' },
  { label: 'Login fallido', value: 'login_fallido' }
]

const entidadItems = [
  { label: 'Todas las entidades', value: 'todas' },
  { label: 'Estudio', value: 'estudio' },
  { label: 'Usuario', value: 'usuario' },
  { label: 'Rol', value: 'rol' },
  { label: 'Expediente', value: 'expediente' },
  { label: 'Plazo', value: 'plazo' },
  { label: 'Actuación', value: 'actuacion' },
  { label: 'Recordatorio', value: 'notificacion' },
  { label: 'Sesión', value: 'sesion' }
]

const filtrados = computed(() => {
  const termino = busqueda.value.trim().toLowerCase()
  return (data.value ?? []).filter((registro) => {
    if (filtroAccion.value !== 'todas' && registro.accion !== filtroAccion.value) {
      return false
    }
    if (filtroEntidad.value !== 'todas' && registro.entidad !== filtroEntidad.value) {
      return false
    }
    if (!termino) return true
    return `${registro.username} ${registro.detalle} ${registro.entidad}`
      .toLowerCase()
      .includes(termino)
  })
})

const columns: TableColumn<Auditoria>[] = [
  {
    accessorKey: 'created_at',
    header: 'Fecha',
    cell: ({ row }) => formatFechaHora(row.original.created_at)
  },
  { accessorKey: 'username', header: 'Usuario' },
  {
    accessorKey: 'accion',
    header: 'Acción',
    cell: ({ row }) => h(UBadge, {
      color: auditoriaColor(row.original.accion),
      variant: 'subtle'
    }, () => auditoriaLabel(row.original.accion))
  },
  {
    accessorKey: 'entidad',
    header: 'Entidad',
    cell: ({ row }) => h(UBadge, {
      color: 'neutral',
      variant: 'subtle'
    }, () => entidadLabel(row.original.entidad))
  },
  {
    accessorKey: 'entidad_id',
    header: 'ID',
    cell: ({ row }) => row.original.entidad_id ?? '—'
  },
  { accessorKey: 'detalle', header: 'Detalle' }
]

const pagination = ref({ pageIndex: 0, pageSize: 15 })
</script>

<template>
  <UDashboardPanel id="admin-auditoria">
    <template #header>
      <UDashboardNavbar title="Auditoría">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <UButton
            label="Actualizar"
            icon="i-lucide-refresh-cw"
            color="neutral"
            variant="subtle"
            :loading="status === 'pending'"
            @click="refresh()"
          />
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <p class="text-sm text-muted">
          Bitácora inmutable de <strong>{{ me?.estudio_nombre }}</strong>. Registra
          quién creó, actualizó o eliminó información, además de los inicios de
          sesión. Solo el administrador puede consultarla.
        </p>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <UInput
            v-model="busqueda"
            icon="i-lucide-search"
            placeholder="Buscar por usuario o detalle"
            class="w-full"
          />
          <USelect v-model="filtroAccion" :items="accionItems" class="w-full" />
          <USelect v-model="filtroEntidad" :items="entidadItems" class="w-full" />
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

        <div class="flex items-center justify-between gap-2 border-t border-default pt-4 mt-auto">
          <p class="text-xs text-muted">
            Mostrando los últimos {{ data?.length ?? 0 }} movimientos.
          </p>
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

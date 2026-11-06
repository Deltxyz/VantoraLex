<script setup lang="ts">
import type { TableColumn, DropdownMenuItem } from '@nuxt/ui'
import { getPaginationRowModel } from '@tanstack/table-core'
import type { UsuarioSistema } from '~/types'

definePageMeta({
  roles: ["administrador"]
})

const UButton = resolveComponent('UButton')
const UBadge = resolveComponent('UBadge')
const UDropdownMenu = resolveComponent('UDropdownMenu')

const config = useRuntimeConfig()
const toast = useToast()
const table = useTemplateRef('table')

const { user: me } = useAuth()

const { data, status, refresh } = await useApiFetch<UsuarioSistema[]>('/usuarios')

// El rol NO se edita desde la tabla (riesgo de cambio accidental):
// se accede desde el menú de acciones de cada fila → modal con confirmación.
const usuarioSel = ref<UsuarioSistema | null>(null)
const isEditOpen = ref(false)
const isRolOpen = ref(false)

function openEdit(row: UsuarioSistema) {
  usuarioSel.value = row.original
  isEditOpen.value = true
}

function openRol(row: UsuarioSistema) {
  usuarioSel.value = row.original
  isRolOpen.value = true
}

async function toggleActivo(usuario: UsuarioSistema) {
  try {
    await $fetch(`${config.public.apiBase}/usuarios/${usuario.original.id}`, {
      method: 'PATCH',
      credentials: 'include',
      body: { is_active: !usuario.original.is_active }
    })
    toast.add({
      title: usuario.original.is_active ? 'Usuario desactivado' : 'Usuario activado',
      color: 'neutral'
    })
    refresh()
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo actualizar el usuario'),
      color: 'error'
    })
    refresh()
  }
}

function getRowItems(row: UsuarioSistema): DropdownMenuItem[][] {
  const esMiCuenta = row.id === me.value?.id

  console.log(row)

  return [[
    {
      label: 'Editar datos',
      icon: 'i-lucide-user-pen',
      onSelect: () => openEdit(row)
    },
    {
      label: 'Cambiar rol',
      icon: 'i-lucide-shield',
      onSelect: () => openRol(row)
    }
  ], [
    {
      label: row.original.is_active ? 'Desactivar' : 'Activar',
      icon: row.original.is_active ? 'i-lucide-user-x' : 'i-lucide-user-check',
      color: row.original.is_active ? 'error' : 'success',
      disabled: esMiCuenta,
      title: esMiCuenta ? 'No puedes desactivar tu propia cuenta' : undefined,
      onSelect: () => toggleActivo(row)
    }
  ]]
}

const columns: TableColumn<UsuarioSistema>[] = [
  { accessorKey: 'nombres', header: 'Nombres' },
  { accessorKey: 'apellidos', header: 'Apellidos' },
  { accessorKey: 'username', header: 'Usuario' },
  {
    accessorKey: 'role',
    header: 'Rol',
    cell: ({ row }) => h(UBadge, {
      color: 'info',
      variant: 'subtle'
    }, () => row.original.role ?? '—')
  },
  {
    accessorKey: 'is_active',
    header: 'Estado',
    cell: ({ row }) => h(UBadge, {
      variant: 'subtle',
      color: row.original.is_active ? 'success' : 'error'
    }, () => row.original.is_active ? 'Activo' : 'Inactivo')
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
          items: getRowItems(row)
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
  <UDashboardPanel id="admin-usuarios">
    <template #header>
      <UDashboardNavbar title="Gestión de Usuarios">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <UsuarioAddModal @created="refresh()" />
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <p class="text-sm text-muted">
          Crea usuarios, asígnales roles y actívalos o desactívalos. Usa el menú de
          acciones de cada fila para editar sus datos o cambiar su rol.
        </p>

        <UTable
          ref="table"
          v-model:pagination="pagination"
          :pagination-options="{ getPaginationRowModel: getPaginationRowModel() }"
          class="shrink-0"
          :data="data"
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

      <UsuarioEditModal
        v-if="usuarioSel"
        v-model:open="isEditOpen"
        :user="usuarioSel"
        @updated="refresh()"
      />

      <UsuarioRolModal
        v-if="usuarioSel"
        v-model:open="isRolOpen"
        :user="usuarioSel"
        @updated="refresh()"
      />
    </template>
  </UDashboardPanel>
</template>

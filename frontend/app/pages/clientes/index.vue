<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import { getPaginationRowModel } from '@tanstack/table-core'
import type { Cliente } from '~/types'

definePageMeta({
  roles: ['administrador', 'abogado', 'asistente']
})

const UBadge = resolveComponent('UBadge')
const UButton = resolveComponent('UButton')
const UDropdownMenu = resolveComponent('UDropdownMenu')

const table = useTemplateRef('table')
const { user: me } = useAuth()

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const { data, status, refresh } = await useApiFetch<Cliente[]>('/clientes/')

const busqueda = ref('')

const filtrados = computed(() => {
  const termino = busqueda.value.trim().toLowerCase()
  if (!termino) return data.value ?? []
  return (data.value ?? []).filter(cliente =>
    `${cliente.nombre} ${cliente.numero_documento ?? ''} ${cliente.telefono} ${cliente.email}`
      .toLowerCase()
      .includes(termino)
  )
})

const conExpedientes = computed(() =>
  (data.value ?? []).filter(cliente => cliente.expedientes_count > 0)
)
const expedientesActivos = computed(() =>
  (data.value ?? []).reduce(
    (total, cliente) => total + cliente.expedientes_activos,
    0
  )
)

function getRowItems(cliente: Cliente): DropdownMenuItem[][] {
  return [
    [{
      label: 'Ver ficha',
      icon: 'i-lucide-contact-round',
      onSelect: () => navigateTo(`/clientes/${cliente.id}`)
    }]
  ]
}

function whatsappUrl(telefono: string | null | undefined): string | null {
  const digits = (telefono ?? '').replace(/\D/g, '')
  if (!digits) return null
  const normalized = digits.length === 9 ? `51${digits}` : digits
  return `https://wa.me/${normalized}`
}

const columns: TableColumn<Cliente>[] = [
  {
    accessorKey: 'nombre',
    header: 'Cliente',
    cell: ({ row }) => {
      const documento = row.original.numero_documento
      return h('div', {}, [
        h('p', { class: 'font-medium' }, row.original.nombre),
        documento
          ? h('p', { class: 'text-xs text-muted' }, `${row.original.tipo_documento} ${documento}`)
          : null
      ])
    }
  },
  {
    accessorKey: 'telefono',
    header: 'Contacto',
    cell: ({ row }) => h('div', { class: 'text-sm' }, [
      h('p', {}, row.original.telefono || '—'),
      row.original.email
        ? h('p', { class: 'text-xs text-muted' }, row.original.email)
        : null
    ])
  },
  {
    accessorKey: 'expedientes_count',
    header: 'Expedientes',
    cell: ({ row }) => h(UBadge, {
      color: row.original.expedientes_activos > 0 ? 'primary' : 'neutral',
      variant: 'subtle'
    }, () =>
      `${row.original.expedientes_count} total · ${row.original.expedientes_activos} activos`
    )
  },
  {
    header: '',
    id: 'actions',
    cell: ({ row }) => {
      const url = whatsappUrl(row.original.telefono)
      return h(
        'div',
        { class: 'flex items-center justify-end gap-1' },
        [
          h(UButton, {
            'icon': 'i-simple-icons-whatsapp',
            'color': 'success',
            'variant': 'ghost',
            'size': 'sm',
            'aria-label': 'Enviar mensaje por WhatsApp',
            'disabled': !url,
            'onClick': () => {
              if (url) window.open(url, '_blank', 'noopener,noreferrer')
            }
          }),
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
              'aria-label': 'Acciones'
            })
          )
        ]
      )
    }
  }
]

const pagination = ref({ pageIndex: 0, pageSize: 10 })
</script>

<template>
  <UDashboardPanel id="clientes">
    <template #header>
      <UDashboardNavbar title="Clientes">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <div class="flex items-center gap-2">
            <ExportMenu recurso="clientes" :query="{ q: busqueda }" />
            <ClienteAddModal v-if="puedeGestionar" @saved="refresh()" />
          </div>
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <p class="text-sm text-muted">
          Clientes de <strong>{{ me?.estudio_nombre }}</strong>. Registra solo el
          nombre para empezar; los expedientes se enlazan a su ficha.
        </p>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <UCard>
            <p class="text-sm text-muted">
              Clientes registrados
            </p>
            <p class="text-2xl font-semibold">
              {{ data?.length ?? 0 }}
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Con expedientes
            </p>
            <p class="text-2xl font-semibold">
              {{ conExpedientes.length }}
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Expedientes activos
            </p>
            <p class="text-2xl font-semibold">
              {{ expedientesActivos }}
            </p>
          </UCard>
        </div>

        <UInput
          v-model="busqueda"
          icon="i-lucide-search"
          placeholder="Buscar por nombre, documento, teléfono o correo"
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

        <div class="mt-auto flex items-center justify-end gap-1.5 border-t border-default pt-4">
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

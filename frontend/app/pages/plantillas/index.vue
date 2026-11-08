<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import { getPaginationRowModel } from '@tanstack/table-core'
import type { PlantillaEscrito } from '~/types'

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

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const {
  data,
  status,
  refresh
} = await useApiFetch<PlantillaEscrito[]>(
  `/plantillas/?incluir_inactivas=${puedeGestionar.value}`
)

const busqueda = ref('')
const crearOpen = ref(false)
const editarOpen = ref(false)
const generarOpen = ref(false)
const seleccionada = ref<PlantillaEscrito | null>(null)

const filtradas = computed(() => {
  const termino = busqueda.value.trim().toLowerCase()
  const lista = (data.value ?? []).filter(plantilla =>
    puedeGestionar.value || plantilla.is_active
  )
  if (!termino) return lista
  return lista.filter(plantilla =>
    `${plantilla.nombre} ${plantilla.tipo} ${plantilla.contenido}`
      .toLowerCase()
      .includes(termino)
  )
})

const activas = computed(() =>
  filtradas.value.filter(plantilla => plantilla.is_active).length
)

const tipos = computed(() =>
  new Set(filtradas.value.map(plantilla => plantilla.tipo)).size
)

function abrirCreacion() {
  seleccionada.value = null
  crearOpen.value = true
}

function abrirEdicion(plantilla: PlantillaEscrito) {
  seleccionada.value = plantilla
  editarOpen.value = true
}

function abrirGeneracion(plantilla: PlantillaEscrito | null) {
  seleccionada.value = plantilla
  generarOpen.value = true
}

async function alternarEstado(plantilla: PlantillaEscrito) {
  try {
    await api.patch(`/plantillas/${plantilla.id}`, {
      is_active: !plantilla.is_active
    })
    toast.add({
      title: plantilla.is_active
        ? 'Plantilla desactivada'
        : 'Plantilla activada',
      description: plantilla.nombre,
      color: 'neutral'
    })
    await refresh()
  } catch (error) {
    toast.add({
      title: 'No se pudo actualizar',
      description: apiErrorDetail(error, 'Intenta nuevamente'),
      color: 'error'
    })
  }
}

async function eliminar(plantilla: PlantillaEscrito) {
  if (!window.confirm(`¿Eliminar la plantilla "${plantilla.nombre}"?`)) return
  try {
    await api.del(`/plantillas/${plantilla.id}`)
    toast.add({
      title: 'Plantilla eliminada',
      description: plantilla.nombre,
      color: 'neutral'
    })
    await refresh()
  } catch (error) {
    toast.add({
      title: 'No se pudo eliminar',
      description: apiErrorDetail(error, 'Intenta nuevamente'),
      color: 'error'
    })
  }
}

function getRowItems(plantilla: PlantillaEscrito): DropdownMenuItem[][] {
  return [
    [
      {
        label: 'Usar plantilla',
        icon: 'i-lucide-wand-sparkles',
        disabled: !plantilla.is_active,
        onSelect: () => abrirGeneracion(plantilla)
      }
    ],
    [
      {
        label: 'Editar',
        icon: 'i-lucide-pencil',
        disabled: !puedeGestionar.value,
        onSelect: () => abrirEdicion(plantilla)
      },
      {
        label: plantilla.is_active ? 'Desactivar' : 'Activar',
        icon: plantilla.is_active
          ? 'i-lucide-toggle-left'
          : 'i-lucide-toggle-right',
        disabled: !puedeGestionar.value,
        onSelect: () => alternarEstado(plantilla)
      }
    ],
    [
      {
        label: 'Eliminar',
        icon: 'i-lucide-trash-2',
        color: 'error',
        disabled: !puedeGestionar.value,
        onSelect: () => eliminar(plantilla)
      }
    ]
  ]
}

const columns: TableColumn<PlantillaEscrito>[] = [
  {
    accessorKey: 'nombre',
    header: 'Plantilla',
    cell: ({ row }) => h('div', {}, [
      h('p', { class: 'font-medium' }, row.original.nombre),
      h(
        'p',
        { class: 'mt-0.5 line-clamp-2 text-xs text-muted' },
        row.original.contenido.slice(0, 140)
      )
    ])
  },
  {
    accessorKey: 'tipo',
    header: 'Tipo',
    cell: ({ row }) => h(
      UBadge,
      { color: 'info', variant: 'subtle' },
      () => plantillaTipoLabel(row.original.tipo)
    )
  },
  {
    accessorKey: 'is_active',
    header: 'Estado',
    cell: ({ row }) => h(
      UBadge,
      {
        color: row.original.is_active ? 'success' : 'neutral',
        variant: 'subtle'
      },
      () => row.original.is_active ? 'Activa' : 'Inactiva'
    )
  },
  {
    accessorKey: 'updated_at',
    header: 'Actualizada',
    cell: ({ row }) => formatFechaHora(row.original.updated_at)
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
  <UDashboardPanel id="plantillas">
    <template #header>
      <UDashboardNavbar title="Plantillas de escritos">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <div class="flex items-center gap-2">
            <UButton
              label="Usar plantilla"
              icon="i-lucide-wand-sparkles"
              color="neutral"
              variant="subtle"
              @click="abrirGeneracion(null)"
            />
            <UButton
              v-if="puedeGestionar"
              label="Nueva plantilla"
              icon="i-lucide-plus"
              color="primary"
              @click="abrirCreacion"
            />
          </div>
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <p class="text-sm text-muted">
          Escritos reutilizables de <strong>{{ me?.estudio_nombre }}</strong>.
          Guarda el modelo una vez y genera el documento con los datos reales
          del expediente.
        </p>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <UCard>
            <p class="text-sm text-muted">
              Plantillas
            </p>
            <p class="mt-1 text-2xl font-semibold">
              {{ filtradas.length }}
            </p>
            <p class="text-xs text-muted">
              Disponibles para el estudio
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Activas
            </p>
            <p class="mt-1 text-2xl font-semibold text-success">
              {{ activas }}
            </p>
            <p class="text-xs text-muted">
              Listas para generar escritos
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Tipos distintos
            </p>
            <p class="mt-1 text-2xl font-semibold">
              {{ tipos }}
            </p>
            <p class="text-xs text-muted">
              Demandas, escritos, cartas y más
            </p>
          </UCard>
        </div>

        <UAlert
          color="neutral"
          variant="subtle"
          icon="i-lucide-braces"
          title="Variables automáticas"
          description="Escribe {{cliente}}, {{expediente}}, {{juzgado}}, {{materia}}, {{cliente_documento}}, {{estudio}}, {{usuario}} o {{fecha}} y se reemplazan al generar el escrito."
        />

        <UInput
          v-model="busqueda"
          icon="i-lucide-search"
          placeholder="Buscar por nombre, tipo o contenido"
          class="w-full sm:max-w-md"
        />

        <UTable
          ref="table"
          v-model:pagination="pagination"
          :pagination-options="{ getPaginationRowModel: getPaginationRowModel() }"
          class="shrink-0"
          :data="filtradas"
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

      <PlantillaFormModal
        v-if="puedeGestionar"
        v-model:open="crearOpen"
        @saved="refresh()"
      />
      <PlantillaFormModal
        v-if="puedeGestionar && seleccionada"
        v-model:open="editarOpen"
        :plantilla="seleccionada"
        @saved="refresh()"
      />
      <PlantillaGenerarModal
        v-model:open="generarOpen"
        :plantilla="seleccionada"
      />
    </template>
  </UDashboardPanel>
</template>

<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import { getPaginationRowModel } from '@tanstack/table-core'
import type {
  Expediente,
  NotificacionSinoe,
  NotificacionSinoeEstado,
  NotificacionSinoeResumen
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
const config = useRuntimeConfig()
const table = useTemplateRef('table')
const { user: me } = useAuth()

const {
  data,
  status,
  refresh
} = await useApiFetch<NotificacionSinoe[]>('/notificaciones/')
const {
  data: resumen,
  refresh: refreshResumen
} = await useApiFetch<NotificacionSinoeResumen>('/notificaciones/resumen')
const { data: expedientes } = await useApiFetch<Expediente[]>('/expedientes/')

const puedeGestionar = computed(() =>
  ['administrador', 'abogado'].includes(me.value?.role ?? '')
)

const busqueda = ref('')
const filtroEstado = ref<'todos' | NotificacionSinoeEstado>('todos')
const filtroExpediente = ref(0)

const crearOpen = ref(false)
const editarOpen = ref(false)
const convertirOpen = ref(false)
const seleccionada = ref<NotificacionSinoe | null>(null)

const estadoItems = [
  { label: 'Todos los estados', value: 'todos' },
  { label: 'Pendientes', value: 'pendiente' },
  { label: 'Procesadas', value: 'procesada' },
  { label: 'Archivadas', value: 'archivada' }
]

const expedienteItems = computed(() => [
  { label: 'Todos los expedientes', value: 0 },
  ...(expedientes.value ?? []).map(expediente => ({
    label: `${expediente.codigo} · ${expediente.cliente}`,
    value: expediente.id
  }))
])

const filtradas = computed(() => {
  const termino = busqueda.value.trim().toLowerCase()
  return (data.value ?? []).filter((notificacion) => {
    if (
      filtroEstado.value !== 'todos'
      && notificacion.estado !== filtroEstado.value
    ) return false
    if (
      filtroExpediente.value
      && notificacion.expediente_id !== filtroExpediente.value
    ) return false
    if (!termino) return true
    return [
      notificacion.titulo,
      notificacion.texto,
      notificacion.expediente_codigo,
      notificacion.expediente_cliente,
      notificacion.archivo_nombre ?? ''
    ].join(' ').toLowerCase().includes(termino)
  })
})

const pendientes = computed(() => resumen.value?.pendientes ?? 0)
const procesadas = computed(() => resumen.value?.procesadas ?? 0)
const conArchivo = computed(() => resumen.value?.con_archivo ?? 0)

async function refrescar() {
  await Promise.all([refresh(), refreshResumen()])
}

function verArchivo(notificacion: NotificacionSinoe) {
  if (!notificacion.tiene_archivo) return
  window.open(
    `${config.public.apiBase}/notificaciones/${notificacion.id}/archivo`,
    '_blank',
    'noopener'
  )
}

function abrirEdicion(notificacion: NotificacionSinoe) {
  seleccionada.value = notificacion
  editarOpen.value = true
}

function abrirConversion(notificacion: NotificacionSinoe) {
  seleccionada.value = notificacion
  convertirOpen.value = true
}

async function archivar(notificacion: NotificacionSinoe) {
  try {
    await api.patch(`/notificaciones/${notificacion.id}`, {
      archivada: notificacion.estado !== 'archivada'
    })
    toast.add({
      title: notificacion.estado === 'archivada'
        ? 'Notificación reactivada'
        : 'Notificación archivada',
      description: notificacion.titulo,
      color: 'neutral'
    })
    await refrescar()
  } catch (error) {
    toast.add({
      title: 'No se pudo actualizar',
      description: apiErrorDetail(error, 'Intenta nuevamente'),
      color: 'error'
    })
  }
}

async function eliminar(notificacion: NotificacionSinoe) {
  if (!window.confirm(
    `¿Eliminar la notificación "${notificacion.titulo}"?`
  )) return

  try {
    await api.del(`/notificaciones/${notificacion.id}`)
    toast.add({
      title: 'Notificación eliminada',
      description: notificacion.titulo,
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

function getRowItems(notificacion: NotificacionSinoe): DropdownMenuItem[][] {
  const convertida = Boolean(
    notificacion.actuacion_id && notificacion.plazo_id
  )
  return [
    [
      {
        label: 'Ver detalle',
        icon: 'i-lucide-eye',
        onSelect: () => navigateTo(`/buzon/${notificacion.id}`)
      },
      {
        label: 'Convertir en actuación/plazo',
        icon: 'i-lucide-wand-sparkles',
        disabled: !puedeGestionar.value || convertida,
        onSelect: () => abrirConversion(notificacion)
      },
      {
        label: 'Ver PDF',
        icon: 'i-lucide-file-text',
        disabled: !notificacion.tiene_archivo,
        onSelect: () => verArchivo(notificacion)
      }
    ],
    [
      {
        label: 'Editar',
        icon: 'i-lucide-pencil',
        disabled: !puedeGestionar.value,
        onSelect: () => abrirEdicion(notificacion)
      },
      {
        label: notificacion.estado === 'archivada'
          ? 'Reactivar'
          : 'Archivar',
        icon: notificacion.estado === 'archivada'
          ? 'i-lucide-archive-restore'
          : 'i-lucide-archive',
        disabled: !puedeGestionar.value,
        onSelect: () => archivar(notificacion)
      }
    ],
    [
      {
        label: 'Eliminar',
        icon: 'i-lucide-trash-2',
        color: 'error',
        disabled: !puedeGestionar.value
          || Boolean(notificacion.actuacion_id || notificacion.plazo_id),
        onSelect: () => eliminar(notificacion)
      }
    ]
  ]
}

const columns: TableColumn<NotificacionSinoe>[] = [
  {
    accessorKey: 'titulo',
    header: 'Documento',
    cell: ({ row }) => h('div', {}, [
      h(
        NuxtLink,
        {
          to: `/buzon/${row.original.id}`,
          class: 'font-medium hover:underline'
        },
        () => row.original.titulo
      ),
      h('div', { class: 'mt-1 flex flex-wrap items-center gap-1' }, [
        h(
          UBadge,
          {
            color: notificacionTipoColor(row.original.tipo),
            variant: 'subtle',
            size: 'sm'
          },
          () => notificacionTipoLabel(row.original.tipo)
        ),
        row.original.tiene_archivo
          ? h(
              'span',
              { class: 'inline-flex items-center gap-1 text-xs text-muted' },
              [
                h(resolveComponent('UIcon'), {
                  name: 'i-lucide-paperclip',
                  class: 'size-3'
                }),
                formatBytes(row.original.archivo_tamano)
              ]
            )
          : h('span', { class: 'text-xs text-muted' }, 'Solo texto')
      ])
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
      h(
        'p',
        { class: 'text-xs text-muted' },
        row.original.expediente_cliente
      )
    ])
  },
  {
    accessorKey: 'fecha_notificacion',
    header: 'Fecha',
    cell: ({ row }) => formatFecha(row.original.fecha_notificacion)
  },
  {
    accessorKey: 'estado',
    header: 'Estado',
    cell: ({ row }) => h(
      UBadge,
      {
        color: notificacionEstadoColor(row.original.estado),
        variant: 'subtle'
      },
      () => notificacionEstadoLabel(row.original.estado)
    )
  },
  {
    id: 'conversion',
    header: 'Conversión',
    cell: ({ row }) => {
      const partes = []
      if (row.original.actuacion_id) partes.push('Actuación')
      if (row.original.plazo_id) partes.push('Plazo')
      if (!partes.length) {
        return h('span', { class: 'text-xs text-muted' }, 'Sin convertir')
      }
      return h('div', { class: 'flex flex-wrap gap-1' }, partes.map(parte =>
        h(
          UBadge,
          { color: 'success', variant: 'subtle', size: 'sm' },
          () => parte
        )
      ))
    }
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
  <UDashboardPanel id="buzon">
    <template #header>
      <UDashboardNavbar title="Buzón SINOE/CEJ">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <UButton
            v-if="puedeGestionar"
            label="Registrar notificación"
            icon="i-lucide-inbox"
            color="primary"
            @click="crearOpen = true"
          />
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <p class="text-sm text-muted">
          Registro manual de notificaciones del Poder Judicial en
          <strong>{{ me?.estudio_nombre }}</strong>. Sube el PDF o pega el
          texto, asócialo a un expediente y conviértelo en actuación y/o plazo
          sin volver a escribirlo.
        </p>

        <UAlert
          v-if="pendientes > 0"
          color="warning"
          variant="subtle"
          icon="i-lucide-inbox"
          :title="`${pendientes} notificación(es) sin procesar`"
          description="Revísalas y conviértelas en actuación o plazo para dejar trazabilidad del documento."
        />

        <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <UCard>
            <p class="text-sm text-muted">
              Pendientes
            </p>
            <p class="mt-1 text-2xl font-semibold text-warning">
              {{ pendientes }}
            </p>
            <p class="text-xs text-muted">
              Esperando conversión
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Procesadas
            </p>
            <p class="mt-1 text-2xl font-semibold text-success">
              {{ procesadas }}
            </p>
            <p class="text-xs text-muted">
              Ya generaron actuación/plazo
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Con PDF
            </p>
            <p class="mt-1 text-2xl font-semibold">
              {{ conArchivo }}
            </p>
            <p class="text-xs text-muted">
              Documento original adjunto
            </p>
          </UCard>
          <UCard>
            <p class="text-sm text-muted">
              Total del buzón
            </p>
            <p class="mt-1 text-2xl font-semibold">
              {{ resumen?.total ?? 0 }}
            </p>
            <p class="text-xs text-muted">
              Registros históricos
            </p>
          </UCard>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <UInput
            v-model="busqueda"
            icon="i-lucide-search"
            placeholder="Buscar por título, expediente o texto"
            class="w-full"
          />
          <USelect
            v-model="filtroEstado"
            :items="estadoItems"
            class="w-full"
          />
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

      <BuzonFormModal
        v-if="puedeGestionar"
        v-model:open="crearOpen"
        @saved="refrescar"
      />
      <BuzonFormModal
        v-if="puedeGestionar && seleccionada"
        v-model:open="editarOpen"
        :notificacion="seleccionada"
        @saved="refrescar"
      />
      <BuzonConvertirModal
        v-if="puedeGestionar && seleccionada"
        v-model:open="convertirOpen"
        :notificacion="seleccionada"
        @saved="refrescar"
      />
    </template>
  </UDashboardPanel>
</template>

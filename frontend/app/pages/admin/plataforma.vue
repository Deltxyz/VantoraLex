<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import type { Plan, PlataformaEstudio, SuscripcionEstado } from '~/types'

definePageMeta({
  roles: ['administrador']
})

const UBadge = resolveComponent('UBadge')
const UButton = resolveComponent('UButton')

const { user } = useAuth()

const {
  data: estudios,
  status,
  refresh: refreshEstudios
} = await useApiFetch<PlataformaEstudio[]>('/plataforma/estudios')
const {
  data: planes,
  refresh: refreshPlanes
} = await useApiFetch<Plan[]>('/plataforma/planes')

const esOperador = computed(() => user.value?.is_platform_admin === true)

const estudioSeleccionado = ref<PlataformaEstudio | null>(null)
const suscripcionOpen = ref(false)
const planSeleccionado = ref<Plan | null>(null)
const planOpen = ref(false)

const ESTADO_COLOR: Record<
  SuscripcionEstado,
  'info' | 'success' | 'warning' | 'error' | 'neutral'
> = {
  trial: 'info',
  activa: 'success',
  vencida: 'warning',
  suspendida: 'error',
  cancelada: 'neutral'
}

function colorEstado(estado: SuscripcionEstado | null) {
  return estado ? ESTADO_COLOR[estado] : 'neutral'
}

function vigencia(estudio: PlataformaEstudio): string {
  const fecha = estudio.estado === 'trial'
    ? estudio.trial_fin
    : estudio.periodo_fin
  return fecha ? formatFecha(fecha) : '—'
}

function abrirSuscripcion(estudio: PlataformaEstudio) {
  estudioSeleccionado.value = estudio
  suscripcionOpen.value = true
}

function abrirPlan(plan: Plan | null) {
  planSeleccionado.value = plan
  planOpen.value = true
}

async function actualizarTodo() {
  await Promise.all([refreshEstudios(), refreshPlanes()])
}

const columnasEstudios: TableColumn<PlataformaEstudio>[] = [
  {
    accessorKey: 'estudio_nombre',
    header: 'Estudio',
    cell: ({ row }) => h('div', { class: 'flex flex-col' }, [
      h('span', { class: 'font-medium' }, row.original.estudio_nombre),
      h(
        'span',
        { class: 'text-xs text-muted' },
        row.original.estudio_activo ? 'Activo' : 'Estudio desactivado'
      )
    ])
  },
  {
    accessorKey: 'plan_nombre',
    header: 'Plan',
    cell: ({ row }) => row.original.plan_nombre ?? '—'
  },
  {
    accessorKey: 'estado_efectivo',
    header: 'Estado',
    cell: ({ row }) => h(
      UBadge,
      {
        variant: 'subtle',
        color: colorEstado(row.original.estado_efectivo)
      },
      () => row.original.estado_efectivo ?? 'sin suscripción'
    )
  },
  {
    id: 'vigencia',
    header: 'Vigencia',
    cell: ({ row }) => vigencia(row.original)
  },
  {
    id: 'uso',
    header: 'Uso',
    cell: ({ row }) =>
      `${row.original.usuarios} usuarios · ${row.original.expedientes} expedientes`
  },
  {
    id: 'actions',
    header: '',
    cell: ({ row }) => h(
      'div',
      { class: 'text-right' },
      h(UButton, {
        label: 'Gestionar',
        icon: 'i-lucide-settings-2',
        size: 'xs',
        color: 'neutral',
        variant: 'subtle',
        onClick: () => abrirSuscripcion(row.original)
      })
    )
  }
]

const columnasPlanes: TableColumn<Plan>[] = [
  { accessorKey: 'codigo', header: 'Código' },
  { accessorKey: 'nombre', header: 'Nombre' },
  {
    accessorKey: 'precio_mensual',
    header: 'Precio',
    cell: ({ row }) => formatMoneda(row.original.precio_mensual)
  },
  {
    id: 'limites',
    header: 'Límites',
    cell: ({ row }) => {
      const usuarios = row.original.limite_usuarios ?? '∞'
      const expedientes = row.original.limite_expedientes ?? '∞'
      return `${usuarios} usuarios · ${expedientes} expedientes`
    }
  },
  {
    accessorKey: 'is_active',
    header: 'Estado',
    cell: ({ row }) => h(
      UBadge,
      {
        variant: 'subtle',
        color: row.original.is_active ? 'success' : 'neutral'
      },
      () => row.original.is_active ? 'Disponible' : 'Oculto'
    )
  },
  {
    id: 'actions',
    header: '',
    cell: ({ row }) => h(
      'div',
      { class: 'text-right' },
      h(UButton, {
        'icon': 'i-lucide-pencil',
        'size': 'xs',
        'color': 'neutral',
        'variant': 'ghost',
        'aria-label': 'Editar plan',
        'onClick': () => abrirPlan(row.original)
      })
    )
  }
]
</script>

<template>
  <UDashboardPanel id="plataforma">
    <template #header>
      <UDashboardNavbar title="Plataforma">
        <template #leading>
          <UDashboardSidebarCollapse />
        </template>

        <template #right>
          <UButton
            icon="i-lucide-refresh-cw"
            color="neutral"
            variant="subtle"
            label="Actualizar"
            @click="actualizarTodo"
          />
        </template>
      </UDashboardNavbar>
    </template>

    <template #body>
      <div class="flex flex-col gap-4">
        <UAlert
          v-if="!esOperador"
          color="error"
          variant="subtle"
          icon="i-lucide-shield-off"
          title="Acceso reservado"
          description="Solo el operador de plataforma puede gestionar planes y cobros."
        />

        <template v-else>
          <UCard>
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p class="text-sm font-medium">
                  Estudios
                </p>
                <p class="text-xs text-muted">
                  Plan, estado de suscripción y uso de cada tenant.
                </p>
              </div>
            </div>

            <UTable
              class="mt-2"
              :data="estudios ?? []"
              :columns="columnasEstudios"
              :loading="status === 'pending'"
            />
          </UCard>

          <UCard>
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p class="text-sm font-medium">
                  Planes
                </p>
                <p class="text-xs text-muted">
                  El límite vacío equivale a ilimitado.
                </p>
              </div>
              <UButton
                label="Nuevo plan"
                icon="i-lucide-plus"
                color="primary"
                @click="abrirPlan(null)"
              />
            </div>

            <UTable
              class="mt-2"
              :data="planes ?? []"
              :columns="columnasPlanes"
            />
          </UCard>
        </template>
      </div>

      <PlataformaSuscripcionModal
        v-if="estudioSeleccionado"
        v-model:open="suscripcionOpen"
        :estudio="estudioSeleccionado"
        :planes="planes ?? []"
        @updated="actualizarTodo"
      />

      <PlataformaPlanModal
        v-model:open="planOpen"
        :plan="planSeleccionado"
        @saved="actualizarTodo"
      />
    </template>
  </UDashboardPanel>
</template>

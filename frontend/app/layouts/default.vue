<script setup lang="ts">
// app/layouts/default.vue
import type {
  CommandPaletteGroup,
  CommandPaletteItem,
  NavigationMenuItem
} from '@nuxt/ui'
import { NAV_ITEMS } from '~/config/navigation'
import type { BusquedaResultados } from '~/types'

const open = ref(false)

const api = useApi()
const { user } = useAuth()
const { bloqueado, cargar: cargarSuscripcion } = useSuscripcion()
const searchOpen = ref(false)
const searchTerm = ref('')
const buscando = ref(false)
const resultados = ref<BusquedaResultados | null>(null)
let peticionActual = 0
let temporizador: ReturnType<typeof setTimeout> | undefined

const links = computed<NavigationMenuItem[][]>(() => {
  return NAV_ITEMS.map(group =>
    group
      .filter(item => !item.platformOnly || user.value?.is_platform_admin)
      .map(item => ({
        label: item.label,
        icon: item.icon,
        to: item.to,
        onSelect: () => { open.value = false }
      }))
  ).filter(group => group.length > 0)
})

const enlaces: CommandPaletteGroup[] = [{
  id: 'links',
  label: 'Ir a',
  items: links.value.flat() as CommandPaletteItem[]
}]

const gruposResultados = computed<CommandPaletteGroup[]>(() => {
  const data = resultados.value
  const grupos: CommandPaletteGroup[] = []

  if (data && data.expedientes.length > 0) {
    grupos.push({
      id: 'expedientes',
      label: 'Expedientes',
      ignoreFilter: true,
      items: data.expedientes.map(expediente => ({
        id: `expediente-${expediente.id}`,
        label: `${expediente.codigo} · ${expediente.cliente}`,
        description: [expediente.materia, expediente.juzgado]
          .filter(Boolean)
          .join(' · '),
        suffix: expediente.cliente_documento ?? undefined,
        icon: 'i-lucide-folder-open',
        onSelect: () => navigateTo(`/expedientes/${expediente.id}`)
      }))
    })
  }

  if (data && data.clientes.length > 0) {
    grupos.push({
      id: 'clientes',
      label: 'Clientes',
      ignoreFilter: true,
      items: data.clientes.map(cliente => ({
        id: `cliente-${cliente.id}`,
        label: cliente.nombre,
        description: [
          cliente.numero_documento
            ? `${cliente.tipo_documento} ${cliente.numero_documento}`
            : '',
          cliente.telefono,
          cliente.email
        ].filter(Boolean).join(' · '),
        suffix: `${cliente.expedientes_count} exp.`,
        icon: 'i-lucide-contact-round',
        onSelect: () => navigateTo(`/clientes/${cliente.id}`)
      }))
    })
  }

  if (data && grupos.length === 0) {
    grupos.push({
      id: 'sin-resultados',
      ignoreFilter: true,
      items: [{
        label: 'Sin resultados',
        description: 'Prueba con un código, nombre o DNI/RUC distinto.',
        icon: 'i-lucide-search-x',
        disabled: true
      }]
    })
  }

  return grupos
})

const groups = computed<CommandPaletteGroup[]>(() =>
  searchTerm.value.trim().length >= 2 ? gruposResultados.value : enlaces
)

async function buscar(limpio: string) {
  const peticion = ++peticionActual
  buscando.value = true
  try {
    const data = await api.get<BusquedaResultados>('/busqueda/', {
      query: { q: limpio }
    })
    if (peticion === peticionActual) resultados.value = data
  } catch {
    if (peticion === peticionActual) resultados.value = null
  } finally {
    if (peticion === peticionActual) buscando.value = false
  }
}

watch(searchTerm, (termino) => {
  if (temporizador) clearTimeout(temporizador)

  const limpio = termino.trim()
  if (limpio.length < 2) {
    resultados.value = null
    buscando.value = false
    peticionActual += 1
    return
  }

  buscando.value = true
  temporizador = setTimeout(() => buscar(limpio), 250)
})

watch(searchOpen, (abierto) => {
  if (abierto) return
  if (temporizador) clearTimeout(temporizador)
  searchTerm.value = ''
  resultados.value = null
  buscando.value = false
  peticionActual += 1
})

onMounted(() => {
  cargarSuscripcion()
})
</script>

<template>
  <UDashboardGroup unit="rem">
    <UDashboardSidebar
      id="default"
      v-model:open="open"
      collapsible
      resizable
      class="bg-elevated/25"
      :ui="{ footer: 'lg:border-t lg:border-default' }"
    >
      <template #header="{ collapsed }">
        <TeamsMenu :collapsed="collapsed" />
      </template>

      <template #default="{ collapsed }">
        <UDashboardSearchButton :collapsed="collapsed" class="bg-transparent ring-default" />

        <UNavigationMenu
          :collapsed="collapsed"
          :items="links[0]"
          orientation="vertical"
          tooltip
          popover
        />

        <USeparator v-if="links.length > 1" :label="collapsed ? '.' : 'ADMIN'" />

        <UNavigationMenu
          :collapsed="collapsed"
          :items="links[1]"
          orientation="vertical"
          tooltip
          popover
        />
      </template>

      <template #footer="{ collapsed }">
        <div class="flex w-full flex-col gap-2">
          <UButton
            v-if="bloqueado"
            to="/suscripcion"
            :label="collapsed ? undefined : 'Suscripción vencida'"
            icon="i-lucide-credit-card"
            color="error"
            variant="subtle"
            :square="collapsed"
            class="justify-start"
          />
          <NotificacionesBell :collapsed="collapsed" />
          <UserMenu :collapsed="collapsed" />
        </div>
      </template>
    </UDashboardSidebar>

    <UDashboardSearch
      v-model:open="searchOpen"
      v-model:search-term="searchTerm"
      :groups="groups"
      :loading="buscando"
      preserve-group-order
    />

    <slot />
  </UDashboardGroup>
</template>

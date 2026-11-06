<script setup lang="ts">
// app/layouts/default.vue
import type { NavigationMenuItem } from '@nuxt/ui'
import { NAV_ITEMS } from '~/config/navigation'

const route = useRoute()
const toast = useToast()

const open = ref(false)

// Usuario/rol compartidos (una sola petición /me vía useAuth)
const { user } = useAuth()

const links = computed<NavigationMenuItem[][]>(() => {
  return NAV_ITEMS.map(group => 
    group.map(item => ({
        label: item.label,
        icon: item.icon,
        to: item.to,
        onSelect: () => { open.value = false }
      }))
  ).filter(group => group.length > 0) // Elimina grupos que se hayan quedado vacíos según el rol
})

const groups = computed(() => [{
  id: 'links',
  label: 'Go to',
  // Mapeamos los elementos asegurando que cumplan con la estructura requerida por el buscador
  items: links.value.flat().map(item => ({
    label: item.label,
    icon: item.icon,
    to: item.to,
    onSelect: item.onSelect
  }))
}, {
  id: 'code',
  label: 'Code',
  items: [{
    id: 'source',
    label: 'View page source',
    icon: 'i-simple-icons-github',
    to: `https://github.com/nuxt-ui-templates/dashboard/blob/main/app/pages${route.path === '/' ? '/index' : route.path}.vue`,
    target: '_blank'
  }]
}])

onMounted(async () => {
  const cookie = useCookie('cookie-consent')
  if (cookie.value === 'accepted') {
    return
  }

  toast.add({
    title: 'We use first-party cookies to enhance your experience on our website.',
    duration: 0,
    close: false,
    actions: [{
      label: 'Accept',
      color: 'neutral',
      variant: 'outline',
      onClick: () => {
        cookie.value = 'accepted'
      }
    }, {
      label: 'Opt out',
      color: 'neutral',
      variant: 'ghost'
    }]
  })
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

        <USeparator :label="collapsed ? '.' : 'ADMIN'" v-if="links.length > 1" />

        <UNavigationMenu
          :collapsed="collapsed"
          :items="links[1]"
          orientation="vertical"
          tooltip
          popover
        />

      </template>

      <template #footer="{ collapsed }">
        <UserMenu :collapsed="collapsed" />
      </template>
    </UDashboardSidebar>

    <UDashboardSearch :groups="groups" />

    <slot />

    <NotificationsSlideover />
  </UDashboardGroup>
</template>

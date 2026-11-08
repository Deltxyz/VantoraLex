<script setup lang="ts">
// app/layouts/default.vue
import type { NavigationMenuItem } from '@nuxt/ui'
import { NAV_ITEMS } from '~/config/navigation'

const open = ref(false)

const links = computed<NavigationMenuItem[][]>(() => {
  return NAV_ITEMS.map(group =>
    group.map(item => ({
      label: item.label,
      icon: item.icon,
      to: item.to,
      onSelect: () => { open.value = false }
    }))
  ).filter(group => group.length > 0)
})

const groups = computed(() => [{
  id: 'links',
  label: 'Ir a',
  items: links.value.flat()
}])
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
          <NotificacionesBell :collapsed="collapsed" />
          <UserMenu :collapsed="collapsed" />
        </div>
      </template>
    </UDashboardSidebar>

    <UDashboardSearch :groups="groups" />

    <slot />
  </UDashboardGroup>
</template>

<script setup lang="ts">
// app/components/TeamsMenu.vue
// Muestra el estudio (tenant) al que pertenece el usuario autenticado.
const { user } = useAuth()

defineProps<{
  collapsed?: boolean
}>()
</script>

<template>
  <UButton
    :label="collapsed ? undefined : (user?.estudio_nombre ?? 'Mi estudio')"
    icon="i-lucide-building-2"
    color="neutral"
    variant="ghost"
    block
    :square="collapsed"
    :class="[!collapsed && 'py-2']"
  />
</template>

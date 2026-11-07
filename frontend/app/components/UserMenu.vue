<script setup lang="ts">
// app/components/UserMenu.vue
import type { DropdownMenuItem } from '@nuxt/ui'

const router = useRouter()
const { user, logout } = useAuth()

defineProps<{
  collapsed?: boolean
}>()

const colorMode = useColorMode()
const appConfig = useAppConfig()

const colors = ['red', 'orange', 'amber', 'yellow', 'lime', 'green', 'emerald', 'teal', 'cyan', 'sky', 'blue', 'indigo', 'violet', 'purple', 'fuchsia', 'pink', 'rose']
const neutrals = ['slate', 'gray', 'zinc', 'neutral', 'stone', 'taupe', 'mauve', 'mist', 'olive']

const nombreCompleto = computed(() =>
  [user.value?.nombres, user.value?.apellidos].filter(Boolean).join(' ')
  || user.value?.username
  || 'Usuario'
)

const iniciales = computed(() =>
  nombreCompleto.value
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map(parte => parte[0]?.toUpperCase() ?? '')
    .join('')
)

const avatar = computed(() => ({
  alt: nombreCompleto.value,
  text: iniciales.value
}))

const items = computed<DropdownMenuItem[][]>(() => [
  [{
    type: 'label',
    label: nombreCompleto.value,
    avatar: avatar.value
  }],
  [{
    label: 'Mi perfil',
    icon: 'i-lucide-user',
    to: '/perfil'
  }],
  [

    {
      label: 'Tema',
      icon: 'i-lucide-palette',
      children: [{
        label: 'Primario',
        slot: 'chip',
        chip: appConfig.ui.colors.primary,
        content: {
          align: 'center',
          collisionPadding: 16
        },
        children: colors.map(color => ({
          label: color,
          chip: color,
          slot: 'chip',
          checked: appConfig.ui.colors.primary === color,
          type: 'checkbox',
          onSelect: (e) => {
            e.preventDefault()

            appConfig.ui.colors.primary = color
          }
        }))
      },
      {
        label: 'Neutral',
        slot: 'chip',
        chip: appConfig.ui.colors.neutral === 'neutral' ? 'old-neutral' : appConfig.ui.colors.neutral,
        content: {
          align: 'end',
          collisionPadding: 16
        },
        children: neutrals.map(color => ({
          label: color,
          chip: color === 'neutral' ? 'old-neutral' : color,
          slot: 'chip',
          type: 'checkbox',
          checked: appConfig.ui.colors.neutral === color,
          onSelect: (e) => {
            e.preventDefault()

            appConfig.ui.colors.neutral = color
          }
        }))
      }
      ]
    }, {
      label: 'Apariencia',
      icon: 'i-lucide-sun-moon',
      children: [{
        label: 'Claro',
        icon: 'i-lucide-sun',
        type: 'checkbox',
        checked: colorMode.value === 'light',
        onSelect(e: Event) {
          e.preventDefault()
          colorMode.preference = 'light'
        }
      }, {
        label: 'Oscuro',
        icon: 'i-lucide-moon',
        type: 'checkbox',
        checked: colorMode.value === 'dark',
        onSelect(e: Event) {
          e.preventDefault()
          colorMode.preference = 'dark'
        }
      }, {
        label: 'Sistema',
        icon: 'i-lucide-monitor',
        type: 'checkbox',
        checked: colorMode.preference === 'system',
        onSelect(e: Event) {
          e.preventDefault()
          colorMode.preference = 'system'
        }
      }]
    }],
  [{
    label: 'Cerrar sesión',
    icon: 'i-lucide-log-out',
    onSelect: async () => {
      await logout()
      await router.push('/login')
    }
  }]
])
</script>

<template>
  <UDropdownMenu
    :items="items"
    :content="{ align: 'center', collisionPadding: 12 }"
    :ui="{ content: collapsed ? 'w-48' : 'w-(--reka-dropdown-menu-trigger-width)' }"
  >
    <UButton
      :label="collapsed ? undefined : nombreCompleto"
      :avatar="avatar"
      :trailing-icon="collapsed ? undefined : 'i-lucide-chevrons-up-down'"
      color="neutral"
      variant="ghost"
      block
      :square="collapsed"
      class="data-[state=open]:bg-elevated"
      :ui="{ trailingIcon: 'text-dimmed' }"
    />
  </UDropdownMenu>
</template>

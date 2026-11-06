<script setup lang="ts">
// app/components/usuario/RolModal.vue
import type { Rol, UsuarioSistema } from '~/types'

const props = defineProps<{
  user: UsuarioSistema
}>()

const emit = defineEmits<{
  updated: []
}>()

const config = useRuntimeConfig()
const toast = useToast()

const open = defineModel<boolean>('open', { default: false })

const selectedRoleId = ref<number | undefined>(undefined)

const { data: roles } = await useApiFetch<Rol[]>('/usuarios/roles', {
  lazy: true
})

const rolItems = computed(() => (roles.value || []).map(r => ({
  label: r.name,
  value: r.id
})))

// Al abrir, preselecciona el rol actual del usuario
watch(open, (isOpen) => {
  if (isOpen) {
    selectedRoleId.value = props.user.role_id
  }
})

const rolActual = computed(() =>
  roles.value?.find(r => r.id === props.user.role_id)?.name ?? props.user.role
)

const rolNuevo = computed(() =>
  roles.value?.find(r => r.id === selectedRoleId.value)?.name ?? ''
)

const sinCambios = computed(() => selectedRoleId.value === props.user.role_id)

async function confirmarCambio() {
  if (selectedRoleId.value === undefined || sinCambios.value) return

  try {
    await $fetch(`${config.public.apiBase}/usuarios/${props.user.id}`, {
      credentials: 'include',
      method: 'PATCH',
      body: { role_id: selectedRoleId.value }
    })
    toast.add({
      title: 'Rol actualizado',
      description: `${props.user.username} ahora es ${rolNuevo.value}`,
      color: 'success'
    })
    emit('updated')
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo cambiar el rol'),
      color: 'error'
    })
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    title="Cambiar rol"
    :description="`Selecciona el nuevo rol de ${user.username}`"
  >
    <template #body>
      <div class="space-y-4">
        <UFormField label="Rol actual">
          <UBadge color="neutral" variant="subtle">
            {{ user.role }}
          </UBadge>
        </UFormField>

        <UFormField label="Nuevo rol" name="role_id">
          <USelect
            v-model="selectedRoleId"
            :items="rolItems"
            placeholder="Selecciona un rol"
            class="w-full"
          />
        </UFormField>

        <UAlert
          v-if="!sinCambios"
          color="warning"
          variant="subtle"
          icon="i-lucide-triangle-alert"
          :title="`Cambiar rol de ${user.username}`"
          :description="`El rol pasará de «${rolActual}» a «${rolNuevo}». Esto afecta de inmediato sus permisos.`"
        />

        <div class="flex justify-end gap-2">
          <UButton
            label="Cancelar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton
            label="Confirmar cambio"
            color="warning"
            variant="solid"
            :disabled="sinCambios"
            @click="confirmarCambio"
          />
        </div>
      </div>
    </template>
  </UModal>
</template>

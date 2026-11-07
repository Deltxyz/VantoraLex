<script setup lang="ts">
// app/components/usuario/RolesModal.vue
// Lista y crea los roles propios del estudio.
import type { Rol } from '~/types'

const api = useApi()
const toast = useToast()

const open = ref(false)
const cargando = ref(false)
const creando = ref(false)
const nuevoRol = ref('')
const roles = ref<Rol[]>([])

async function cargarRoles() {
  cargando.value = true
  try {
    roles.value = await api.get<Rol[]>('/usuarios/roles')
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudieron cargar los roles'),
      color: 'error'
    })
  } finally {
    cargando.value = false
  }
}

watch(open, (isOpen) => {
  if (isOpen) cargarRoles()
})

async function crearRol() {
  const name = nuevoRol.value.trim()
  if (!name) return

  creando.value = true
  try {
    await api.post('/usuarios/roles', { name })
    toast.add({
      title: 'Rol creado',
      description: `El rol "${name}" ya está disponible`,
      color: 'success'
    })
    nuevoRol.value = ''
    await cargarRoles()
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo crear el rol'),
      color: 'error'
    })
  } finally {
    creando.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    title="Roles del estudio"
    description="Los roles son propios de tu estudio y se asignan a tu personal."
  >
    <UButton
      label="Roles"
      icon="i-lucide-shield"
      color="neutral"
      variant="subtle"
    />

    <template #body>
      <div class="space-y-4">
        <div class="flex flex-wrap gap-2">
          <UBadge
            v-for="rol in roles"
            :key="rol.id"
            color="info"
            variant="subtle"
          >
            {{ rol.name }}
          </UBadge>
          <span v-if="!cargando && roles.length === 0" class="text-sm text-muted">
            Aún no hay roles.
          </span>
        </div>

        <div class="flex items-end gap-2">
          <UFormField label="Nuevo rol" class="flex-1">
            <UInput
              v-model="nuevoRol"
              class="w-full"
              placeholder="Ej. practicante"
              @keyup.enter="crearRol"
            />
          </UFormField>
          <UButton
            label="Crear"
            icon="i-lucide-plus"
            color="primary"
            :loading="creando"
            :disabled="!nuevoRol.trim()"
            @click="crearRol"
          />
        </div>

        <p class="text-xs text-muted">
          Los roles nuevos aparecen al crear o editar un usuario.
        </p>
      </div>
    </template>
  </UModal>
</template>

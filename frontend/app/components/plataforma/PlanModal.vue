<script setup lang="ts">
import type { Plan } from '~/types'

const props = defineProps<{
  plan?: Plan | null
}>()

const open = defineModel<boolean>('open', { default: false })
const emit = defineEmits<{ saved: [] }>()

const api = useApi()
const toast = useToast()

const esEdicion = computed(() => Boolean(props.plan?.id))

const codigo = ref('')
const nombre = ref('')
const descripcion = ref('')
const precio = ref<number | undefined>(undefined)
const limiteUsuarios = ref<number | undefined>(undefined)
const limiteExpedientes = ref<number | undefined>(undefined)
const limiteAlmacenamiento = ref<number | undefined>(undefined)
const isActive = ref(true)
const orden = ref<number>(0)
const guardando = ref(false)

watch(open, (abierto) => {
  if (!abierto) return
  codigo.value = props.plan?.codigo ?? ''
  nombre.value = props.plan?.nombre ?? ''
  descripcion.value = props.plan?.descripcion ?? ''
  precio.value = props.plan?.precio_mensual ?? 0
  limiteUsuarios.value = props.plan?.limite_usuarios ?? undefined
  limiteExpedientes.value = props.plan?.limite_expedientes ?? undefined
  limiteAlmacenamiento.value = props.plan?.limite_almacenamiento_mb ?? undefined
  isActive.value = props.plan?.is_active ?? true
  orden.value = props.plan?.orden ?? 0
})

function numeroOLimite(valor: number | undefined): number | null {
  const numero = Number(valor)
  if (!Number.isFinite(numero) || numero <= 0) return null
  return numero
}

async function guardar() {
  if (!codigo.value.trim() || !nombre.value.trim()) {
    toast.add({ title: 'Código y nombre son obligatorios', color: 'warning' })
    return
  }

  const precioNumero = Number(precio.value)
  const ordenNumero = Number(orden.value)

  const payload = {
    nombre: nombre.value.trim(),
    descripcion: descripcion.value.trim(),
    precio_mensual: Number.isFinite(precioNumero) ? precioNumero : 0,
    limite_usuarios: numeroOLimite(limiteUsuarios.value),
    limite_expedientes: numeroOLimite(limiteExpedientes.value),
    limite_almacenamiento_mb: numeroOLimite(limiteAlmacenamiento.value),
    is_active: isActive.value,
    orden: Number.isFinite(ordenNumero) ? ordenNumero : 0
  }

  guardando.value = true
  try {
    if (esEdicion.value && props.plan) {
      await api.patch(`/plataforma/planes/${props.plan.id}`, payload)
      toast.add({ title: 'Plan actualizado', color: 'success' })
    } else {
      await api.post('/plataforma/planes', {
        codigo: codigo.value.trim(),
        ...payload
      })
      toast.add({ title: 'Plan creado', color: 'success' })
    }
    emit('saved')
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo guardar el plan'),
      color: 'error'
    })
  } finally {
    guardando.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="esEdicion ? 'Editar plan' : 'Nuevo plan'"
    description="Los límites vacíos se interpretan como ilimitados."
  >
    <template #body>
      <div class="flex flex-col gap-4">
        <UFormField label="Código">
          <UInput
            v-model="codigo"
            :disabled="esEdicion"
            class="w-full"
            placeholder="ej. estudio"
          />
        </UFormField>

        <UFormField label="Nombre">
          <UInput v-model="nombre" class="w-full" placeholder="ej. Estudio" />
        </UFormField>

        <UFormField label="Descripción">
          <UInput
            v-model="descripcion"
            class="w-full"
            placeholder="Para quién es este plan"
          />
        </UFormField>

        <div class="grid gap-4 sm:grid-cols-2">
          <UFormField label="Precio mensual (S/)">
            <UInput
              v-model.number="precio"
              type="number"
              min="0"
              step="0.01"
              class="w-full"
            />
          </UFormField>

          <UFormField label="Orden">
            <UInput v-model.number="orden" type="number" class="w-full" />
          </UFormField>

          <UFormField label="Límite de usuarios">
            <UInput
              v-model.number="limiteUsuarios"
              type="number"
              min="1"
              class="w-full"
              placeholder="Ilimitado"
            />
          </UFormField>

          <UFormField label="Límite de expedientes">
            <UInput
              v-model.number="limiteExpedientes"
              type="number"
              min="1"
              class="w-full"
              placeholder="Ilimitado"
            />
          </UFormField>

          <UFormField label="Almacenamiento (MB)">
            <UInput
              v-model.number="limiteAlmacenamiento"
              type="number"
              min="1"
              class="w-full"
              placeholder="Ilimitado"
            />
          </UFormField>
        </div>

        <UCheckbox v-model="isActive" label="Plan disponible en el catálogo" />

        <div class="flex justify-end gap-2">
          <UButton
            label="Cancelar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton
            :label="esEdicion ? 'Guardar' : 'Crear plan'"
            color="primary"
            :loading="guardando"
            @click="guardar"
          />
        </div>
      </div>
    </template>
  </UModal>
</template>

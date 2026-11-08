<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { Cliente, ClientePayload } from '~/types'

const props = defineProps<{
  cliente?: Cliente | null
}>()

const emit = defineEmits<{ saved: [cliente: Cliente] }>()

const api = useApi()
const toast = useToast()

const documentoItems = [
  { label: 'DNI', value: 'DNI' },
  { label: 'RUC', value: 'RUC' },
  { label: 'Carné de extranjería', value: 'CE' },
  { label: 'Pasaporte', value: 'PASAPORTE' },
  { label: 'Otro', value: 'OTRO' }
]

const schema = z.object({
  nombre: z.string().min(2, 'Escribe el nombre del cliente').max(150),
  tipo_documento: z.enum(['DNI', 'RUC', 'CE', 'PASAPORTE', 'OTRO']),
  numero_documento: z.string().max(20),
  telefono: z.string().max(30),
  email: z.string().max(150).refine(
    valor => !valor || /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(valor),
    'Correo inválido'
  ),
  direccion: z.string().max(200),
  notas: z.string().max(500)
})
type Schema = z.output<typeof schema>

const open = ref(false)
const guardando = ref(false)
const masDatos = ref(false)

const state = reactive<Schema>({
  nombre: '',
  tipo_documento: 'DNI',
  numero_documento: '',
  telefono: '',
  email: '',
  direccion: '',
  notas: ''
})

const esEdicion = computed(() => !!props.cliente)

function reiniciar() {
  const cliente = props.cliente
  state.nombre = cliente?.nombre ?? ''
  state.tipo_documento = cliente?.tipo_documento ?? 'DNI'
  state.numero_documento = cliente?.numero_documento ?? ''
  state.telefono = cliente?.telefono ?? ''
  state.email = cliente?.email ?? ''
  state.direccion = cliente?.direccion ?? ''
  state.notas = cliente?.notas ?? ''
  masDatos.value = !!(
    cliente && (cliente.telefono || cliente.email || cliente.direccion || cliente.notas)
  )
}

watch(open, (abierto) => {
  if (abierto) reiniciar()
})

async function onSubmit(event: FormSubmitEvent<Schema>) {
  const payload: ClientePayload = {
    ...event.data,
    numero_documento: event.data.numero_documento.trim() || null
  }

  guardando.value = true
  try {
    const cliente = props.cliente
      ? await api.patch<Cliente, ClientePayload>(`/clientes/${props.cliente.id}`, payload)
      : await api.post<Cliente, ClientePayload>('/clientes/', payload)

    toast.add({
      title: props.cliente ? 'Cliente actualizado' : 'Cliente registrado',
      description: cliente.nombre,
      color: 'success',
      icon: 'i-lucide-circle-check'
    })
    emit('saved', cliente)
    open.value = false
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo guardar el cliente'),
      color: 'error',
      icon: 'i-lucide-circle-x'
    })
  } finally {
    guardando.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="esEdicion ? 'Editar cliente' : 'Nuevo cliente'"
    description="Registra solo el nombre: el resto de datos es opcional."
  >
    <UButton
      :label="esEdicion ? 'Editar' : 'Nuevo cliente'"
      :icon="esEdicion ? 'i-lucide-pencil' : 'i-lucide-user-plus'"
      :color="esEdicion ? 'neutral' : 'primary'"
      :variant="esEdicion ? 'subtle' : 'solid'"
    />

    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Nombre completo" name="nombre">
          <UInput
            v-model="state.nombre"
            class="w-full"
            placeholder="Ej. Juan Pérez"
            autocomplete="name"
            autofocus
          />
        </UFormField>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField label="Tipo de documento" name="tipo_documento">
            <USelect
              v-model="state.tipo_documento"
              :items="documentoItems"
              class="w-full"
            />
          </UFormField>
          <UFormField label="Número de documento" name="numero_documento">
            <UInput
              v-model="state.numero_documento"
              class="w-full"
              placeholder="Opcional"
            />
          </UFormField>
        </div>

        <UButton
          :label="masDatos ? 'Ocultar datos de contacto' : 'Agregar teléfono, correo o notas'"
          :icon="masDatos ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'"
          color="neutral"
          variant="ghost"
          size="sm"
          @click="masDatos = !masDatos"
        />

        <div v-if="masDatos" class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField label="Teléfono" name="telefono">
            <UInput
              v-model="state.telefono"
              class="w-full"
              placeholder="Ej. 999 888 777"
              autocomplete="tel"
            />
          </UFormField>
          <UFormField label="Correo" name="email">
            <UInput
              v-model="state.email"
              class="w-full"
              placeholder="cliente@correo.com"
              autocomplete="email"
            />
          </UFormField>
          <UFormField label="Dirección" name="direccion">
            <UInput
              v-model="state.direccion"
              class="w-full"
              placeholder="Opcional"
            />
          </UFormField>
          <UFormField label="Notas" name="notas">
            <UInput
              v-model="state.notas"
              class="w-full"
              placeholder="Referencias, cómo llegó, etc."
            />
          </UFormField>
        </div>

        <div class="flex justify-end gap-2">
          <UButton
            label="Cancelar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton
            :label="esEdicion ? 'Guardar cambios' : 'Registrar cliente'"
            color="primary"
            type="submit"
            :loading="guardando"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

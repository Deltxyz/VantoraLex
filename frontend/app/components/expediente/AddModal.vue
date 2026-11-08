<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { Cliente, Expediente } from '~/types'

const props = defineProps<{
  clienteId?: number
}>()

const api = useApi()
const toast = useToast()

const schema = z.object({
  codigo: z.string().min(2, 'Mínimo 2 caracteres').max(50),
  cliente_id: z.number({ message: 'Selecciona o registra un cliente' }),
  materia: z.string().min(2, 'Ingresa la materia').max(100),
  juzgado: z.string().max(150)
})
type Schema = z.output<typeof schema>

const open = ref(false)
const guardando = ref(false)
const clientes = ref<Cliente[]>([])
const clienteMenuOpen = ref(false)
const clienteBusqueda = ref('')

const state = reactive<Partial<Schema>>({
  codigo: '',
  cliente_id: undefined,
  materia: '',
  juzgado: ''
})

const emit = defineEmits<{ created: [expediente: Expediente] }>()

const clienteItems = computed(() =>
  clientes.value.map(cliente => ({
    label: cliente.nombre,
    value: cliente.id,
    description: [
      cliente.numero_documento
        ? `${cliente.tipo_documento} ${cliente.numero_documento}`
        : '',
      cliente.telefono
    ].filter(Boolean).join(' · ')
  }))
)

async function cargarClientes() {
  try {
    clientes.value = await api.get<Cliente[]>('/clientes/')
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudieron cargar los clientes'),
      color: 'error'
    })
  }
}

watch(open, async (abierto) => {
  if (!abierto) return
  await cargarClientes()
  state.cliente_id = props.clienteId
})

async function crearClienteRapido(nombre: string) {
  const limpio = nombre.trim()
  if (limpio.length < 2) return
  try {
    const cliente = await api.post<Cliente, { nombre: string }>(
      '/clientes/',
      { nombre: limpio }
    )
    clientes.value = [cliente, ...clientes.value]
    state.cliente_id = cliente.id
    clienteMenuOpen.value = false
    clienteBusqueda.value = ''
    toast.add({
      title: 'Cliente registrado',
      description: `${cliente.nombre} ya está disponible para el expediente.`,
      color: 'success',
      icon: 'i-lucide-user-check'
    })
  } catch (error) {
    // Puede existir ya con otro acento/espaciado: recargamos para elegirlo.
    await cargarClientes()
    toast.add({
      title: 'No se pudo registrar el cliente',
      description: apiErrorDetail(error, 'Selecciona el cliente de la lista'),
      color: 'error'
    })
  }
}

async function onSubmit(event: FormSubmitEvent<Schema>) {
  guardando.value = true
  try {
    const expediente = await api.post<Expediente>('/expedientes/', {
      ...event.data,
      estado: 'activo'
    })
    toast.add({
      title: 'Expediente registrado',
      description: `${expediente.codigo} · ${expediente.cliente}`,
      color: 'success'
    })
    emit('created', expediente)
    open.value = false
    state.codigo = ''
    state.cliente_id = props.clienteId
    state.materia = ''
    state.juzgado = ''
  } catch (error) {
    toast.add({
      title: 'Error',
      description: apiErrorDetail(error, 'No se pudo registrar el expediente'),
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
    title="Nuevo expediente"
    description="Escribe el cliente y, si no existe, regístralo sin salir del formulario."
  >
    <UButton label="Nuevo expediente" icon="i-lucide-folder-plus" color="primary" />

    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField label="Código del expediente" name="codigo">
          <UInput
            v-model="state.codigo"
            class="w-full"
            placeholder="Ej. 00123-2026-0-3101-JR-LA-01"
          />
        </UFormField>

        <UFormField label="Cliente" name="cliente_id">
          <USelectMenu
            v-model="state.cliente_id"
            v-model:open="clienteMenuOpen"
            v-model:search-term="clienteBusqueda"
            :items="clienteItems"
            value-key="value"
            create-item
            search-input
            placeholder="Busca o escribe un cliente nuevo"
            class="w-full"
            @create="crearClienteRapido"
          >
            <template #create-item-label="{ item }">
              Crear "{{ item }}"
            </template>
          </USelectMenu>
          <template #hint>
            <span class="text-xs text-muted">
              Si no aparece, escribe el nombre y elige “Crear”.
            </span>
          </template>
        </UFormField>

        <UFormField label="Materia" name="materia">
          <UInput
            v-model="state.materia"
            class="w-full"
            placeholder="Ej. Laboral, Civil, Penal"
          />
        </UFormField>

        <UFormField label="Juzgado" name="juzgado">
          <UInput
            v-model="state.juzgado"
            class="w-full"
            placeholder="Juzgado o sala (opcional)"
          />
        </UFormField>

        <div class="flex justify-end gap-2">
          <UButton
            label="Cancelar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton
            label="Registrar"
            color="primary"
            type="submit"
            :loading="guardando"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

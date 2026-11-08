<script setup lang="ts">
import * as z from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type {
  PlantillaEscrito,
  PlantillaPayload,
  PlantillaTipo,
  PlantillaVariable
} from '~/types'

const props = defineProps<{
  plantilla?: PlantillaEscrito
}>()

const emit = defineEmits<{ saved: [plantilla: PlantillaEscrito] }>()

const api = useApi()
const toast = useToast()
const open = defineModel<boolean>('open', { default: false })

const guardando = ref(false)
const variables = ref<PlantillaVariable[]>([])

const schema = z.object({
  nombre: z.string().min(3, 'Ponle un nombre a la plantilla').max(150),
  tipo: z.enum([
    'demanda',
    'contestacion',
    'escrito',
    'resolucion',
    'carta',
    'otro'
  ]),
  contenido: z.string().min(10, 'Escribe el cuerpo del escrito').max(100000),
  is_active: z.boolean()
})
type Schema = z.output<typeof schema>

const state = reactive<Partial<Schema>>({
  tipo: 'escrito',
  contenido: '',
  is_active: true
})

const tipoItems: { label: string, value: PlantillaTipo }[] = [
  { label: 'Demanda', value: 'demanda' },
  { label: 'Contestación', value: 'contestacion' },
  { label: 'Escrito', value: 'escrito' },
  { label: 'Resolución', value: 'resolucion' },
  { label: 'Carta', value: 'carta' },
  { label: 'Otro', value: 'otro' }
]

const esEdicion = computed(() => Boolean(props.plantilla))

function cargar() {
  if (props.plantilla) {
    state.nombre = props.plantilla.nombre
    state.tipo = props.plantilla.tipo
    state.contenido = props.plantilla.contenido
    state.is_active = props.plantilla.is_active
    return
  }
  state.nombre = ''
  state.tipo = 'escrito'
  state.contenido = ''
  state.is_active = true
}

async function cargarVariables() {
  try {
    variables.value = await api.get<PlantillaVariable[]>('/plantillas/variables')
  } catch {
    variables.value = []
  }
}

watch(open, async (abierto) => {
  if (!abierto) return
  cargar()
  await cargarVariables()
})

function insertar(clave: string) {
  const actual = state.contenido ?? ''
  const separador = actual && !/\s$/.test(actual) ? ' ' : ''
  state.contenido = `${actual}${separador}{{${clave}}}`
}

async function onSubmit(event: FormSubmitEvent<Schema>) {
  const payload: PlantillaPayload = {
    nombre: event.data.nombre.trim(),
    tipo: event.data.tipo,
    contenido: event.data.contenido.trim(),
    is_active: event.data.is_active
  }

  guardando.value = true
  try {
    const guardada = props.plantilla
      ? await api.patch<PlantillaEscrito, PlantillaPayload>(
          `/plantillas/${props.plantilla.id}`,
          payload
        )
      : await api.post<PlantillaEscrito, PlantillaPayload>(
          '/plantillas/',
          payload
        )

    toast.add({
      title: esEdicion.value ? 'Plantilla actualizada' : 'Plantilla creada',
      description: guardada.nombre,
      color: 'success'
    })
    emit('saved', guardada)
    open.value = false
  } catch (error) {
    toast.add({
      title: 'No se pudo guardar',
      description: apiErrorDetail(error, 'Revisa los datos de la plantilla'),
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
    :title="esEdicion ? 'Editar plantilla' : 'Nueva plantilla de escrito'"
    description="Usa variables entre dobles llaves para rellenar los datos del expediente."
  >
    <template #body>
      <UForm
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div class="sm:col-span-2">
            <UFormField label="Nombre" name="nombre">
              <UInput
                v-model="state.nombre"
                class="w-full"
                placeholder="Ej. Demanda laboral de desnaturalización"
              />
            </UFormField>
          </div>
          <UFormField label="Tipo" name="tipo">
            <USelect v-model="state.tipo" :items="tipoItems" class="w-full" />
          </UFormField>
        </div>

        <UFormField label="Contenido" name="contenido">
          <UTextarea
            v-model="state.contenido"
            class="w-full font-mono text-sm"
            :rows="14"
            placeholder="SEÑOR JUEZ DEL {{juzgado}}...&#10;&#10;Yo, {{cliente}}, identificado con {{cliente_documento}}, recurro..."
          />
        </UFormField>

        <div class="rounded-lg border border-default p-3">
          <p class="text-xs font-medium uppercase text-muted">
            Variables disponibles
          </p>
          <div class="mt-2 flex flex-wrap gap-1.5">
            <UButton
              v-for="variable in variables"
              :key="variable.clave"
              :label="variable.clave"
              :title="variable.descripcion"
              color="neutral"
              variant="subtle"
              size="xs"
              @click="insertar(variable.clave)"
            />
          </div>
          <p class="mt-2 text-xs text-muted">
            Haz clic para insertarlas al final del texto. Se reemplazan al
            generar el escrito.
          </p>
        </div>

        <USwitch
          v-model="state.is_active"
          label="Plantilla activa"
          description="Las plantillas inactivas no se pueden usar para generar escritos."
        />

        <div class="flex justify-end gap-2">
          <UButton
            label="Cancelar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton
            :label="esEdicion ? 'Guardar' : 'Crear plantilla'"
            color="primary"
            type="submit"
            :loading="guardando"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>

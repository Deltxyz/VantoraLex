<script setup lang="ts">
import type {
  Expediente,
  PlantillaEscrito,
  PlantillaGenerada
} from '~/types'

const props = defineProps<{
  plantilla?: PlantillaEscrito | null
  expedienteId?: number
}>()

const open = defineModel<boolean>('open', { default: false })

const api = useApi()
const toast = useToast()

const cargando = ref(false)
const generando = ref(false)
const plantillas = ref<PlantillaEscrito[]>([])
const expedientes = ref<Expediente[]>([])
const plantillaId = ref(0)
const expedienteSeleccionado = ref(0)
const generada = ref<PlantillaGenerada | null>(null)

const plantillaItems = computed(() =>
  plantillas.value.map(plantilla => ({
    label: plantilla.nombre,
    value: plantilla.id,
    description: plantillaTipoLabel(plantilla.tipo)
  }))
)

const expedienteItems = computed(() => [
  { label: 'Sin expediente (datos del estudio)', value: 0 },
  ...expedientes.value.map(expediente => ({
    label: `${expediente.codigo} · ${expediente.cliente}`,
    value: expediente.id
  }))
])

const plantillaActual = computed(() =>
  plantillas.value.find(plantilla => plantilla.id === plantillaId.value) ?? null
)

async function cargar() {
  cargando.value = true
  try {
    const [listaPlantillas, listaExpedientes] = await Promise.all([
      api.get<PlantillaEscrito[]>('/plantillas/'),
      api.get<Expediente[]>('/expedientes/')
    ])
    plantillas.value = listaPlantillas
    expedientes.value = listaExpedientes

    plantillaId.value = props.plantilla?.id
      ?? listaPlantillas[0]?.id
      ?? 0
    expedienteSeleccionado.value = props.expedienteId
      ?? (listaExpedientes.length === 1 ? listaExpedientes[0]!.id : 0)
  } catch (error) {
    toast.add({
      title: 'No se pudo cargar',
      description: apiErrorDetail(error, 'Intenta nuevamente'),
      color: 'error'
    })
  } finally {
    cargando.value = false
  }
}

watch(open, async (abierto) => {
  if (!abierto) return
  generada.value = null
  await cargar()
})

async function generar() {
  if (!plantillaId.value) {
    toast.add({
      title: 'Selecciona una plantilla',
      description: 'Elige la plantilla que quieres usar.',
      color: 'warning'
    })
    return
  }

  generando.value = true
  try {
    generada.value = await api.post<PlantillaGenerada, { expediente_id: number | null }>(
      `/plantillas/${plantillaId.value}/generar`,
      { expediente_id: expedienteSeleccionado.value || null }
    )
  } catch (error) {
    toast.add({
      title: 'No se pudo generar',
      description: apiErrorDetail(error, 'Revisa la plantilla y el expediente'),
      color: 'error'
    })
  } finally {
    generando.value = false
  }
}

async function copiar() {
  if (!generada.value) return
  try {
    await navigator.clipboard.writeText(generada.value.contenido)
    toast.add({
      title: 'Copiado',
      description: 'El escrito está en el portapapeles.',
      color: 'success'
    })
  } catch {
    toast.add({
      title: 'No se pudo copiar',
      description: 'Copia el texto manualmente desde la vista previa.',
      color: 'warning'
    })
  }
}

function descargar() {
  if (!generada.value) return
  const nombre = (generada.value.nombre || 'escrito')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
  const blob = new Blob([generada.value.contenido], {
    type: 'text/plain;charset=utf-8'
  })
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = `${nombre || 'escrito'}.txt`
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
  URL.revokeObjectURL(url)
}
</script>

<template>
  <UModal
    v-model:open="open"
    title="Generar escrito"
    description="Elige la plantilla y el expediente; las variables se reemplazan con sus datos."
  >
    <template #body>
      <div class="flex flex-col gap-4">
        <UFormField label="Plantilla">
          <USelect
            v-model="plantillaId"
            :items="plantillaItems"
            class="w-full"
            :loading="cargando"
            placeholder="Selecciona una plantilla"
          />
        </UFormField>

        <UFormField label="Expediente">
          <USelect
            v-model="expedienteSeleccionado"
            :items="expedienteItems"
            class="w-full"
            :loading="cargando"
            :disabled="Boolean(props.expedienteId)"
          />
        </UFormField>

        <UButton
          label="Generar vista previa"
          icon="i-lucide-wand-sparkles"
          color="primary"
          :loading="generando"
          :disabled="!plantillaId"
          @click="generar"
        />

        <template v-if="generada">
          <div class="flex items-center justify-between gap-2">
            <p class="text-sm font-medium">
              {{ generada.nombre }}
            </p>
            <div class="flex items-center gap-2">
              <UButton
                label="Copiar"
                icon="i-lucide-copy"
                color="neutral"
                variant="subtle"
                size="sm"
                @click="copiar"
              />
              <UButton
                label="Descargar .txt"
                icon="i-lucide-download"
                color="neutral"
                variant="subtle"
                size="sm"
                @click="descargar"
              />
            </div>
          </div>
          <pre class="max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-lg border border-default bg-elevated/30 p-3 font-sans text-sm">{{ generada.contenido }}</pre>
        </template>

        <UAlert
          v-else-if="plantillaActual"
          color="neutral"
          variant="subtle"
          icon="i-lucide-info"
          :title="`Plantilla: ${plantillaActual.nombre}`"
          :description="plantillaTipoLabel(plantillaActual.tipo)"
        />

        <div class="flex justify-end gap-2">
          <UButton
            label="Cerrar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
        </div>
      </div>
    </template>
  </UModal>
</template>

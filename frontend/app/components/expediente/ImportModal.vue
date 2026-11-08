<script setup lang="ts">
import type { ImportacionResultado } from '~/types'

const open = defineModel<boolean>('open', { default: false })
const emit = defineEmits<{ imported: [] }>()

const api = useApi()
const toast = useToast()

const archivo = ref<File | null>(null)
const resultado = ref<ImportacionResultado | null>(null)
const importando = ref(false)

const PLANTILLA = [
  'codigo,cliente,documento,tipo_documento,materia,juzgado,estado',
  'EXP-2026-001,Juan Pérez,12345678,DNI,Laboral,1° Juzgado Civil,activo',
  'EXP-2026-002,Empresa SAC,20123456789,RUC,Civil,2° Juzgado Civil,activo'
].join('\n')

watch(open, (abierto) => {
  if (!abierto) return
  archivo.value = null
  resultado.value = null
})

function descargarPlantilla() {
  const blob = new Blob([`\uFEFF${PLANTILLA}`], {
    type: 'text/csv;charset=utf-8'
  })
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = 'plantilla-expedientes.csv'
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
  URL.revokeObjectURL(url)
}

async function importar() {
  if (!archivo.value) {
    toast.add({
      title: 'Falta el archivo',
      description: 'Selecciona un CSV con el formato de la plantilla.',
      color: 'warning'
    })
    return
  }
  if (archivo.value.size > 2 * 1024 * 1024) {
    toast.add({
      title: 'Archivo demasiado grande',
      description: 'El CSV no puede superar los 2 MB.',
      color: 'warning'
    })
    return
  }

  importando.value = true
  try {
    const form = new FormData()
    form.append('archivo', archivo.value)
    resultado.value = await api.postForm<ImportacionResultado>(
      '/expedientes/importar',
      form
    )
    toast.add({
      title: 'Importación terminada',
      description: `${resultado.value.creados} expediente(s) creado(s), ${resultado.value.omitidos} omitido(s).`,
      color: resultado.value.omitidos > 0 ? 'warning' : 'success'
    })
    if (resultado.value.creados > 0) emit('imported')
  } catch (error) {
    toast.add({
      title: 'No se pudo importar',
      description: apiErrorDetail(error, 'Revisa el formato del CSV'),
      color: 'error'
    })
  } finally {
    importando.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    title="Importar expedientes desde CSV"
    description="Crea expedientes en lote; los clientes se reutilizan por documento o nombre."
  >
    <template #body>
      <div class="flex flex-col gap-4">
        <UAlert
          color="neutral"
          variant="subtle"
          icon="i-lucide-info"
          title="Formato esperado"
          description="Columnas obligatorias: codigo, cliente y materia. Opcionales: documento, tipo_documento, juzgado y estado. Usa coma o punto y coma como separador."
        />

        <div class="flex flex-wrap items-center gap-2">
          <UButton
            label="Descargar plantilla CSV"
            icon="i-lucide-file-down"
            color="neutral"
            variant="subtle"
            size="sm"
            @click="descargarPlantilla"
          />
          <span class="text-xs text-muted">Máximo 1 000 filas y 2 MB.</span>
        </div>

        <UFileUpload
          v-model="archivo"
          accept=".csv,text/csv"
          :multiple="false"
          label="Arrastra el CSV o haz clic para seleccionarlo"
          description="El documento del cliente evita duplicados (DNI/RUC)."
          class="w-full"
        />

        <template v-if="resultado">
          <UAlert
            :color="resultado.omitidos > 0 ? 'warning' : 'success'"
            variant="subtle"
            :icon="resultado.omitidos > 0
              ? 'i-lucide-triangle-alert'
              : 'i-lucide-circle-check'"
            :title="`${resultado.creados} creado(s) de ${resultado.total} fila(s)`"
            :description="`${resultado.omitidos} fila(s) omitida(s).`"
          />

          <div
            v-if="resultado.errores.length > 0"
            class="max-h-48 overflow-auto rounded-lg border border-default"
          >
            <table class="w-full text-sm">
              <thead class="bg-elevated/50 text-left">
                <tr>
                  <th class="px-3 py-2 font-medium">
                    Fila
                  </th>
                  <th class="px-3 py-2 font-medium">
                    Motivo
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="error in resultado.errores"
                  :key="`${error.fila}-${error.mensaje}`"
                  class="border-t border-default"
                >
                  <td class="px-3 py-2 text-muted">
                    {{ error.fila }}
                  </td>
                  <td class="px-3 py-2">
                    {{ error.mensaje }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>

        <div class="flex justify-end gap-2">
          <UButton
            label="Cerrar"
            color="neutral"
            variant="subtle"
            @click="open = false"
          />
          <UButton
            label="Importar"
            icon="i-lucide-upload"
            color="primary"
            :loading="importando"
            :disabled="!archivo"
            @click="importar"
          />
        </div>
      </div>
    </template>
  </UModal>
</template>

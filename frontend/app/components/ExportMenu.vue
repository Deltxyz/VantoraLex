<script setup lang="ts">
import type { DropdownMenuItem } from '@nuxt/ui'
import type { FormatoExportacion, RecursoExportable } from '~/types'

const props = defineProps<{
  recurso: RecursoExportable
  query?: Record<string, string | number | undefined | null>
}>()

const config = useRuntimeConfig()

function descargar(formato: FormatoExportacion) {
  const params = new URLSearchParams({ formato })
  for (const [clave, valor] of Object.entries(props.query ?? {})) {
    if (valor === undefined || valor === null || valor === '') continue
    params.set(clave, String(valor))
  }
  descargarArchivo(
    `${config.public.apiBase}/exportar/${props.recurso}?${params.toString()}`
  )
}

const items: DropdownMenuItem[][] = [[
  {
    label: 'Excel (.xlsx)',
    icon: 'i-lucide-file-spreadsheet',
    onSelect: () => descargar('xlsx')
  },
  {
    label: 'PDF',
    icon: 'i-lucide-file-text',
    onSelect: () => descargar('pdf')
  }
]]
</script>

<template>
  <UDropdownMenu :items="items" :content="{ align: 'end' }">
    <UButton
      label="Exportar"
      icon="i-lucide-download"
      color="neutral"
      variant="subtle"
      aria-label="Exportar listado"
    />
  </UDropdownMenu>
</template>

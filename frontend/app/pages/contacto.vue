<script setup lang="ts">
definePageMeta({
  layout: false
})

useHead({
  title: 'Contacto — VantoraLex'
})

const toast = useToast()

const form = reactive({
  nombre: '',
  email: '',
  mensaje: ''
})

function enviar() {
  toast.add({
    title: 'Mensaje enviado',
    description: 'Te responderemos a la brevedad.',
    color: 'success',
    icon: 'i-lucide-circle-check'
  })
  form.nombre = ''
  form.email = ''
  form.mensaje = ''
}
</script>

<template>
  <div class="min-h-screen bg-default text-highlighted">
    <header class="border-b border-default bg-default/80 backdrop-blur">
      <div class="mx-auto flex max-w-3xl items-center justify-between gap-4 px-4 py-3">
        <NuxtLink to="/" class="flex items-center gap-2 font-semibold">
          <UIcon name="i-lucide-scale" class="size-6 text-primary" />
          <span>VantoraLex</span>
        </NuxtLink>
        <nav class="flex items-center gap-4 text-sm">
          <NuxtLink to="/privacidad" class="text-muted hover:text-highlighted">
            Privacidad
          </NuxtLink>
          <NuxtLink to="/terminos" class="text-muted hover:text-highlighted">
            Términos
          </NuxtLink>
        </nav>
      </div>
    </header>

    <main class="mx-auto max-w-3xl px-4 py-12">
      <h1 class="text-3xl font-bold">
        Contacto
      </h1>
      <p class="mt-2 text-muted">
        ¿Tienes dudas o quieres una demo? Escríbenos.
      </p>

      <div class="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2">
        <UCard>
          <div class="flex flex-col gap-2">
            <div class="flex size-10 items-center justify-center rounded-lg bg-primary/10">
              <UIcon name="i-lucide-mail" class="size-5 text-primary" />
            </div>
            <h3 class="font-semibold">
              Correo
            </h3>
            <p class="text-sm text-muted">
              contacto@vantoralex.com
            </p>
          </div>
        </UCard>
        <UCard>
          <div class="flex flex-col gap-2">
            <div class="flex size-10 items-center justify-center rounded-lg bg-primary/10">
              <UIcon name="i-lucide-map-pin" class="size-5 text-primary" />
            </div>
            <h3 class="font-semibold">
              Ubicación
            </h3>
            <p class="text-sm text-muted">
              Lima, Perú
            </p>
          </div>
        </UCard>
      </div>

      <form class="mt-8 flex flex-col gap-4" @submit.prevent="enviar">
        <UFormField label="Nombre">
          <UInput
            v-model="form.nombre"
            placeholder="Tu nombre"
            required
          />
        </UFormField>
        <UFormField label="Correo">
          <UInput
            v-model="form.email"
            type="email"
            placeholder="tu@correo.com"
            required
          />
        </UFormField>
        <UFormField label="Mensaje">
          <UTextarea
            v-model="form.mensaje"
            placeholder="Cuéntanos en qué podemos ayudarte"
            :rows="5"
            required
          />
        </UFormField>
        <UButton
          type="submit"
          label="Enviar mensaje"
          color="primary"
        />
      </form>

      <div class="mt-10 flex flex-wrap gap-4 text-sm">
        <NuxtLink to="/privacidad" class="text-primary">
          Política de privacidad
        </NuxtLink>
        <NuxtLink to="/terminos" class="text-primary">
          Términos y condiciones
        </NuxtLink>
        <NuxtLink to="/" class="text-muted">
          Volver al inicio
        </NuxtLink>
      </div>
    </main>

    <footer class="border-t border-default">
      <div class="mx-auto max-w-3xl px-4 py-6 text-center text-xs text-muted">
        © {{ new Date().getFullYear() }} VantoraLex. Todos los derechos reservados.
      </div>
    </footer>
  </div>
</template>

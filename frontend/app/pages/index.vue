<script setup lang="ts">
definePageMeta({
  layout: false
})

const features = [
  {
    icon: 'i-lucide-alarm-clock',
    title: 'Plazos fatales bajo control',
    description:
      'Alertas visuales por urgencia (vencido, crítico, próximo) para que ningún vencimiento se te pase.'
  },
  {
    icon: 'i-lucide-folder-open',
    title: 'Expedientes centralizados',
    description:
      'Código, cliente, materia, juzgado y estado en un solo lugar, con historial de actuaciones.'
  },
  {
    icon: 'i-lucide-inbox',
    title: 'Buzón SINOE/CEJ manual',
    description:
      'Registra notificaciones del Poder Judicial y conviértelas en actuación o plazo.'
  },
  {
    icon: 'i-lucide-wallet',
    title: 'Honorarios y cobros',
    description:
      'Seguimiento de cuentas por cobrar, pagos y vencimientos de honorarios.'
  },
  {
    icon: 'i-lucide-users',
    title: 'Equipo y roles',
    description:
      'Administrador, abogado y asistente con permisos por estudio (multi-tenant).'
  },
  {
    icon: 'i-lucide-shield-check',
    title: 'Aislamiento por estudio',
    description:
      'Cada estudio tiene sus datos, usuarios y roles; nadie ve lo de otro estudio.'
  }
]

const planes = [
  {
    name: 'Básico',
    price: 'S/ 49',
    period: '/mes',
    description: 'Para estudios pequeños que recién digitalizan su gestión.',
    features: [
      'Hasta 3 usuarios',
      'Expedientes ilimitados',
      'Plazos fatales con alertas',
      'Soporte por correo'
    ],
    highlight: false
  },
  {
    name: 'Profesional',
    price: 'S/ 99',
    period: '/mes',
    description: 'Para estudios en crecimiento que necesitan control total.',
    features: [
      'Hasta 10 usuarios',
      'Todo lo del plan Básico',
      'Honorarios y cobros',
      'Buzón SINOE/CEJ',
      'Reportes y auditoría'
    ],
    highlight: true
  },
  {
    name: 'Estudio',
    price: 'S/ 199',
    period: '/mes',
    description: 'Para estudios medianos con múltiples abogados.',
    features: [
      'Usuarios ilimitados',
      'Todo lo del plan Profesional',
      'Soporte prioritario',
      'Capacitación inicial'
    ],
    highlight: false
  }
]
</script>

<template>
  <div class="min-h-screen bg-default text-highlighted">
    <!-- Navbar -->
    <header class="sticky top-0 z-40 border-b border-default bg-default/80 backdrop-blur">
      <div class="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
        <NuxtLink to="/" class="flex items-center gap-2 font-semibold">
          <UIcon name="i-lucide-scale" class="size-6 text-primary" />
          <span>VantoraLex</span>
        </NuxtLink>
        <nav class="hidden items-center gap-6 text-sm md:flex">
          <a href="#funciones" class="text-muted hover:text-highlighted">
            Funciones
          </a>
          <a href="#planes" class="text-muted hover:text-highlighted">
            Planes
          </a>
          <NuxtLink to="/contacto" class="text-muted hover:text-highlighted">
            Contacto
          </NuxtLink>
        </nav>
        <div class="flex items-center gap-2">
          <UButton
            to="/login"
            label="Iniciar sesión"
            color="neutral"
            variant="ghost"
            size="sm"
          />
          <UButton
            to="/register"
            label="Comenzar gratis"
            color="primary"
            size="sm"
          />
        </div>
      </div>
    </header>

    <!-- Hero -->
    <section class="mx-auto max-w-6xl px-4 py-16 sm:py-24">
      <div class="flex flex-col items-center gap-6 text-center">
        <UBadge color="primary" variant="subtle">
          Hecho para estudios jurídicos en Perú
        </UBadge>
        <h1 class="max-w-3xl text-4xl font-bold tracking-tight sm:text-5xl">
          Controla tus plazos fatales y nunca pierdas un juicio por un vencimiento
        </h1>
        <p class="max-w-2xl text-lg text-muted">
          VantoraLex centraliza expedientes, plazos fatales, honorarios y el buzón
          SINOE/CEJ de tu estudio en una sola plataforma. Alertas visuales,
          multi-tenant y lista para trabajar desde el día uno.
        </p>
        <div class="flex flex-wrap items-center justify-center gap-3">
          <UButton
            to="/register"
            label="Crear mi estudio"
            color="primary"
            size="lg"
            icon="i-lucide-arrow-right"
            trailing
          />
          <UButton
            to="/login"
            label="Ya tengo cuenta"
            color="neutral"
            variant="outline"
            size="lg"
          />
        </div>
        <p class="text-xs text-muted">
          Sin tarjeta de crédito. Configuración en minutos.
        </p>
      </div>
    </section>

    <!-- Funciones -->
    <section id="funciones" class="border-t border-default bg-elevated/30">
      <div class="mx-auto max-w-6xl px-4 py-16">
        <div class="mb-10 text-center">
          <h2 class="text-3xl font-bold">
            Todo lo que tu estudio necesita
          </h2>
          <p class="mt-3 text-muted">
            Diseñado para el ritmo real de un estudio jurídico provincial.
          </p>
        </div>
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <UCard
            v-for="feature in features"
            :key="feature.title"
            class="h-full"
          >
            <div class="flex flex-col gap-3">
              <div class="flex size-10 items-center justify-center rounded-lg bg-primary/10">
                <UIcon
                  :name="feature.icon"
                  class="size-5 text-primary"
                />
              </div>
              <h3 class="font-semibold">
                {{ feature.title }}
              </h3>
              <p class="text-sm text-muted">
                {{ feature.description }}
              </p>
            </div>
          </UCard>
        </div>
      </div>
    </section>

    <!-- Planes -->
    <section id="planes" class="border-t border-default">
      <div class="mx-auto max-w-6xl px-4 py-16">
        <div class="mb-10 text-center">
          <h2 class="text-3xl font-bold">
            Planes para cada estudio
          </h2>
          <p class="mt-3 text-muted">
            Empieza gratis y escala cuando lo necesites.
          </p>
        </div>
        <div class="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <UCard
            v-for="plan in planes"
            :key="plan.name"
            :class="plan.highlight ? 'ring-2 ring-primary' : ''"
          >
            <div class="flex flex-col gap-4">
              <div>
                <div class="flex items-center justify-between">
                  <h3 class="text-xl font-semibold">
                    {{ plan.name }}
                  </h3>
                  <UBadge
                    v-if="plan.highlight"
                    color="primary"
                    variant="subtle"
                  >
                    Recomendado
                  </UBadge>
                </div>
                <p class="mt-1 text-sm text-muted">
                  {{ plan.description }}
                </p>
              </div>
              <div class="flex items-baseline gap-1">
                <span class="text-4xl font-bold">
                  {{ plan.price }}
                </span>
                <span class="text-muted">
                  {{ plan.period }}
                </span>
              </div>
              <ul class="flex flex-col gap-2 text-sm">
                <li
                  v-for="item in plan.features"
                  :key="item"
                  class="flex items-center gap-2"
                >
                  <UIcon
                    name="i-lucide-check"
                    class="size-4 text-success"
                  />
                  <span>{{ item }}</span>
                </li>
              </ul>
              <UButton
                to="/register"
                :label="plan.highlight ? 'Empezar ahora' : 'Elegir plan'"
                :color="plan.highlight ? 'primary' : 'neutral'"
                :variant="plan.highlight ? 'solid' : 'outline'"
                block
              />
            </div>
          </UCard>
        </div>
      </div>
    </section>

    <!-- CTA -->
    <section class="border-t border-default bg-primary/5">
      <div class="mx-auto max-w-3xl px-4 py-16 text-center">
        <h2 class="text-3xl font-bold">
          ¿Listo para ordenar tu estudio?
        </h2>
        <p class="mt-3 text-muted">
          Crea tu cuenta en minutos y empieza a controlar tus plazos hoy mismo.
        </p>
        <div class="mt-6 flex flex-wrap items-center justify-center gap-3">
          <UButton
            to="/register"
            label="Crear mi estudio"
            color="primary"
            size="lg"
          />
          <UButton
            to="/login"
            label="Iniciar sesión"
            color="neutral"
            variant="outline"
            size="lg"
          />
        </div>
      </div>
    </section>

    <!-- Footer -->
    <footer id="contacto" class="border-t border-default">
      <div class="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 py-8 text-sm text-muted sm:flex-row">
        <div class="flex items-center gap-2">
          <UIcon name="i-lucide-scale" class="size-5 text-primary" />
          <span>VantoraLex</span>
        </div>
        <p>
          © {{ new Date().getFullYear() }} VantoraLex. Gestión de estudios jurídicos.
        </p>
        <div class="flex items-center gap-4">
          <NuxtLink to="/login" class="hover:text-highlighted">
            Iniciar sesión
          </NuxtLink>
          <NuxtLink to="/register" class="hover:text-highlighted">
            Registrarse
          </NuxtLink>
        </div>
        <div class="flex items-center gap-4">
          <NuxtLink to="/privacidad" class="hover:text-highlighted">
            Privacidad
          </NuxtLink>
          <NuxtLink to="/terminos" class="hover:text-highlighted">
            Términos
          </NuxtLink>
          <NuxtLink to="/contacto" class="hover:text-highlighted">
            Contacto
          </NuxtLink>
        </div>
      </div>
    </footer>
  </div>
</template>

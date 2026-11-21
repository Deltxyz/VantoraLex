<script setup lang="ts">
definePageMeta({
  layout: false
})

useHead({
  title: 'Términos y condiciones — VantoraLex'
})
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
          <NuxtLink to="/contacto" class="text-muted hover:text-highlighted">
            Contacto
          </NuxtLink>
        </nav>
      </div>
    </header>

    <main class="mx-auto max-w-3xl px-4 py-12">
      <h1 class="text-3xl font-bold">
        Términos y condiciones
      </h1>
      <p class="mt-2 text-sm text-muted">
        Última actualización: 20 de noviembre de 2026
      </p>

      <div class="mt-8 flex flex-col gap-6 text-sm leading-relaxed text-default">
        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            1. Aceptación
          </h2>
          <p class="mt-2">
            Al registrarse y usar VantoraLex aceptas estos términos. Si no estás
            de acuerdo, no uses la Plataforma.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            2. Descripción del servicio
          </h2>
          <p class="mt-2">
            VantoraLex es un software como servicio (SaaS) para la gestión de
            estudios jurídicos: expedientes, plazos fatales, honorarios, historial
            de actuaciones y buzón de notificaciones SINOE/CEJ (registro manual).
            El servicio se presta "tal cual" y puede evolucionar con el tiempo.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            3. Cuenta y responsabilidad
          </h2>
          <p class="mt-2">
            El administrador del estudio es responsable de las credenciales y de
            las acciones de los usuarios que cree. Mantén la contraseña segura y
            notifica cualquier uso no autorizado.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            4. Uso permitido
          </h2>
          <p class="mt-2">
            No está permitido usar la Plataforma para fines ilegales, intentar
            acceder a datos de otros estudios, ni realizar ingeniería inversa o
            ataques a la infraestructura.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            5. Suscripción y pagos
          </h2>
          <p class="mt-2">
            El acceso se rige por el plan contratado. El incumplimiento de pago
            puede suspender el servicio. Los precios pueden cambiar con previo
            aviso.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            6. Propiedad intelectual
          </h2>
          <p class="mt-2">
            La Plataforma y su código son propiedad de VantoraLex. Los datos que
            cargues (expedientes, clientes, etc.) son de tu propiedad.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            7. Limitación de responsabilidad
          </h2>
          <p class="mt-2">
            VantoraLex no se responsabiliza por pérdidas derivadas de vencimiento
            de plazos legales; el control de plazos es responsabilidad del
            estudio. Tampoco garantiza disponibilidad ininterrumpida.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            8. Terminación
          </h2>
          <p class="mt-2">
            Puedes cancelar tu cuenta en cualquier momento. VantoraLex puede
            suspender cuentas que incumplan estos términos.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            9. Ley aplicable
          </h2>
          <p class="mt-2">
            Estos términos se rigen por las leyes de la República del Perú.
            Cualquier controversia se somete a los tribunales de Lima.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            10. Contacto
          </h2>
          <p class="mt-2">
            Para consultas sobre estos términos, escribe a
            <ULink to="mailto:legal@vantoralex.com" class="text-primary">
              legal@vantoralex.com
            </ULink>.
          </p>
        </section>
      </div>

      <div class="mt-10 flex flex-wrap gap-4 text-sm">
        <NuxtLink to="/privacidad" class="text-primary">
          Ver política de privacidad
        </NuxtLink>
        <NuxtLink to="/contacto" class="text-primary">
          Contacto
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

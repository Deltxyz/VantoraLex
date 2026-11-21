<script setup lang="ts">
definePageMeta({
  layout: false
})

useHead({
  title: 'Política de privacidad — VantoraLex'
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
          <NuxtLink to="/terminos" class="text-muted hover:text-highlighted">
            Términos
          </NuxtLink>
          <NuxtLink to="/contacto" class="text-muted hover:text-highlighted">
            Contacto
          </NuxtLink>
        </nav>
      </div>
    </header>

    <main class="mx-auto max-w-3xl px-4 py-12">
      <h1 class="text-3xl font-bold">
        Política de privacidad
      </h1>
      <p class="mt-2 text-sm text-muted">
        Última actualización: 20 de noviembre de 2026
      </p>

      <div class="mt-8 flex flex-col gap-6 text-sm leading-relaxed text-default">
        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            1. Responsable del tratamiento
          </h2>
          <p class="mt-2">
            VantoraLex (en adelante, "la Plataforma") es responsable del
            tratamiento de los datos personales que recopila a través del servicio
            de gestión para estudios jurídicos. Para consultas sobre privacidad
            puedes escribir a
            <ULink to="mailto:privacidad@vantoralex.com" class="text-primary">
              privacidad@vantoralex.com
            </ULink>.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            2. Datos que recopilamos
          </h2>
          <p class="mt-2">
            Recopilamos los datos necesarios para operar el servicio:
          </p>
          <ul class="mt-2 list-disc pl-6">
            <li>Datos de la cuenta: nombre del estudio, nombres, apellidos, usuario y contraseña (almacenada cifrada).</li>
            <li>Datos de clientes y expedientes: nombres, documentos, teléfonos, correos y la información legal que el estudio registre.</li>
            <li>Datos de uso: registros de auditoría, fechas de acceso y acciones realizadas dentro de la Plataforma.</li>
          </ul>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            3. Finalidad del tratamiento
          </h2>
          <p class="mt-2">
            Los datos se usan exclusivamente para prestar el servicio contratado,
            administrar la cuenta del estudio, generar reportes internos y
            cumplir obligaciones legales. No vendemos ni compartimos datos
            personales con terceros para fines publicitarios.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            4. Almacenamiento y seguridad
          </h2>
          <p class="mt-2">
            La información se almacena en servidores seguros y se transmite
            cifrada (HTTPS). Cada estudio (tenant) está aislado: un estudio no
            puede acceder a los datos de otro. Las contraseñas se guardan con
            hash bcrypt.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            5. Conservación
          </h2>
          <p class="mt-2">
            Conservamos los datos mientras la cuenta del estudio esté activa y
            durante el plazo legal aplicable tras su baja, salvo solicitud de
            eliminación previa.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            6. Derechos del titular
          </h2>
          <p class="mt-2">
            De acuerdo con la Ley N.º 29733 (Ley de Protección de Datos
            Personales del Perú), puedes ejercer tus derechos de acceso,
            rectificación, cancelación y oposición (ARCO) escribiendo a
            <ULink to="mailto:privacidad@vantoralex.com" class="text-primary">
              privacidad@vantoralex.com
            </ULink>.
          </p>
        </section>

        <section>
          <h2 class="text-lg font-semibold text-highlighted">
            7. Cambios a esta política
          </h2>
          <p class="mt-2">
            Podemos actualizar esta política. Te notificaremos de cambios
            relevantes a través de la Plataforma o por correo.
          </p>
        </section>
      </div>

      <div class="mt-10 flex flex-wrap gap-4 text-sm">
        <NuxtLink to="/terminos" class="text-primary">
          Ver términos y condiciones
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

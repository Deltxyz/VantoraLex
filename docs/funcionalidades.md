No modifiqué código. Este es el estado real del producto y lo que falta para poder venderlo.

## P0 — Bloqueantes de lanzamiento

Sin esto no puedes mostrar el producto a un estudio ni cobrar por él.

1. **Dashboard real (Home)** - Implementado
   Hoy `/` y `/home.vue` son la plantilla del template: gráficos de ventas, correos y clientes inventados, con enlaces a módulos mock. Debe mostrar KPIs reales: plazos vencidos/críticos/próximos, expedientes activos, actuaciones recientes y "mi agenda de hoy".

2. **Limpieza total del UI mock** - Implementado
   - `/customers` e `/inbox` son datos falsos.
   - `/settings` (general, members, notifications, security) no tiene backend; el formulario de contraseña no guarda nada.
   - `UserMenu.vue` muestra "Benjamin Canac", un avatar roto y opciones *Profile* / *Billing* que no hacen nada.
   - Quedan `frontend/server/api/*.ts` y páginas duplicadas (`index.vue` / `home.vue`).
   Un usuario que entra hoy ve pantallas que mienten. Es lo primero que se nota en una demo.

3. **Perfil y contraseña de autoservicio** - Implementado
   Hoy solo el administrador puede cambiar la contraseña de otro. Falta:
   - `GET/PATCH /auth/me` para editar nombres, apellidos y contraseña propia.

4. **Entidad Cliente real** - Implementado
   `expediente.cliente` es texto libre (`VARCHAR`). Consecuencias: duplicados ("Juan Perez" / "Juan Pérez"), sin RUC/DNI, sin contacto, sin historial por cliente, sin estado de cuenta. Se necesita tabla `cliente` con aislamiento por estudio y relación con expedientes.

5. **Recordatorios de plazos** - Implementado (in-app)
   El núcleo del producto es no perder un vencimiento, pero hoy la única alerta es entrar a la app y ver el semáforo. Falta:
   - Notificación por email y/o WhatsApp con anticipación configurable (7, 3, 1 días y el mismo día). *(pendiente)*
   - Resumen diario/semanal al responsable y al administrador. *(implementado: campanita in-app + cron externo)*
   - Vista calendario (mensual/semanal) de vencimientos y audiencias. *(implementado: `/calendario`)*
   - Marcar "avisado" para no duplicar envíos. *(implementado: índice único por usuario, tipo y periodo)*

6. **Endurecimiento de seguridad**  
   - Rate limiting y bloqueo temporal por intentos fallidos (hoy se auditan, pero no se frenan).
   - Política CSRF explícita para la cookie `access_token`.
   - Expiración/renovación de sesión y cierre de sesiones activas.
   - HTTPS, `Secure`, `SameSite` y CORS documentados por entorno.
   - 2FA (TOTP) al menos para administradores.

## P1 — Núcleo legal que aún no existe

7. **Honorarios y pagos** - Implementado (sin SUNAT)
   Cuentas por cobrar por expediente/cliente, pagos parciales, estados (pendiente/parcial/pagado/vencido), comprobantes y reporte de ingresos. Implementado con `honorario` + `pago`, estado calculado y reporte por periodo/método. Si vas a facturar formalmente falta la integración con SUNAT (factura electrónica).

8. **Buzón de notificaciones SINOE/CEJ** - Implementado
   Registro manual (el Poder Judicial no expone API): subir PDF o pegar texto, asociarlo a expediente, y **convertirlo en actuación y/o plazo** con un clic. Implementado con `notificacion_sinoe`, almacenamiento local de PDFs, conversión transaccional y vínculos de trazabilidad. Falta OCR/extracción automática del texto del PDF y almacenamiento S3/MinIO (ver gestión documental).

9. **Gestión documental**  
   Subida de PDFs por expediente (demanda, contestación, resoluciones, anexos), versionado, almacenamiento (S3/MinIO/local), límite por plan, control de acceso por estudio.

10. **Funciones de productividad** - Implementado
    Búsqueda global (expediente, cliente, código, DNI/RUC) en el sidebar con `Ctrl/Cmd + K`; exportación a PDF/Excel de expedientes, clientes, plazos y honorarios; importación CSV de expedientes con validación fila por fila; y plantillas de escritos con variables (`{{cliente}}`, `{{expediente}}`, `{{juzgado}}`, etc.) que se generan con los datos del expediente. La generación descarga texto plano (`.txt`) para pegar en el editor; queda pendiente exportar la plantilla directamente a DOCX/PDF con formato.

11. **Portal del cliente (diferenciador)**  
    Acceso de solo lectura del cliente a su expediente, plazos y documentos. No es obligatorio para lanzar, pero es lo que más se vende frente a un Excel.

## P2 — Operación del SaaS

12. **Superadmin de plataforma**  
    Hoy el `administrador` solo gestiona su estudio. No existe un rol de plataforma para: crear/suspender tenants, ver uso, dar soporte, impersonar con auditoría, gestionar planes.

13. **Planes, trial y cobro** - Implementado (cobro manual, sin pasarela)
    Catálogo de planes (`trial`/`basico`/`profesional`/`estudio`) con precio y límites de usuarios, expedientes y almacenamiento; trial configurable al registrar el estudio; estados `trial`/`activa`/`vencida`/`suspendida`/`cancelada`; bloqueo de escrituras con `402` por impago y aviso en la UI. El operador de plataforma (`PLATFORM_ADMIN_USERNAMES`) gestiona planes, suscripciones y pagos desde `/admin/plataforma`. Falta la pasarela de pago real (Culqi/Niubiz/MercadoPago): hoy el cobro se registra manualmente y el modelo ya separa pago, periodo y estado para conectarla.

14. **Configuración del estudio**  
    Datos del despacho, logo, zona horaria, numeración de expedientes, plantillas de correo, feriados para el cálculo de plazos. La pantalla `/settings` debe ser real y por tenant.

15. **Invitaciones de usuarios por email**  
    Hoy el admin crea el usuario con contraseña manual. Debe invitar, con token, y que el usuario defina su clave.

16. **Permisos funcionales reales (RBAC)**  
    Los roles se comparan por nombre (`administrador`, `abogado`, `asistente`). Los roles personalizados existen pero **no otorgan permisos**. Falta un modelo de permisos por acción (crear/editar/eliminar/ver) y que las rutas y la UI lo respeten.

## P3 — Calidad, despliegue y operación

17. **Pruebas automatizadas**  
    No hay tests. Mínimo: `pytest` para endpoints y aislamiento multi-tenant, y e2e del flujo "crear expediente → plazo → alerta → cumplir".

18. **CI/CD y pre-commit**  
    Lint, typecheck, build y tests en cada PR; pre-commit con ruff/eslint.

19. **Migraciones versionadas**  
    Hoy son scripts SQL manuales en `docs/migrations/`. Hace falta una herramienta (Alembic o similar) y un paso de despliegue reproducible.

20. **Despliegue y operación**  
    Docker/compose, entornos dev/staging/prod, backups automáticos **con restauración probada**, monitoreo y alertas (uptime, errores 5xx, latencia), Sentry/logs centralizados.

21. **Soporte y observabilidad de negocio**  
    Métricas de uso por tenant, embudo de registro, y un canal de soporte dentro de la app.

## P4 — Cumplimiento legal (Perú)

22. **Ley 29733 de Protección de Datos Personales**  
    Política de privacidad, consentimiento, finalidad del tratamiento, retención, exportación y eliminación de datos del titular, contrato de encargado de tratamiento, cifrado en reposo y registro de actividades de tratamiento.

23. **Documentos legales del SaaS**  
    Términos de servicio, política de cookies, acuerdo de nivel de servicio y condiciones de facturación.

---

## Orden de ataque sugerido

| Sprint | Contenido |
|---|---|
| 1 | Dashboard real + borrar todo el UI mock + perfil/cambio de contraseña + recuperación por email |
| 2 | Clientes como entidad + recordatorios de plazos (email) + calendario |
| 3 | Honorarios/pagos + buzón SINOE + documentos |
| 4 | Superadmin + planes/trial + configuración real del estudio |
| 5 | Seguridad (rate limit, 2FA, CSRF) + tests + CI + Docker + backups |
| 6 | RBAC funcional + cumplimiento Ley 29733 + portal del cliente |

Si tuviera que reducir a lo mínimo vendible: **dashboard real, clientes, recordatorios de plazos y honorarios**. El resto puede esperar a los primeros clientes, salvo seguridad y backups, que no son negociables desde el día uno.
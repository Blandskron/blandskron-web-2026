# Seguridad y permisos

## Manejo de datos y secretos

El contacto procesa nombre, correo y mensaje, los guarda en SQLite y usa SMTP para el acuse y la notificación interna. Durante pruebas y diagnósticos, usa datos sintéticos y correo simulado. Mantén bases, respaldos, credenciales y configuración local fuera de los artefactos públicos.

Para staging o producción, valida el arranque y las cabeceras con la configuración prevista, con debug desactivado y el host y los secretos definidos para ese entorno. Django desactiva debug por defecto y exige una clave explícita al arrancar con debug desactivado. [Configuración efectiva](RUNBOOK.md#configuración-y-variables-de-entorno) · [Middleware CSP](../../blandskron/blandskron/security.py)

Antes del lanzamiento, verifica la política CSP efectiva y qué datos reciben las integraciones de analítica. Quedan por confirmar consentimiento y retención de analítica, retención y borrado de mensajes, controles del panel y política de copias.

## Permisos para agentes

### Permitido sin aprobación adicional

- Leer el código, templates, migraciones y documentación del repositorio.
- Modificar documentación y código dentro del alcance explícito de la tarea.
- Ejecutar validaciones locales no destructivas como `python manage.py check`.
- Crear archivos de trabajo ignorados, siempre que no contengan secretos.

### Protegido o sensible

- `.env`, bases SQLite (`db.sqlite3`), logs y cualquier exportación de datos.
- `blandskron/*/migrations/`, `Dockerfile`, `docker-compose.yml`, `docker-entrypoint.sh` y configuración de despliegue cuando el cambio no sea parte de la tarea.
- Secretos SMTP, claves Django, credenciales de superusuario y datos enviados por usuarios.

### Requiere aprobación humana

Desplegar, publicar imágenes, cambiar infraestructura o volúmenes, eliminar migraciones o documentos históricos, modificar licencias, rotar secretos o ejecutar operaciones destructivas sobre datos.

### Prohibido

Cometer secretos, imprimir valores de `.env`, borrar pruebas para hacer pasar una validación o afirmar que un servicio externo fue probado sin evidencia.

Si falta contexto crítico, marca `> Pendiente de confirmar: ...` y pide ayuda antes de ampliar el alcance.

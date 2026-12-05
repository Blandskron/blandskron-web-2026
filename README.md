# Blandskron

Sitio y portafolio de Bastián Landskron. El monolito Django reúne la portada y el formulario de contacto en `landing`, y artículos y etiquetas en `blog`. Docker usa Python 3.13 y las dependencias fijadas por el repositorio. [Dependencias](blandskron/requirements.txt) · [Arquitectura](docs/architecture/ADR-001-monolito-django.md)

## Empezar

El runbook contiene los pasos para ejecutar Django localmente o con Docker Compose. La configuración se prepara con valores propios del entorno. [Runbook](docs/agent/RUNBOOK.md) · [Configuración](docs/agent/CONFIG.md)

## Documentación

| Documento | Cuándo consultarlo |
| --- | --- |
| [Blandskron 2027](docs/BLANDSKRON-2027.md) | Definición final, Design System, pantalla de entrada y roadmap por ciclos. |
| [Plataforma editorial 2027](docs/BLANDSKRON-2027-EDITORIAL.md) | Auditoría, arquitectura propuesta y roadmap para edición privada, API y MCP. |
| [Contrato de borradores de staging](docs/editorial/CICLO-1-CONTRATO-BORRADORES.md) | Permisos del agente, OpenAPI, esquema JSON y pruebas de aceptación del piloto. |
| [Datos y contratos](docs/agent/DATA_SCHEMA.md) | Rutas existentes, modelos y comportamiento del contacto y el blog. |
| [Pruebas](docs/agent/TESTS.md) | Comprobaciones de Django y validaciones por tipo de cambio. |
| [Seguridad](docs/agent/SECURITY.md) | Secretos, datos personales e integraciones. |
| [Instrucciones para agentes](AGENTS.md) | Lectura previa, permisos y criterios de cierre. |

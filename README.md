# Blandskron

Sitio y portafolio de Bastián Landskron. El monolito Django reúne la portada y el formulario de contacto en `landing`, y artículos y etiquetas en `blog`. Docker usa Python 3.13 y las dependencias fijadas por el repositorio. [Dependencias](blandskron/requirements.txt) · [Datos y estructura](docs/agent/DATA_SCHEMA.md)

## Empezar

El runbook contiene los pasos y variables de entorno para ejecutar Django localmente o con Docker Compose. La configuración se prepara con valores propios del entorno. [Runbook y configuración](docs/agent/RUNBOOK.md)

## Documentación

| Documento | Cuándo consultarlo |
| --- | --- |
| [Roadmap](docs/ROADMAP.md) | Mejoras pendientes, en curso y terminadas de la versión publicada. |
| [Runbook](docs/agent/RUNBOOK.md) | Configuración, ejecución local y con Docker, credenciales, panel editorial, agenda y recuperación. |
| [Sistema de diseño](.agents/skills/blandskron-design-system/SKILL.md) | Tokens, contratos de componentes y verificación visual. |
| [Datos y contratos](docs/agent/DATA_SCHEMA.md) | Rutas existentes, modelos, templates y comportamiento del contacto y el blog. |
| [Pruebas](docs/agent/TESTS.md) | Suite de Django, cobertura por módulo y validaciones por tipo de cambio. |
| [Seguridad y permisos](docs/agent/SECURITY.md) | Secretos, datos personales, integraciones y límites de intervención para agentes. |
| [Instrucciones para agentes](AGENTS.md) | Lectura previa, permisos y criterios de cierre. |

"""Public portfolio content maintained alongside its source references."""

from dataclasses import dataclass


STUDIES = ("Licenciatura en Física", "Máster en Inteligencia Artificial")


@dataclass(frozen=True)
class Project:
    slug: str
    title: str
    category: str
    description: str
    scope: str
    technologies: tuple[str, ...]
    status: str
    repository: str
    documentation: str
    showcase: str = ""
    showcase_label: str = "Ver presentación"
    image_alt: str = ""
    detail_points: tuple[str, ...] = ()


AGNARA = Project(
    "agnara", "Agnara", "Framework Python",
    "Construyo un framework para que aplicaciones y agentes utilicen las mismas capacidades sin acoplar el dominio al transporte.",
    "El núcleo define capacidades, contratos y políticas de ejecución. PyPI publica la versión 1.0.4. HTTP y MCP se distribuyen como adaptadores separados.",
    ("Python 3.14+", "ASGI", "MCP"), "Publicado · 1.0.4",
    "https://github.com/Blandskron/agnara",
    "https://github.com/Blandskron/agnara/blob/main/ARCHITECTURE.md",
    "https://pypi.org/project/agnara/1.0.4/", "Ver en PyPI",
    image_alt="Diagrama de Agnara con una capacidad compartida por los adaptadores HTTP y MCP",
    detail_points=(
        "La aplicación registra cada operación como una capacidad con un contrato de entrada.",
        "El núcleo recibe una invocación, prepara su ejecución, aplica las políticas y devuelve un resultado con un formato común.",
        "Los adaptadores traducen las solicitudes de HTTP o MCP a ese contrato. Una aplicación web y una herramienta para agentes pueden usar la misma lógica de dominio.",
    ),
)

KRON_PROJECTS = (
    Project(
        "krondocs", "KronDocs", "Inteligencia documental",
        "Construyo una plataforma para buscar en documentos y usar sus fuentes en respuestas asistidas por IA.",
        "La verificación de la entrega usa datos de prueba y documenta ingesta, búsqueda híbrida, consultas con referencias y exportación. El enlace público muestra una demostración grabada.",
        ("React", "TypeScript", "Django", "PostgreSQL"), "Demo documentada",
        "https://github.com/Blandskron/KronDocs",
        "https://github.com/Blandskron/KronDocs/blob/main/docs/release/README.md",
        "https://blandskron.github.io/KronDocs/#video-demo", "Ver demostración grabada",
        image_alt="Interfaz de consulta documental de KronDocs",
        detail_points=(
            "La demostración comienza con la carga de documentos, el reconocimiento de texto cuando corresponde y su indexación.",
            "La búsqueda recupera pasajes relevantes y la vista de consulta muestra referencias para revisar las fuentes.",
            "La verificación incluye lectura de PDF y exportación con un conjunto de prueba sin datos personales.",
        ),
    ),
    Project(
        "kronflow", "KronFlow", "CRM y automatización",
        "Desarrollo un CRM para organizar conversaciones, contactos y oportunidades, con asistencia de IA supervisada.",
        "El candidato Community 1.0 documenta una bandeja de WhatsApp, el seguimiento de oportunidades y la aprobación humana. El informe de preparación mantiene comprobaciones externas pendientes antes de producción.",
        ("Angular", "Django", "FastAPI", "PostgreSQL"), "Candidato Community",
        "https://github.com/Blandskron/KronFlow",
        "https://github.com/Blandskron/KronFlow/blob/main/RELEASE_READINESS.md",
        "https://blandskron.github.io/KronFlow/",
        image_alt="Tablero de oportunidades comerciales de KronFlow",
        detail_points=(
            "La bandeja reúne las conversaciones de WhatsApp y las relaciona con los contactos del CRM.",
            "El tablero organiza las oportunidades por etapa para que el equipo pueda identificar qué seguimientos tiene pendientes.",
            "La asistencia de IA prepara propuestas con contexto de la empresa para revisión y aprobación humana.",
        ),
    ),
    Project(
        "kronshield", "KronShield", "Ciberseguridad defensiva",
        "Construyo herramientas para documentar autorizaciones, alcance y evidencias en revisiones defensivas.",
        "El piloto local se centra en gobernanza y revisión de evidencias. El acta documenta pruebas offline y mantiene pendientes aprobaciones y un ensayo operativo de respaldo antes de producción.",
        ("PostgreSQL", "Docker Compose"), "Piloto local",
        "https://github.com/Blandskron/KronShield",
        "https://github.com/Blandskron/KronShield/blob/main/docs/audit/RELEASE_READINESS.md",
        "https://blandskron.github.io/KronShield/",
        image_alt="Panel de KronShield con el resumen del espacio de trabajo",
        detail_points=(
            "El trabajo comienza con la autorización y la definición del alcance de la revisión defensiva.",
            "El piloto reúne la documentación de la revisión y las evidencias para examinarlas en el mismo espacio de trabajo.",
            "La ficha de preparación distingue las verificaciones internas de las aprobaciones pendientes antes de publicar.",
        ),
    ),
    Project(
        "kronlearn", "KronLearn", "Aprendizaje adaptativo",
        "Exploro cómo adaptar rutas de aprendizaje y evaluaciones con asistencia de inteligencia artificial.",
        "El repositorio contiene una aplicación web y servicios en desarrollo. Su documentación describe el alcance previsto para rutas, evaluaciones y seguimiento.",
        ("Angular", "PostgreSQL", "Docker Compose"), "En desarrollo",
        "https://github.com/Blandskron/KronLearn",
        "https://github.com/Blandskron/KronLearn#readme",
        image_alt="Ilustración de KronLearn sobre rutas de aprendizaje adaptativo",
        detail_points=(
            "La propuesta parte del objetivo del estudiante para organizar una ruta de aprendizaje sobre el tema elegido.",
            "El diseño separa la elaboración del currículo, la práctica y la evaluación para ajustar cada etapa a partir del progreso.",
            "La ilustración muestra el concepto de aprendizaje adaptativo y el repositorio documenta los módulos en desarrollo.",
        ),
    ),
    Project(
        "kronplan", "KronPlan", "Estimación ágil",
        "Construyo un espacio de estimación colaborativa con sesiones en tiempo real y revelado de votos por facilitación.",
        "El historial registra 1.0.1 como actualización de mantenimiento y distingue cambios sin publicar. La presentación enlaza una demostración grabada del recorrido de estimación.",
        ("Django", "Channels", "Redis"), "Historial · 1.0.1",
        "https://github.com/Blandskron/KronPlan",
        "https://github.com/Blandskron/KronPlan/blob/main/CHANGELOG.md",
        "https://blandskron.github.io/KronPlan/#video", "Ver demostración grabada",
        image_alt="Sala de estimación de KronPlan con la mesa de votación y la baraja",
        detail_points=(
            "Una persona facilitadora crea la sala y comparte un enlace para que el equipo participe como invitado.",
            "El grupo vota cada ítem y observa el avance de la ronda. Los valores individuales permanecen ocultos hasta el revelado sincronizado.",
            "Tras discutir la distribución, la persona facilitadora guarda la estimación final y abre el siguiente ítem.",
        ),
    ),
    Project(
        "kronforge", "KronForge", "Herramientas para agentes",
        "Mantengo una biblioteca abierta de protocolos, prompts y habilidades para ingeniería asistida por agentes.",
        "El catálogo 3.5.0 agrupa recursos reutilizables. La documentación identifica el prototipo de gestión de paquetes como una vista previa.",
        ("Markdown", "JSON Schema", "Node.js"), "Catálogo · 3.5.0",
        "https://github.com/Blandskron/KronForge",
        "https://github.com/Blandskron/KronForge/blob/main/library/README.md",
        "https://blandskron.github.io/KronForge/", "Explorar el portal",
        image_alt="Biblioteca de KronForge con el filtro de protocolos activo",
        detail_points=(
            "El catálogo se organiza por dominios de ingeniería. Cada dominio reúne protocolos, guías, plantillas y otros recursos.",
            "La documentación de cada recurso indica cómo incorporarlo a un flujo de trabajo y dónde consultar sus referencias.",
            "El catálogo versionado y su esquema JSON permiten identificar dominios, recursos y rutas de aprendizaje.",
        ),
    ),
)

PROJECTS = {project.slug: project for project in (AGNARA, *KRON_PROJECTS)}

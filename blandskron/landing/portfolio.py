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


AGNARA = Project(
    "agnara", "Agnara", "Framework Python",
    "Construyo un framework para que aplicaciones y agentes utilicen las mismas capacidades sin acoplar el dominio al transporte.",
    "El núcleo define capacidades, contratos y políticas de ejecución. HTTP y MCP se exponen mediante adaptadores separados. El historial de la versión publicada identifica el alcance de cada paquete.",
    ("Python 3.14+", "ASGI", "MCP"), "Publicado · 1.0.4",
    "https://github.com/Blandskron/agnara",
    "https://github.com/Blandskron/agnara/blob/main/ARCHITECTURE.md",
    "https://pypi.org/project/agnara/1.0.4/", "Ver en PyPI",
    image_alt="Diagrama de Agnara con una capacidad compartida por los adaptadores HTTP y MCP",
)

KRON_PROJECTS = (
    Project(
        "krondocs", "KronDocs", "Inteligencia documental",
        "Construyo una plataforma para buscar en documentos y usar sus fuentes en respuestas asistidas por IA.",
        "La demostración documenta ingesta, búsqueda híbrida, consultas con referencias y exportación de respuestas.",
        ("React", "TypeScript", "Django", "PostgreSQL"), "Demo documentada",
        "https://github.com/Blandskron/KronDocs",
        "https://github.com/Blandskron/KronDocs/blob/main/docs/release/README.md",
        "https://blandskron.github.io/KronDocs/#video-demo", "Ver demostración grabada",
        image_alt="Interfaz de consulta documental de KronDocs",
    ),
    Project(
        "kronflow", "KronFlow", "CRM y automatización",
        "Desarrollo un CRM para organizar conversaciones, contactos y oportunidades, con asistencia de IA supervisada.",
        "La documentación del candidato Community describe una bandeja de WhatsApp, el seguimiento de oportunidades y controles de aprobación humana.",
        ("Angular", "Django", "FastAPI", "PostgreSQL"), "Candidato Community",
        "https://github.com/Blandskron/KronFlow",
        "https://github.com/Blandskron/KronFlow/blob/main/RELEASE_READINESS.md",
        "https://blandskron.github.io/KronFlow/",
        image_alt="Tablero de oportunidades comerciales de KronFlow",
    ),
    Project(
        "kronshield", "KronShield", "Ciberseguridad defensiva",
        "Construyo herramientas para documentar autorizaciones, alcance y evidencias en revisiones defensivas.",
        "El piloto funciona offline y centra su alcance en gobernanza y revisión de evidencias.",
        ("PostgreSQL", "Docker Compose"), "Piloto local",
        "https://github.com/Blandskron/KronShield",
        "https://github.com/Blandskron/KronShield/blob/main/docs/audit/RELEASE_READINESS.md",
        "https://blandskron.github.io/KronShield/",
        image_alt="Panel de KronShield con el resumen del espacio de trabajo",
    ),
    Project(
        "kronlearn", "KronLearn", "Aprendizaje adaptativo",
        "Exploro cómo adaptar rutas de aprendizaje y evaluaciones con asistencia de inteligencia artificial.",
        "El repositorio contiene una aplicación web y servicios en desarrollo. Su documentación describe el alcance previsto para rutas, evaluaciones y seguimiento.",
        ("Angular", "PostgreSQL", "Docker Compose"), "En desarrollo",
        "https://github.com/Blandskron/KronLearn",
        "https://github.com/Blandskron/KronLearn#readme",
        image_alt="Ilustración de KronLearn sobre rutas de aprendizaje adaptativo",
    ),
    Project(
        "kronplan", "KronPlan", "Estimación ágil",
        "Construyo un espacio de estimación colaborativa con sesiones en tiempo real y revelado de votos por facilitación.",
        "El historial registra una versión de mantenimiento. La presentación visual y el video muestran el recorrido del proyecto.",
        ("Django", "Channels", "Redis"), "Mantenimiento · 1.0.1",
        "https://github.com/Blandskron/KronPlan",
        "https://github.com/Blandskron/KronPlan/blob/main/CHANGELOG.md",
        "https://blandskron.github.io/KronPlan/#video", "Ver demostración grabada",
        image_alt="Sala de estimación de KronPlan con la mesa de votación y la baraja",
    ),
    Project(
        "kronforge", "KronForge", "Herramientas para agentes",
        "Mantengo una biblioteca abierta de protocolos, prompts y habilidades para ingeniería asistida por agentes.",
        "El catálogo agrupa activos reutilizables y la documentación identifica las herramientas que están en vista previa.",
        ("Markdown", "JSON Schema", "Node.js"), "Catálogo · 3.5.0",
        "https://github.com/Blandskron/KronForge",
        "https://github.com/Blandskron/KronForge/blob/main/library/README.md",
        "https://blandskron.github.io/KronForge/", "Explorar el portal",
        image_alt="Biblioteca de KronForge con el filtro de protocolos activo",
    ),
)

PROJECTS = {project.slug: project for project in (AGNARA, *KRON_PROJECTS)}

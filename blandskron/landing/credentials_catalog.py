"""Catalog definitions for public certificate previews in static/certificados/."""

from dataclasses import dataclass
from datetime import date

from .models import Credential

PLATZI_PROFILE_URL = "https://platzi.com/p/Blandskron/"
LINKEDIN_PROFILE_URL = "https://www.linkedin.com/in/blandskron/"

ISSUER_PROFILE_URLS = {
    "Platzi": PLATZI_PROFILE_URL,
}


@dataclass(frozen=True)
class CredentialSpec:
    """Declarative definition for one public credential card."""

    name: str
    issuer: str
    category: str
    issued_on: date
    preview_filename: str
    expires_on: date | None = None
    certificate_url: str = ""
    featured: bool = False

    def verification_target(self) -> tuple[str, str]:
        """Return (verification_url, verification_kind) using issuer rules."""
        if self.certificate_url:
            return self.certificate_url, Credential.Verification.CERTIFICATE
        profile_url = ISSUER_PROFILE_URLS.get(self.issuer)
        if profile_url:
            return profile_url, Credential.Verification.ISSUER_PROFILE
        return LINKEDIN_PROFILE_URL, Credential.Verification.LINKEDIN


def _platzi(name: str, issued_on: date, preview_filename: str, category: str = Credential.Category.FORMATION) -> CredentialSpec:
    """Shortcut for Platzi credentials, validated through the public Platzi profile."""
    return CredentialSpec(name=name, issuer="Platzi", category=category, issued_on=issued_on, preview_filename=preview_filename)


CREDENTIALS_CATALOG: tuple[CredentialSpec, ...] = (
    # CertiProf (9) — sin perfil público registrado, validación provisional vía LinkedIn.
    CredentialSpec(
        name="Artificial Intelligence Professional Certificate (CAIPC)",
        issuer="CertiProf",
        category=Credential.Category.CERTIFICATION,
        issued_on=date(2025, 1, 14),
        expires_on=date(2028, 1, 14),
        preview_filename="certiprof-artificial-intelligence.webp",
        featured=True,
    ),
    CredentialSpec(
        name="Generative AI Professional Certification (GAIPC)",
        issuer="CertiProf",
        category=Credential.Category.CERTIFICATION,
        issued_on=date(2024, 12, 27),
        expires_on=date(2027, 12, 27),
        preview_filename="certiprof-generative-ai.webp",
    ),
    CredentialSpec(
        name="Prompt Engineering Foundation Professional Certification (CPEFPC)",
        issuer="CertiProf",
        category=Credential.Category.CERTIFICATION,
        issued_on=date(2024, 12, 12),
        expires_on=date(2027, 12, 12),
        preview_filename="certiprof-prompt-engineering-foundation.webp",
    ),
    CredentialSpec(
        name="Scrum Developer Professional Certification (SDPC)",
        issuer="CertiProf",
        category=Credential.Category.CERTIFICATION,
        issued_on=date(2024, 12, 10),
        preview_filename="certiprof-scrum-developer.webp",
    ),
    CredentialSpec(
        name="Scrum Master Professional Certificate (SMPC)",
        issuer="CertiProf",
        category=Credential.Category.CERTIFICATION,
        issued_on=date(2025, 1, 11),
        expires_on=date(2028, 1, 11),
        preview_filename="certiprof-scrum-master.webp",
    ),
    CredentialSpec(
        name="AgentOps Professional Certification (AOPC)",
        issuer="CertiProf",
        category=Credential.Category.CERTIFICATION,
        issued_on=date(2026, 12, 5),
        preview_filename="certiprof-agentops.webp",
    ),
    CredentialSpec(
        name="AI Governance Professional Certification (AIGPC)",
        issuer="CertiProf",
        category=Credential.Category.CERTIFICATION,
        issued_on=date(2026, 12, 4),
        expires_on=date(2029, 12, 4),
        preview_filename="certiprof-ai-governance.webp",
    ),
    CredentialSpec(
        name="AI Sales Professional Certification (AISPC)",
        issuer="CertiProf",
        category=Credential.Category.CERTIFICATION,
        issued_on=date(2026, 12, 4),
        expires_on=date(2029, 12, 4),
        preview_filename="certiprof-ai-sales.webp",
    ),
    CredentialSpec(
        name="Scrum Advanced Professional Certification (SAPC)",
        issuer="CertiProf",
        category=Credential.Category.CERTIFICATION,
        issued_on=date(2025, 1, 15),
        expires_on=date(2028, 1, 16),
        preview_filename="certiprof-scrum-advanced.webp",
    ),
    # Coursera (13) — enlace oficial individual impreso en cada certificado.
    CredentialSpec(
        name="AI, Empathy & Ethics (UC Santa Cruz)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2026, 2, 11),
        preview_filename="coursera-ai-empathy-ethics.webp",
        certificate_url="https://coursera.org/verify/YPF1VV8ERY0Y",
    ),
    CredentialSpec(
        name="Build AI Apps with ChatGPT, Dall-E, and GPT-4 (Scrimba)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 9, 28),
        preview_filename="coursera-build-ai-apps.webp",
        certificate_url="https://coursera.org/verify/V83BSM8LXTA1",
    ),
    CredentialSpec(
        name="¿Cómo persuadir? Jugando con palabras, imágenes y números (UAB)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 12, 9),
        preview_filename="coursera-como-persuadir.webp",
        certificate_url="https://coursera.org/verify/NQYC49C3OF98",
    ),
    CredentialSpec(
        name="Costos para los Negocios (Universidad de Chile)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 9, 28),
        preview_filename="coursera-costos-para-negocios.webp",
        certificate_url="https://coursera.org/verify/I6ZZYR5V6OVL",
    ),
    CredentialSpec(
        name="Diseño y Creación de un Emprendimiento Social (UC Chile)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 9, 27),
        preview_filename="coursera-diseno-creacion-emprendimiento-social.webp",
        certificate_url="https://coursera.org/verify/B1CZ98KFXMAV",
    ),
    CredentialSpec(
        name="Emprendiendo en STEM (Universidad Austral · IAE)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 9, 21),
        preview_filename="coursera-emprendiendo-en-stem.webp",
        certificate_url="https://coursera.org/verify/1AOX8LW6WLCB",
    ),
    CredentialSpec(
        name="Inicio y planificación de proyectos (UC Irvine)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 9, 18),
        preview_filename="coursera-inicio-planificacion-de-proyectos.webp",
        certificate_url="https://coursera.org/verify/947EXJOFSINV",
    ),
    CredentialSpec(
        name="Introducción a la Minería de Datos (UC Chile)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2026, 2, 10),
        preview_filename="coursera-introduccion-mineria-de-datos.webp",
        certificate_url="https://coursera.org/verify/98YWITZ0N604",
    ),
    CredentialSpec(
        name="Introduction to Generative AI (Google Cloud)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 9, 19),
        preview_filename="coursera-introduction-generative-ai.webp",
        certificate_url="https://coursera.org/verify/CDVUAW0MZXSA",
    ),
    CredentialSpec(
        name="Liderazgo Instruccional: Perspectiva Global y Prácticas Locales (UC Chile)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 10, 3),
        preview_filename="coursera-liderazgo-instruccional.webp",
        certificate_url="https://coursera.org/verify/JHCWMBUL5KG7",
    ),
    CredentialSpec(
        name="Marco web Django (Meta)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2024, 7, 16),
        preview_filename="coursera-marco-web-django.webp",
        certificate_url="https://coursera.org/verify/Q2SCAL2XLLQW",
        featured=True,
    ),
    CredentialSpec(
        name="Pensamiento sistémico (UNAM)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 12, 8),
        preview_filename="coursera-pensamiento-sistemico.webp",
        certificate_url="https://coursera.org/verify/0FAV6AI4WQE1",
    ),
    CredentialSpec(
        name="Introduction to User Experience Design (Georgia Tech)",
        issuer="Coursera",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 11, 1),
        preview_filename="coursera-user-experience-desing.webp",
        certificate_url="https://coursera.org/verify/ZXGNMIGW2JQR",
    ),
    # Platzi (29) — enlace de validación al perfil público de Platzi.
    CredentialSpec(
        name="AI Aplicada a Flujos de Trabajo",
        issuer="Platzi",
        category=Credential.Category.FORMATION,
        issued_on=date(2026, 7, 5),
        preview_filename="platzi-ai-aplicada-flujos-de-trabajo.webp",
        featured=True,
    ),
    CredentialSpec(
        name="Adopción Profesional de AI Generativa",
        issuer="Platzi",
        category=Credential.Category.FORMATION,
        issued_on=date(2026, 6, 22),
        preview_filename="platzi-ai-generativa.webp",
    ),
    CredentialSpec(
        name="Reto de AI Academy",
        issuer="Platzi",
        category=Credential.Category.FORMATION,
        issued_on=date(2026, 6, 19),
        preview_filename="platzi-ai-academy.webp",
    ),
    CredentialSpec(
        name="Ruta de Análisis y Visualización de Datos",
        issuer="Platzi",
        category=Credential.Category.FORMATION,
        issued_on=date(2025, 7, 5),
        preview_filename="platzi-analisis-visualizacion-de-datos.webp",
    ),
    CredentialSpec(
        name="Advanced English C1 (Platzi English Academy)",
        issuer="Platzi",
        category=Credential.Category.ACCREDITATION,
        issued_on=date(2024, 7, 5),
        preview_filename="platzi-c1.webp",
    ),
    CredentialSpec(
        name="Inteligencia Artificial para Empresas",
        issuer="Platzi",
        category=Credential.Category.FORMATION,
        issued_on=date(2023, 8, 10),
        preview_filename="platzi-inteligencia-artificial-para-empresas.webp",
    ),
    _platzi("Data Analyst", date(2026, 7, 16), "platzi-data-analyst.webp"),
    _platzi("Azure AZ-900", date(2026, 7, 10), "platzi-azure-az900.webp"),
    _platzi("Creación de Agentes y Automatizaciones No-Code", date(2026, 7, 5), "platzi-creacion-agentes-automatizaciones-no-code.webp"),
    _platzi("Ruta de Arquitectura de Información y Usabilidad", date(2025, 11, 9), "platzi-arquitectura-informacion-usabilidad.webp"),
    _platzi(
        "English for Specific Purposes (Platzi English Academy)", date(2025, 10, 17),
        "platzi-specific-purposes.webp", Credential.Category.ACCREDITATION,
    ),
    _platzi("Ruta de Comunicación Avanzada y Oratoria", date(2025, 7, 21), "platzi-comunicacion-avanzada-oratoria.webp"),
    _platzi("Ciberseguridad en el Trabajo", date(2025, 1, 31), "platzi-ciberseguridad-trabajo.webp"),
    _platzi("Ruta de Audiocursos de Blockchain y Web3", date(2025, 1, 30), "platzi-blockchain-audiocursos.webp"),
    _platzi("Escuela de Programación y Desarrollo de Software", date(2025, 1, 30), "platzi-ruta-software.webp"),
    _platzi("Análisis de Datos con Python", date(2025, 1, 29), "platzi-data-analyst-python.webp"),
    _platzi("Ciberseguridad para Gerentes y Directivos Técnicos", date(2025, 1, 24), "platzi-ciberseguridad-empresas.webp"),
    _platzi("Ciberseguridad Personal", date(2025, 1, 24), "platzi-ciberseguridad-personal.webp"),
    _platzi("AWS Cloud Practitioner", date(2024, 12, 20), "platzi-aws-cloud-practitioner.webp"),
    _platzi("Frontend con React.js", date(2024, 11, 3), "platzi-web-react.webp"),
    _platzi("Ruta de Gestión del Tiempo", date(2024, 9, 1), "platzi-tiempo.webp"),
    _platzi("Ruta de Comunicación para Líderes", date(2024, 8, 21), "platzi-comunicacion-liderazgo.webp"),
    _platzi("Escuela de Data Science e Inteligencia Artificial", date(2024, 6, 18), "platzi-datos-ai.webp"),
    _platzi("Ruta de Desarrollo Backend con Python y Django", date(2024, 3, 29), "platzi-backend-python.webp"),
    _platzi(
        "Basic English A2 (Platzi English Academy)", date(2023, 10, 4),
        "platzi-a2.webp", Credential.Category.ACCREDITATION,
    ),
    _platzi("Desarrollo de Aplicaciones de AI con LLMs", date(2023, 10, 5), "platzi-datos-llm.webp"),
    _platzi("Entorno de Trabajo para Data e IA", date(2023, 9, 24), "platzi-datos-fundamentos-tecnicos.webp"),
    _platzi("Herramientas de IA para Programadores", date(2023, 9, 24), "platzi-datos-ia-devs.webp"),
    _platzi(
        "Basic English A1 (Platzi English Academy)", date(2023, 7, 6),
        "platzi-a1.webp", Credential.Category.ACCREDITATION,
    ),
)

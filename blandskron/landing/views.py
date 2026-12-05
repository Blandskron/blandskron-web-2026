"""Vistas públicas de la landing y páginas legales."""

import logging
import smtplib
from xml.etree.ElementTree import Element, SubElement, tostring

from django.conf import settings
from django.contrib import messages
from django.core.mail import EmailMultiAlternatives
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse

from blandskron.seo import SITE_URL, structured_data
from blog.models import Post

from .forms import ContactForm
from .portfolio import AGNARA, KRON_PROJECTS, PROJECTS, STUDIES
from .services import save_contact_message

logger = logging.getLogger(__name__)

PERSON = {
    "@type": "Person",
    "@id": f"{SITE_URL}/#bastian-landskron",
    "name": "Bastián Landskron",
    "jobTitle": "Software Engineer",
    "url": f"{SITE_URL}/",
    "sameAs": ["https://github.com/Blandskron", "https://www.linkedin.com/in/blandskron/"],
}


def _send_contact_emails(*, name: str, email: str, message_text: str) -> None:
    """Send the acknowledgement email and internal contact notification."""
    context = {"name": name, "message": message_text}
    html_body = render_to_string("landing/emails/contact_ack.html", context)
    text_body = render_to_string("landing/emails/contact_ack.txt", context)

    user_message = EmailMultiAlternatives(
        subject=f"{settings.EMAIL_SUBJECT_PREFIX}Recibí tu mensaje",
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[email],
        reply_to=[settings.CONTACT_NOTIFY_EMAIL],
    )
    user_message.attach_alternative(html_body, "text/html")
    user_message.send(fail_silently=False)

    owner_body = render_to_string("landing/emails/contact_notify.txt", {
        "name": name,
        "email": email,
        "message": message_text,
    })
    owner_message = EmailMultiAlternatives(
        subject=f"{settings.EMAIL_SUBJECT_PREFIX}Nuevo contacto: {name}",
        body=owner_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[settings.CONTACT_NOTIFY_EMAIL],
        reply_to=[email],
    )
    owner_message.send(fail_silently=False)


def home(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Revisa el formulario: faltan datos o hay errores.")
            return redirect("landing:home")

        name = (form.cleaned_data.get("name") or "").strip()
        email = (form.cleaned_data.get("email") or "").strip()
        message_text = (form.cleaned_data.get("message") or "").strip()

        if form.cleaned_data.get("website"):
            messages.error(request, "No fue posible procesar el formulario.")
            return redirect("landing:home")

        contact_message = save_contact_message(
            name=name,
            email=email,
            message=message_text,
        )

        try:
            _send_contact_emails(name=name, email=email, message_text=message_text)
            messages.success(request, "Gracias por tu mensaje. Te responderé por correo.")
        except (OSError, RuntimeError, smtplib.SMTPException):
            logger.exception(
                "ERROR SMTP enviando correos de contacto (contact_message_id=%s)",
                contact_message.pk,
            )
            messages.warning(
                request,
                "Recibí tu mensaje. El acuse automático no pudo enviarse.",
            )
        return redirect("landing:home")

    return render(request, "landing/index.html", {
        "form": ContactForm(),
        "page_title": "Bastián Landskron | Software Engineering, IA y Open Source",
        "page_description": "Diseño software, integro inteligencia artificial y desarrollo proyectos open source desde Chile.",
        "og_type": "profile",
        "featured_project": AGNARA,
        "kron_projects": KRON_PROJECTS,
        "studies": STUDIES,
        "structured_data": structured_data({
            "@type": "ProfilePage",
            "url": f"{SITE_URL}/",
            "mainEntity": PERSON,
        }),
    })


def project_detail(request, slug):
    project = PROJECTS.get(slug)
    if project is None:
        raise Http404

    return render(request, "landing/project.html", {
        "project": project,
        "page_title": f"{project.title} | Blandskron",
        "page_description": project.description,
        "structured_data": structured_data({
            "@type": "SoftwareSourceCode",
            "name": project.title,
            "description": project.description,
            "codeRepository": project.repository,
            "author": PERSON,
        }),
    })


def privacy_policy(request):
    return render(request, "landing/legal/privacy.html", {
        "page_title": "Política de privacidad | Blandskron",
        "page_description": "Conoce cómo Blandskron trata los datos enviados mediante su sitio web.",
    })


def terms_and_conditions(request):
    return render(request, "landing/legal/terms.html", {
        "page_title": "Términos y condiciones | Blandskron",
        "page_description": "Términos y condiciones de uso del sitio web de Blandskron.",
    })


def cookies_policy(request):
    return render(request, "landing/legal/cookies.html", {
        "page_title": "Política de cookies | Blandskron",
        "page_description": "Información sobre cookies y tecnologías similares utilizadas por Blandskron.",
    })


def accessibility(request):
    return render(request, "landing/legal/accessibility.html", {
        "page_title": "Accesibilidad | Blandskron",
        "page_description": "Compromiso y canales de contacto sobre accesibilidad del sitio de Blandskron.",
    })


CAPABILITY_PAGES = {
    "desarrollo-de-software": ("Desarrollo de software", "Construyo aplicaciones web, APIs y sistemas mantenibles con contratos claros.", "Django, FastAPI, Python, Node.js y Docker."),
    "inteligencia-artificial": ("Inteligencia artificial", "Integro agentes y recuperación documental con contexto, evaluación y controles.", "RAG, MCP y agentes."),
    "automatizacion": ("Automatización de sistemas", "Conecto procesos y herramientas para reducir tareas repetitivas.", "APIs, flujos de trabajo y eventos."),
    "ciberseguridad": ("Ciberseguridad", "Aplico prácticas de desarrollo seguro y reviso controles defensivos para reducir la exposición.", "Hardening, ciclo de desarrollo seguro y monitoreo."),
    "formacion": ("Formación técnica", "Facilito el aprendizaje mediante talleres, laboratorios y proyectos prácticos.", "Python, arquitectura, DevOps y seguridad."),
    "investigacion": ("Investigación y desarrollo", "Exploro tecnologías emergentes y pongo sus posibilidades a prueba mediante prototipos.", "IA aplicada, código abierto y prototipado."),
}


def capability_page(request, slug):
    capability = CAPABILITY_PAGES.get(slug)
    if capability is None:
        raise Http404
    name, description, technology = capability
    return render(request, "landing/capability.html", {
        "page_title": f"{name} | Blandskron",
        "page_description": description,
        "capability_name": name,
        "capability_description": description,
        "capability_technology": technology,
    })


def maintenance(request):
    return render(request, "errors/503.html", status=503)


def offline(request):
    return render(request, "errors/offline.html")


def error_404(request, exception):
    return render(request, "errors/404.html", status=404)


def error_403(request, exception):
    return render(request, "errors/403.html", status=403)


def error_500(request):
    return render(request, "errors/500.html", status=500)


def sitemap_xml(request):
    paths = [
        "/",
        reverse("blog:blog_list"),
        "/politica-de-privacidad",
        "/terminos-y-condiciones",
        "/politica-de-cookies",
        "/accesibilidad",
    ]
    paths.extend(f"/capacidades/{slug}" for slug in CAPABILITY_PAGES)
    paths.extend(reverse("landing:project_detail", args=[slug]) for slug in PROJECTS)
    root = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for path in paths:
        SubElement(SubElement(root, "url"), "loc").text = f"{SITE_URL}{path}"
    for slug, updated in Post.objects.routable().values_list("slug", "updated_at").iterator():
        entry = SubElement(root, "url")
        SubElement(entry, "loc").text = f"{SITE_URL}{reverse('blog:post_detail', args=[slug])}"
        SubElement(entry, "lastmod").text = updated.isoformat(timespec="seconds")
    body = tostring(root, encoding="utf-8", xml_declaration=True)
    return HttpResponse(body, content_type="application/xml; charset=utf-8")


def humans_txt(request):
    return HttpResponse("Blandskron SpA\nTecnología, software, automatización, IA y ciberseguridad.\nhttps://www.blandskron.com/\n", content_type="text/plain; charset=utf-8")


def security_txt(request):
    return HttpResponse("Contact: mailto:privacy@blandskron.com\nCanonical: https://www.blandskron.com/.well-known/security.txt\n", content_type="text/plain; charset=utf-8")


def robots_txt(request):
    content = f"""User-agent: *
Allow: /
Disallow: {reverse('admin:index')}

Sitemap: https://www.blandskron.com/sitemap.xml
"""
    return HttpResponse(content, content_type="text/plain; charset=utf-8")


def llm_txt(request):
    content = """# Blandskron

> Soy Bastián Landskron. Diseño software, integro inteligencia artificial y desarrollo proyectos de código abierto desde Chile.

## Sitio

- [Inicio](https://www.blandskron.com/)
- [Blog](https://www.blandskron.com/blog/)
- [Agnara](https://www.blandskron.com/proyectos/agnara/)
- [Términos y condiciones](https://www.blandskron.com/terminos-y-condiciones)
- [Política de privacidad](https://www.blandskron.com/politica-de-privacidad)
- [Política de cookies](https://www.blandskron.com/politica-de-cookies)
- [Accesibilidad](https://www.blandskron.com/accesibilidad)

## Contacto

Para consultas sobre servicios o correcciones de contenido: contacto@blandskron.com.
"""
    manifest = request.build_absolute_uri(reverse("editorial_manifest"))
    content += f"""
## Escribir en el blog

- [Guía, plantilla y conexión editorial]({manifest})
- Consulta el contexto con tu clave Bearer para obtener categorías y etiquetas vigentes. Usa MCP o REST para guardar tu borrador y deja la publicación al responsable editorial.
"""
    return HttpResponse(content, content_type="text/plain; charset=utf-8")

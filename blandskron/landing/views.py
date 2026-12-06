"""Vistas públicas de la landing y páginas legales."""

import logging
import smtplib
from urllib.parse import urljoin
from xml.etree.ElementTree import Element, SubElement, tostring

from django.conf import settings
from django.contrib import messages
from django.core.mail import EmailMultiAlternatives
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse, QueryDict
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from blandskron.seo import SITE_URL, structured_data
from blog.models import Post
from blog.public_catalog import MIN_TOPIC_POSTS, TOPIC_TYPES, public_author_profiles, topic_catalog

from .forms import ContactForm
from .models import Credential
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

    today = timezone.localdate()
    return render(request, "landing/index.html", {
        "form": ContactForm(),
        "page_title": "Bastián Landskron | Software Engineering, IA y Open Source",
        "page_description": "Diseño software, integro inteligencia artificial y desarrollo proyectos open source desde Chile.",
        "og_type": "profile",
        "featured_project": AGNARA,
        "kron_projects": KRON_PROJECTS,
        "studies": STUDIES,
        "featured_credentials": Credential.objects.public(today).filter(featured=True)[:3],
        "credential_today": today,
        "structured_data": structured_data({
            "@type": "ProfilePage",
            "url": f"{SITE_URL}/",
            "mainEntity": PERSON,
        }),
    })


def credential_list(request):
    today = timezone.localdate()
    credentials = Credential.objects.public(today)
    issuers = list(credentials.order_by("issuer").values_list("issuer", flat=True).distinct())
    issuer = request.GET.get("emisor", "")
    query = request.GET.get("q", "").strip()[:120]
    category = request.GET.get("categoria", "")
    validity = request.GET.get("vigencia", "")
    validity_filters = {
        "vigente": ("Vigentes", Q(expires_on__gte=today)),
        "vencida": ("Vencidas", Q(expires_on__lt=today)),
        "sin-vencimiento": ("Sin vencimiento", Q(expires_on__isnull=True)),
    }
    filters = QueryDict(mutable=True)
    if query:
        credentials = credentials.filter(Q(name__icontains=query) | Q(issuer__icontains=query))
        filters["q"] = query
    if issuer in issuers:
        credentials = credentials.filter(issuer=issuer)
        filters["emisor"] = issuer
    if category in Credential.Category.values:
        credentials = credentials.filter(category=category)
        filters["categoria"] = category
    if validity in validity_filters:
        credentials = credentials.filter(validity_filters[validity][1])
        filters["vigencia"] = validity

    page = Paginator(credentials.order_by("issuer", "-issued_on", "-pk"), 8).get_page(request.GET.get("page"))
    canonical_params = filters.copy()
    if page.number > 1:
        canonical_params["page"] = page.number
    canonical = f"{SITE_URL}{reverse('landing:credential_list')}"
    if canonical_params:
        canonical += f"?{canonical_params.urlencode()}"

    return render(request, "landing/credentials.html", {
        "page": page,
        "filters": filters,
        "issuers": issuers,
        "categories": Credential.Category.choices,
        "validity_choices": [(key, label) for key, (label, _) in validity_filters.items()],
        "credential_today": today,
        "page_title": "Credenciales | Blandskron",
        "page_description": "Catálogo de formación, certificaciones, acreditaciones y participación en comunidad de Blandskron.",
        "canonical_url": canonical,
        "robots_directive": "noindex, follow" if filters else "index, follow",
    })


def project_detail(request, slug):
    project = PROJECTS.get(slug)
    if project is None:
        raise Http404

    canonical_url = f"{SITE_URL}{reverse('landing:project_detail', args=[slug])}"
    cover = static(f"img/portfolio/{slug}.webp") if project.image_alt else ""
    social_image_url = urljoin(SITE_URL, cover) if cover else ""
    schema = {
        "@type": "SoftwareSourceCode",
        "url": canonical_url,
        "name": project.title,
        "description": project.description,
        "codeRepository": project.repository,
        "author": PERSON,
    }
    if social_image_url:
        schema["image"] = social_image_url

    return render(request, "landing/project.html", {
        "project": project,
        "project_cover": cover,
        "page_title": f"{project.title} | Blandskron",
        "page_description": project.description,
        "canonical_url": canonical_url,
        "social_image_url": social_image_url,
        "social_image_alt": project.image_alt,
        "structured_data": structured_data(schema),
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
    "desarrollo-de-software": (
        "Desarrollo de software",
        "Construyo aplicaciones web, APIs y sistemas mantenibles con contratos claros.",
        "Django, FastAPI, Python, Node.js y Docker.",
        "Empiezo por el flujo que necesita la persona usuaria. Defino cómo se comunican sus componentes y pruebo los recorridos que el sistema debe sostener.",
    ),
    "inteligencia-artificial": (
        "Inteligencia artificial",
        "Integro agentes y recuperación documental con contexto, evaluación y controles.",
        "RAG, MCP y agentes.",
        "Defino qué puede consultar el agente, qué acciones tiene autorizadas y cuándo interviene una persona. Evalúo el resultado con ejemplos del proceso real.",
    ),
    "automatizacion": (
        "Automatización de sistemas",
        "Conecto procesos y herramientas para reducir tareas repetitivas.",
        "APIs, flujos de trabajo y eventos.",
        "Identifico los pasos repetitivos, sus excepciones y lo que debe quedar registrado. Diseño el flujo para que pueda reintentarse sin duplicar acciones.",
    ),
    "ciberseguridad": (
        "Ciberseguridad",
        "Aplico prácticas de desarrollo seguro y reviso controles defensivos para reducir la exposición.",
        "Hardening, ciclo de desarrollo seguro y monitoreo.",
        "Reviso qué datos y recursos hay que proteger, quién debería acceder y cómo comprobar que los controles funcionan. Priorizo las mejoras según su impacto.",
    ),
    "formacion": (
        "Formación técnica",
        "Facilito el aprendizaje mediante talleres, laboratorios y proyectos prácticos.",
        "Python, arquitectura, DevOps y seguridad.",
        "Parto de un ejercicio que el grupo pueda ejecutar y explicar. Uso lo que emerge de la práctica para trabajar decisiones, errores y alternativas.",
    ),
    "investigacion": (
        "Investigación y desarrollo",
        "Exploro tecnologías emergentes y pongo sus posibilidades a prueba mediante prototipos.",
        "IA aplicada, código abierto y prototipado.",
        "Convierto la idea en una pregunta comprobable, construyo un prototipo acotado y documento qué muestran los resultados y qué queda por probar.",
    ),
}


def capability_page(request, slug):
    capability = CAPABILITY_PAGES.get(slug)
    if capability is None:
        raise Http404
    name, description, technology, approach = capability
    return render(request, "landing/capability.html", {
        "page_title": f"{name} | Blandskron",
        "page_description": description,
        "capability_name": name,
        "capability_description": description,
        "capability_technology": technology,
        "capability_approach": approach,
    })


def maintenance(request):
    return render(request, "errors/503.html", {"robots_directive": "noindex, follow"}, status=503)


def offline(request):
    return render(request, "errors/offline.html", {"robots_directive": "noindex, follow"})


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
        reverse("landing:credential_list"),
        "/politica-de-privacidad",
        "/terminos-y-condiciones",
        "/politica-de-cookies",
        "/accesibilidad",
    ]
    paths.extend(f"/capacidades/{slug}" for slug in CAPABILITY_PAGES)
    paths.extend(reverse("landing:project_detail", args=[slug]) for slug in PROJECTS)
    paths.extend(reverse("blog:author_detail", args=[slug]) for slug in public_author_profiles().values_list("slug", flat=True))
    for kind in TOPIC_TYPES:
        paths.extend(
            reverse("blog:topic_detail", args=[kind, slug])
            for slug in topic_catalog(kind, MIN_TOPIC_POSTS).values_list("slug", flat=True)
        )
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

Sitemap: {SITE_URL}{reverse('sitemap_xml')}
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

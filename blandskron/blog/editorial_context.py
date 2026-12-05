from .models import Category, Tag


EDITORIAL_GUIDE = (
    "Escribe en español de Chile y empieza por el problema y el resultado que encontrará el lector.",
    "Usa el campo title como título y secciones Markdown desde H2. Añade un resumen breve.",
    "Selecciona una categoría principal y las etiquetas pertinentes del catálogo.",
    "Si falta una categoría o etiqueta adecuada, indícala al revisor.",
    "Atribuye las afirmaciones verificables a fuentes primarias y envía el borrador para revisión.",
)
ARTICLE_OUTLINE = "Presenta el contexto.\n\n## Desarrollo\n\n## Ejemplo o resultado\n\n## Fuentes"


def editorial_writing_guide():
    return {
        "guide": [*EDITORIAL_GUIDE, "Usa los IDs del catálogo en categoryId y tagIds."],
        "draftTemplate": {
            "schemaVersion": "1",
            "title": "Título del artículo",
            "summary": "Describe el problema y el resultado en una o dos frases.",
            "language": "es-CL",
            "tagIds": [],
            "references": [],
            "content": {
                "format": "markdown",
                "markdown": ARTICLE_OUTLINE,
            },
        },
    }


def editorial_context():
    categories = Category.objects.order_by("name", "pk").values("pk", "slug", "name")
    tags = Tag.objects.order_by("name", "pk").values("pk", "slug", "name")
    return {
        **editorial_writing_guide(),
        "categories": [{"id": str(item["pk"]), "slug": item["slug"], "name": item["name"]} for item in categories],
        "tags": [{"id": str(item["pk"]), "slug": item["slug"], "name": item["name"]} for item in tags],
    }

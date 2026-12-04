"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

import bleach
import markdown
from django import template
from django.utils.safestring import mark_safe
from bleach.html5lib_shim import Filter

register = template.Library()


class OpenLinksInNewTab(Filter):
    def __iter__(self):
        for token in super().__iter__():
            if token["type"] == "StartTag" and token["name"] == "a":
                attributes = token["data"]
                url = attributes.get((None, "href"))
                if url and not url.startswith("#"):
                    attributes[(None, "target")] = "_blank"
                    attributes[(None, "rel")] = "noopener noreferrer"
            yield token


@register.filter(name='markdown_to_html')
def markdown_to_html(text):
    if not text:
        return ""
    md = markdown.Markdown(extensions=[
        'markdown.extensions.extra',
        'markdown.extensions.codehilite',
        'markdown.extensions.toc',
    ])
    cleaner = bleach.Cleaner(
        tags=["a", "blockquote", "br", "code", "del", "em", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "img", "li", "ol", "p", "pre", "strong", "table", "tbody", "td", "th", "thead", "tr", "ul"],
        attributes={"a": ["href", "title"], "code": ["class"], "img": ["src", "alt", "title"], "pre": ["class"]},
        protocols=["http", "https", "mailto"],
        strip=True,
        filters=[OpenLinksInNewTab],
    )
    return mark_safe(cleaner.clean(md.convert(text)))

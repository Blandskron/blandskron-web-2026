"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

import re
from functools import partial
from html import unescape
from urllib.parse import unquote

import bleach
import markdown
from django import template
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe
from django.utils.text import Truncator
from bleach.html5lib_shim import Filter

from blandskron.links import is_external_web_url

register = template.Library()


_HEADINGS = {f"h{level}" for level in range(1, 7)}


class ArticleMarkup(Filter):
    def __init__(self, source, headings, current_host, reading_aids):
        super().__init__(source)
        self.headings = headings
        self.current_host = current_host
        self.seen_headings = set()
        self.reading_aids = reading_aids
        self.seen_image = False

    def __iter__(self):
        for token in super().__iter__():
            if self.reading_aids and token["type"] == "EmptyTag" and token["name"] == "img":
                attributes = token["data"]
                attributes[(None, "decoding")] = "async"
                if self.seen_image:
                    attributes[(None, "loading")] = "lazy"
                self.seen_image = True
            if token["type"] == "StartTag":
                attributes = token["data"]
                if token["name"] in _HEADINGS:
                    heading = attributes.pop((None, "id"), None)
                    if heading in self.headings and heading not in self.seen_headings:
                        attributes[(None, "id")] = self.headings[heading]
                        if self.reading_aids:
                            attributes[(None, "tabindex")] = "-1"
                        self.seen_headings.add(heading)
                elif token["name"] == "a":
                    url = attributes.get((None, "href"), "")
                    fragment = unquote(url[1:]) if url.startswith("#") else None
                    if fragment in self.headings:
                        attributes[(None, "href")] = f"#{self.headings[fragment]}"
                    elif is_external_web_url(url, self.current_host):
                        attributes[(None, "target")] = "_blank"
                        attributes[(None, "rel")] = "noopener noreferrer"
                elif self.reading_aids and token["name"] in ("pre", "table"):
                    attributes[(None, "tabindex")] = "0"
                    if token["name"] == "table":
                        attributes[(None, "role")] = "table"
            yield token


def _toc(tokens, headings):
    entries = []
    for token in tokens:
        children = _toc(token["children"], headings)
        identifier = token["id"]
        if not re.fullmatch(r"[\w.-]+", identifier):
            entries.extend(children)
            continue
        anchor = f"article-{identifier}"
        headings[identifier] = anchor
        entries.append({"anchor": anchor, "name": unescape(token["name"]), "children": children})
    return entries


@register.filter(name='markdown_to_html')
def markdown_to_html(text):
    return render_markdown(text)


def render_markdown(text, *, allow_images=True, current_host=""):
    return render_article(text, allow_images=allow_images, current_host=current_host)[0]


def text_excerpt(markup, length=160):
    return Truncator(" ".join(unescape(strip_tags(markup)).split())).chars(length)


def render_article(text, *, allow_images=True, current_host="", reading_aids=False):
    if not text:
        return "", []
    md = markdown.Markdown(extensions=[
        'markdown.extensions.extra',
        'markdown.extensions.codehilite',
        'markdown.extensions.toc',
    ])
    markup = md.convert(text)
    headings = {}
    toc = _toc(md.toc_tokens, headings)
    tags = ["a", "blockquote", "br", "code", "del", "em", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "li", "ol", "p", "pre", "strong", "table", "tbody", "td", "th", "thead", "tr", "ul"]
    if allow_images:
        tags.append("img")
    cleaner = bleach.Cleaner(
        tags=tags,
        attributes={
            "a": ["href", "title"],
            "code": ["class"],
            "img": ["src", "alt", "title"],
            "pre": ["class"],
            **{tag: ["id"] for tag in _HEADINGS},
        },
        protocols=["http", "https", "mailto"],
        strip=True,
        filters=[partial(ArticleMarkup, headings=headings, current_host=current_host, reading_aids=reading_aids)],
    )
    return mark_safe(cleaner.clean(markup)), toc

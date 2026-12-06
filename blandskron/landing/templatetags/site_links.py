from django import template
from django.utils.html import format_html

from blandskron.links import is_external_web_url
from blandskron.seo import SITE_URL


register = template.Library()


@register.simple_tag
def public_site_url():
    return SITE_URL


@register.simple_tag(takes_context=True)
def external_link_attrs(context, url):
    request = context.get("request")
    if url and is_external_web_url(url, request.get_host() if request else ""):
        return format_html('target="{}" rel="{}"', "_blank", "noopener noreferrer")
    return ""

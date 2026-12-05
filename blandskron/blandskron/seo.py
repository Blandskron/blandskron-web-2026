import json

from django.utils.safestring import mark_safe


SITE_URL = "https://www.blandskron.com"


def structured_data(content):
    # A literal '<' could close the JSON-LD script even inside a JSON string.
    return mark_safe(json.dumps({"@context": "https://schema.org", **content}).replace("<", "\\u003C"))

from django.conf import settings


KATEX_CDN = "https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/"


class SecurityHeadersMiddleware:
    """Apply browser security policies not covered by Django defaults."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        policy = (
            "default-src 'self'; base-uri 'self'; form-action 'self'; "
            "object-src 'none'; frame-ancestors 'none'; img-src 'self' data: https:; "
            f"font-src 'self' https://fonts.gstatic.com {KATEX_CDN}fonts/; "
            f"style-src 'self' https://fonts.googleapis.com {KATEX_CDN}; "
            "script-src 'self' https://www.googletagmanager.com https://*.googletagmanager.com "
            f"https://www.clarity.ms https://*.clarity.ms {KATEX_CDN}; "
            "connect-src 'self' https://www.google-analytics.com https://region1.google-analytics.com "
            "https://www.clarity.ms https://*.clarity.ms"
        )
        if request.is_secure() or settings.SECURE_SSL_REDIRECT:
            policy += "; upgrade-insecure-requests"
        response.setdefault("Content-Security-Policy", policy)
        return response

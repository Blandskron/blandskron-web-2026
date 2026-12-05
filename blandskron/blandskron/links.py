from urllib.parse import urlsplit


SITE_HOSTS = {"blandskron.com", "www.blandskron.com"}


def is_external_web_url(url, current_host=""):
    try:
        # Browsers treat backslashes as slashes in HTTP(S) navigation.
        value = url.strip().replace("\\", "/")
        if value.startswith("//"):
            value = "//" + value.lstrip("/")
        else:
            scheme, separator, authority = value.partition("://")
            if separator and scheme.lower() in ("http", "https"):
                value = f"{scheme}://{authority.lstrip('/')}"
        parsed = urlsplit(value)
        if parsed.scheme not in ("", "http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.rstrip(".")
        local = urlsplit(f"//{current_host}").hostname
    except ValueError:
        return False
    return host not in SITE_HOSTS and host != (local or "").rstrip(".")

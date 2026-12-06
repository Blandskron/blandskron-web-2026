from io import BytesIO

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps, UnidentifiedImageError


MAX_MEDIA_BYTES = 5 * 1024 * 1024
MAX_MEDIA_SIDE = 4096


def clean_image(upload):
    if upload.size > MAX_MEDIA_BYTES:
        raise ValidationError("El archivo supera el límite de 5 MB.")
    try:
        with Image.open(upload, formats=("JPEG", "PNG", "WEBP")) as source:
            if max(source.size) > MAX_MEDIA_SIDE or getattr(source, "is_animated", False):
                raise ValidationError("Usa una imagen estática de hasta 4096 × 4096 píxeles.")
            source.load()
            image = ImageOps.exif_transpose(source).convert("RGBA")
            image.info.clear()
            output = BytesIO()
            image.save(output, format="WEBP", quality=90)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError) as error:
        raise ValidationError("Sube una imagen JPEG, PNG o WebP estática y válida.") from error
    if output.tell() > MAX_MEDIA_BYTES:
        raise ValidationError("La imagen procesada supera el límite de 5 MB.")
    return output.getvalue(), *image.size


def media_references(payload):
    if hero := payload.get("hero"):
        yield ("hero",), hero["assetId"], hero["alt"]
    for index, block in enumerate(payload["content"].get("blocks", [])):
        if block["type"] == "image":
            yield ("content", "blocks", index), block["assetId"], block["textAlternative"]

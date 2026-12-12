from io import BytesIO
from pathlib import Path
from secrets import token_hex

from PIL import Image

from app.domain import DomainError

MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_IMAGE_DIMENSION = 4000
IMAGE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}


# [Funcional] Apoyo de estilo funcional con efectos secundarios: valida la imagen
# y escribe el archivo en disco, por lo que no es una función pura.
def guardar_imagen(origen: str | Path, directory: str | Path) -> str | None:
    """Validate an image file, strip its metadata and store it with a random name."""
    if origen is None:
        return None
    source = Path(origen)
    if not source.name:
        return None
    extension = source.suffix.lower()
    image_format = IMAGE_FORMATS.get(extension)
    if image_format is None:
        raise DomainError("Formato de imagen no permitido (png, jpg, jpeg, webp).")
    if not source.is_file():
        raise DomainError("El archivo de imagen no existe.")
    if source.stat().st_size > MAX_IMAGE_BYTES:
        raise DomainError("La imagen supera el límite de 2 MB.")

    data = source.read_bytes()
    stream = BytesIO(data)
    output = BytesIO()
    try:
        with Image.open(stream, formats=[image_format]) as image:
            if max(image.size) > MAX_IMAGE_DIMENSION:
                raise DomainError("La imagen supera el límite de 4000 × 4000 píxeles.")
            image.verify()
        stream.seek(0)
        with Image.open(stream, formats=[image_format]) as image:
            # Save decoded pixels without carrying through the original metadata.
            mode = "RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB"
            with image.convert(mode) as decoded:
                decoded.info.clear()
                decoded.save(output, format=image_format)
    except DomainError:
        raise
    except Image.DecompressionBombError as error:
        raise DomainError("La imagen supera el límite de 4000 × 4000 píxeles.") from error
    except (OSError, SyntaxError, ValueError, OverflowError) as error:
        raise DomainError("El archivo no es una imagen válida.") from error

    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    filename = f"{token_hex(16)}{extension}"
    with (target / filename).open("xb") as destination:
        destination.write(output.getbuffer())
    return f"img/productos/uploads/{filename}"

from io import BytesIO
from pathlib import Path
from secrets import token_hex

from PIL import Image
from werkzeug.utils import secure_filename

from app.models import DomainError

MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_IMAGE_DIMENSION = 4000
IMAGE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}


def save_product_image(upload, directory):
    if upload is None or not upload.filename:
        return None

    extension = Path(secure_filename(upload.filename)).suffix.lower()
    image_format = IMAGE_FORMATS.get(extension)
    if image_format is None:
        raise DomainError("Formato de imagen no permitido (png, jpg, jpeg, webp).")

    data = upload.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise DomainError("La imagen supera el límite de 2 MB.")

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

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{token_hex(16)}{extension}"
    with (directory / filename).open("xb") as destination:
        destination.write(output.getbuffer())
    return f"img/productos/uploads/{filename}"

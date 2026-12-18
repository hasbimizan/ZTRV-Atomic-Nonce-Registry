import asyncio
import base64
import struct
import subprocess
import tempfile
import io
from pathlib import Path

from mcp.types import ImageContent
from PIL import Image


def crop_receipt(image: Image.Image) -> Image.Image:
    image = image.convert("RGB")
    mask = image.convert("L").point([255 if value < 210 else 0 for value in range(256)])
    bounds = mask.getbbox()
    if bounds is None:
        image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        return image
    left, top, right, bottom = bounds
    # Preserve the white card below its last text line, not only dark content.
    grayscale = image.convert("L")
    while bottom < image.height:
        row = grayscale.crop((left, bottom, right, bottom + 1)).tobytes()
        if sum(value > 245 for value in row) < len(row) * 0.9:
            break
        bottom += 1
    padding = 24
    cropped = image.crop((max(0, left - padding), max(0, top - padding),
                          min(image.width, right + padding), min(image.height, bottom + padding)))
    cropped.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    return cropped


def _render(pdf: bytes) -> list[ImageContent]:
    if not pdf.startswith(b"%PDF-"):
        raise ValueError("Transfer proof is not a PDF")
    with tempfile.TemporaryDirectory(prefix="brick-proof-") as directory:
        root = Path(directory)
        source = root / "receipt.pdf"
        source.write_bytes(pdf)
        result = subprocess.run(
            ["pdftoppm", "-png", "-scale-to", "3200", str(source), str(root / "page")],
            capture_output=True,
            timeout=30,
        )
        if result.returncode:
            raise RuntimeError("Transfer proof rendering failed")
        pages = sorted(root.glob("page-*.png"), key=lambda p: int(p.stem.rsplit("-", 1)[1]))
        if not pages:
            raise RuntimeError("Transfer proof contains no rendered pages")
        images = []
        for page in pages:
            with Image.open(page) as image:
                cropped = crop_receipt(image)
                buffer = io.BytesIO()
                cropped.save(buffer, format="PNG")
                data = buffer.getvalue()
            if data[:8] != b"\x89PNG\r\n\x1a\n":
                raise RuntimeError("Transfer proof image is invalid")
            width, height = struct.unpack(">II", data[16:24])
            if max(width, height) > 1600:
                raise RuntimeError("Transfer proof image exceeds size limit")
            images.append(ImageContent(type="image", mime_type="image/png", data=base64.b64encode(data).decode("ascii")))
        return images


async def render_proof_images(pdf: bytes) -> list[ImageContent]:
    try:
        return await asyncio.to_thread(_render, pdf)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Transfer proof rendering timed out") from exc

import io

import qrcode
from fastapi.responses import StreamingResponse

from blockchain.config import settings


def generate_qr_png(verify_url: str) -> StreamingResponse:
    """Generate a QR code as an in-memory PNG. Never writes to disk."""
    img = qrcode.make(verify_url)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png", headers={
        "Content-Disposition": f"attachment; filename=qr-{verify_url.split('/')[-1]}.png"
    })


def build_verify_url(product_id: str) -> str:
    """Build the consumer-facing verify URL.

    In production, this points to your frontend. For now, it's a placeholder
    that your teammates will replace with the real frontend URL.
    """
    # Use the frontend_base_url from .env (defaults to localhost:5173)
    return f"{settings.frontend_base_url}/verify/{product_id}"
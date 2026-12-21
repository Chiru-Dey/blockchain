import hashlib
import hmac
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
    return StreamingResponse(
        buf,
        media_type="image/png",
        headers={
            "Content-Disposition": f"attachment; filename=qr-{verify_url.split('/')[-1]}.png"
        },
    )


def build_verify_url(product_id: str) -> str:
    """Build the consumer-facing verify URL.

    In production, this points to your frontend. For now, it's a placeholder
    that your teammates will replace with the real frontend URL.

    The URL is signed with an HMAC derived from qr_hmac_secret so the
    frontend can verify the QR code has not been tampered with.
    """
    base = f"{settings.frontend_base_url}/verify/{product_id}"
    signature = hmac.new(
        settings.qr_hmac_secret.encode("utf-8"),
        product_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{base}?sig={signature}"

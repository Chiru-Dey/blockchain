from datetime import UTC, datetime, timedelta

from blockchain.models import CustodyEvent, Product, ScanLog


def _normalize_hash(h: str | None) -> str:
    """Normalize hash for comparison: remove 0x prefix, lowercase."""
    return h.replace("0x", "").lower() if h else ""


async def evaluate_fraud(product: Product, on_chain_hash: str | None) -> dict:
    """
    Runs the 4 fraud detection rules and returns a verdict.

    Args:
        product: The product to verify
        on_chain_hash: Pre-fetched on-chain hash (avoids duplicate RPC call)
    """
    flags = []
    status = "GENUINE"

    # 1. HASH_MISMATCH (Tampered Data)
    db_hash = _normalize_hash(product.data_hash)
    chain_hash = _normalize_hash(on_chain_hash)

    if on_chain_hash is None:
        status = "UNKNOWN"
    elif db_hash != chain_hash:
        flags.append("HASH_MISMATCH")
        status = "TAMPERED"

    # 2. OUT_OF_ORDER_CUSTODY
    last_event = (
        await CustodyEvent.find(CustodyEvent.product_id == product.id)
        .sort("-created_at")
        .first_or_none()
    )

    if last_event is None:
        flags.append("NO_CUSTODY_HISTORY")
        if status == "GENUINE":
            status = "SUSPICIOUS"
    elif getattr(last_event.action, "value", last_event.action) not in [
        "RECEIVED",
        "SOLD",
    ]:
        flags.append("PREMATURE_SCAN")
        if status == "GENUINE":
            status = "SUSPICIOUS"

    # 3. CLONED_QR (Mass Scanning)
    one_hour_ago = datetime.now(UTC) - timedelta(hours=1)
    recent_scans = (
        await ScanLog.find(
            {"product_id": product.id, "created_at": {"$gte": one_hour_ago}},
        )
        .sort(ScanLog.created_at)
        .to_list()
    )
    unique_ips = {s.ip for s in recent_scans if s.ip}
    if len(recent_scans) > 4 or len(unique_ips) > 3:
        flags.append("CLONED_QR")
        if status == "GENUINE":
            status = "SUSPICIOUS"

    # 4. IMPOSSIBLE_GEO_JUMP
    if len(recent_scans) >= 2:
        s1, s2 = recent_scans[-2], recent_scans[-1]
        if s1.location and s2.location and s1.location != s2.location:
            time_diff = abs((s2.created_at - s1.created_at).total_seconds())
            if time_diff < 600:
                flags.append("IMPOSSIBLE_GEO_JUMP")
                if status == "GENUINE":
                    status = "SUSPICIOUS"

    return {
        "status": status,
        "product": {
            "id": product.id,
            "name": product.name,
            "brand": product.brand,
            "attributes": product.attributes,
            "data_hash": product.data_hash,  # <-- ADD THIS
        },
        "flags": flags,
        "chain_verified": on_chain_hash is not None,
        "scan_count_last_hour": len(recent_scans),
        "on_chain_hash": on_chain_hash,  # <-- ADD THIS
    }

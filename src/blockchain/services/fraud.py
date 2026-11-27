from datetime import datetime, timedelta, timezone

from blockchain.models import CustodyEvent, Product, ScanLog
from blockchain.services import chain


async def evaluate_fraud(product: Product) -> dict:
    """
    Runs the 4 fraud detection rules and returns a verdict.
    """
    flags = []
    status = "GENUINE"

    # 1. HASH_MISMATCH (Tampered Data)
    # Compare the hash stored in Mongo with the hash anchored on-chain.
    on_chain_hash = await chain.get_on_chain_product_hash(product.product_id_hash)
    
    if on_chain_hash is None:
        status = "UNKNOWN"
    elif on_chain_hash != product.data_hash:
        flags.append("HASH_MISMATCH")
        status = "TAMPERED"

    # 2. OUT_OF_ORDER_CUSTODY
    # A consumer is scanning this. Has it actually reached the retail stage?
    last_event = await CustodyEvent.find(
        CustodyEvent.product_id == product.id
    ).sort("-created_at").first_or_none()

    if last_event is None:
        flags.append("NO_CUSTODY_HISTORY")
        if status == "GENUINE": status = "SUSPICIOUS"
    elif last_event.action.value not in ["RECEIVED", "SOLD"]:
        # If the last event was just "SHIPPED", it shouldn't be in a consumer's hands yet.
        flags.append("PREMATURE_SCAN")
        if status == "GENUINE": status = "SUSPICIOUS"

    # 3. CLONED_QR (Mass Scanning)
    # If this QR was scanned > 5 times in the last hour from different IPs, it's likely cloned.
    one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    recent_scans = await ScanLog.find(
        ScanLog.product_id == product.id,
        ScanLog.created_at >= one_hour_ago
    ).to_list()

    unique_ips = set(s.ip for s in recent_scans if s.ip)
    if len(recent_scans) > 4 or len(unique_ips) > 3:
        flags.append("CLONED_QR")
        if status == "GENUINE":
            status = "SUSPICIOUS"
        # 4. IMPOSSIBLE_GEO_JUMP
    # If the last two scans were in different locations within 10 minutes.
    if len(recent_scans) >= 2:
        s1, s2 = recent_scans[-2], recent_scans[-1]
        if s1.location and s2.location and s1.location != s2.location:
            time_diff = abs((s2.created_at - s1.created_at).total_seconds())
            if time_diff < 600: # 10 minutes
                flags.append("IMPOSSIBLE_GEO_JUMP")
                if status == "GENUINE": status = "SUSPICIOUS"

    return {
        "status": status,
        "product": {
            "id": product.id,
            "name": product.name,
            "brand": product.brand,
            "attributes": product.attributes,
        },
        "flags": flags,
        "chain_verified": on_chain_hash is not None,
        "scan_count_last_hour": len(recent_scans),
    }
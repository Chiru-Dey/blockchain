import asyncio
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

from web3 import AsyncHTTPProvider, AsyncWeb3
from web3.contract import AsyncContract
from web3.exceptions import TransactionNotFound

from blockchain.config import settings
from blockchain.models import Product, TxStatus

# --- Configuration ---
RPC_URL = settings.rpc_url or "http://127.0.0.1:8545"
CHAIN_ID = settings.chain_id or 31337
PRIVATE_KEY = settings.private_key
CONTRACT_ADDRESS = settings.contract_address

if not PRIVATE_KEY:
    raise RuntimeError(
        "PRIVATE_KEY must be set in .env — refusing to fall back to a known dev key"
    )


def _normalize_hash(h: str | None) -> str:
    """Normalize hash for comparison: remove 0x prefix, lowercase."""
    return h.replace("0x", "").lower() if h else ""


# --- Init Web3 ---
w3 = AsyncWeb3(AsyncHTTPProvider(RPC_URL))
account = w3.eth.account.from_key(PRIVATE_KEY)

# --- Load Contract ---
abi_path = Path(__file__).parent.parent / "contracts" / "SupplyChain.abi.json"
with open(abi_path) as f:
    abi = json.load(f)

contract: AsyncContract | None = None
if CONTRACT_ADDRESS:
    contract = w3.eth.contract(
        address=w3.to_checksum_address(CONTRACT_ADDRESS), abi=abi
    )

# --- Nonce Lock ---
nonce_lock = asyncio.Lock()


async def get_nonce() -> int:
    async with nonce_lock:
        return await w3.eth.get_transaction_count(
            account.address, block_identifier="pending"
        )


async def _build_tx(fn_call) -> dict:
    """Builds a transaction with dynamic gas estimation."""
    # 1. Build the basic transaction structure
    tx = await fn_call.build_transaction(
        {
            "from": account.address,
            "nonce": await get_nonce(),
            "chainId": CHAIN_ID,
            "value": 0,
        }
    )

    # 2. Ask the node exactly how much gas this specific call needs
    # This prevents "Out of Gas" errors if the contract logic is complex
    estimated_gas = await w3.eth.estimate_gas(tx)

    # 3. Add a 50% safety buffer to the estimate
    tx["gas"] = int(estimated_gas * 1.5)

    # 4. Dynamic Gas Pricing (EIP-1559)
    # Sepolia base fees fluctuate; hardcoding 2 gwei often fails
    latest_block = await w3.eth.get_block("latest")
    base_fee = latest_block["baseFeePerGas"]
    priority_fee = await w3.eth.max_priority_fee

    # Max Fee = (2 * Base Fee) + Priority Fee
    tx["maxFeePerGas"] = (2 * base_fee) + priority_fee
    tx["maxPriorityFeePerGas"] = priority_fee

    return tx


async def register_product_on_chain(product_id_hash: str, data_hash: str) -> str:
    if not contract:
        raise RuntimeError("Contract address not configured in .env")

    try:
        tx = await _build_tx(
            contract.functions.registerProduct(product_id_hash, data_hash)
        )
        signed_tx = account.sign_transaction(tx)
        tx_hash = await w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        return tx_hash.hex()
    except Exception as e:
        logger.error(f"Chain registration failed: {e}")
        raise


async def register_custody_event_on_chain(product_id_hash: str, event_hash: str) -> str:
    if not contract:
        raise RuntimeError("Contract address not configured in .env")

    try:
        tx = await _build_tx(
            contract.functions.recordCustodyEvent(product_id_hash, event_hash)
        )
        signed_tx = account.sign_transaction(tx)
        tx_hash = await w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        return tx_hash.hex()
    except Exception as e:
        logger.error(f"Custody event registration failed: {e}")
        raise


async def confirm_transaction(tx_hash: str) -> bool:
    """Wait for a tx receipt.

    Returns True if confirmed (status=1), False if permanently failed
    (receipt status=0 or TransactionNotFound). Re-raises transient
    (network/RPC) errors so callers can leave the status as PENDING and
    retry later instead of falsely marking FAILED.
    """
    try:
        receipt = await w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
        return receipt["status"] == 1
    except TransactionNotFound:
        # Not yet mined — still pending, caller should retry later.
        return False
    except Exception:
        # Transient RPC/network error — do NOT swallow; re-raise so the
        # caller keeps the record as PENDING and retries on the next pass.
        raise


async def reconcile_pending_products():
    if not contract:
        return
    pending_products = await Product.find(
        Product.tx_status == TxStatus.PENDING
    ).to_list()
    for p in pending_products:
        if not p.tx_hash:
            continue
        try:
            success = await confirm_transaction(p.tx_hash)
        except Exception as e:  # noqa: BLE001 — transient RPC errors; leave PENDING
            # Transient error — leave as PENDING, retry next pass.
            logger.warning(f"Transient error reconciling product {p.id}: {e}")
            continue
        new_status = TxStatus.CONFIRMED if success else TxStatus.FAILED
        if p.tx_status != new_status:
            p.tx_status = new_status
            await p.save()
            print(f"[Reconciler] Product {p.id} updated to {new_status.value}")

    # Retry FAILED products that never got an on-chain tx hash (registration
    # threw before returning one). Re-register; if the contract reverts with
    # "already registered", the earlier attempt actually landed on-chain.
    failed_products = await Product.find(Product.tx_status == TxStatus.FAILED).to_list()
    for p in failed_products:
        if p.tx_hash:
            continue
        try:
            tx_hash = await register_product_on_chain(p.product_id_hash, p.data_hash)
            p.tx_hash = tx_hash
            p.tx_status = TxStatus.PENDING
            await p.save()
            print(f"[Reconciler] Product {p.id} re-registered, tx={tx_hash}")
        except Exception as e:  # noqa: BLE001 — any re-registration failure is logged
            msg = str(e).lower()
            if "already registered" in msg:
                # Earlier attempt landed on-chain; verify the hash matches.
                on_chain = await get_on_chain_product_hash(p.product_id_hash)
                if on_chain and _normalize_hash(on_chain) == _normalize_hash(
                    p.data_hash
                ):
                    p.tx_status = TxStatus.CONFIRMED
                    await p.save()
                    print(
                        f"[Reconciler] Product {p.id} already on-chain, marked CONFIRMED"
                    )
                else:
                    print(
                        f"[Reconciler] Product {p.id} on-chain hash mismatch: {on_chain}"
                    )
            else:
                print(f"[Reconciler] Product {p.id} retry failed: {e}")


async def get_on_chain_product_hash(product_id_hash: str) -> str | None:
    if not contract:
        return None
    try:
        on_chain_hash = await contract.functions.getProductHash(product_id_hash).call()
        return (
            on_chain_hash.hex() if hasattr(on_chain_hash, "hex") else str(on_chain_hash)
        )
    except Exception:  # noqa: BLE001 — chain read failure degrades to None
        return None

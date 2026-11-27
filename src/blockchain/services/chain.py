import json
import asyncio
from pathlib import Path
from typing import Optional

from web3 import AsyncWeb3, AsyncHTTPProvider
from web3.contract import AsyncContract
from web3.exceptions import TransactionNotFound

from blockchain.config import settings
from blockchain.models import Product, TxStatus

# --- Configuration ---
# In production, these come from .env. For local Anvil, we use defaults if empty.
RPC_URL = settings.rpc_url or "http://127.0.0.1:8545"
CHAIN_ID = settings.chain_id or 31337
PRIVATE_KEY = settings.private_key or "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80" # Anvil Account 0
CONTRACT_ADDRESS = settings.contract_address # Must be set in .env after deployment

# --- Init Web3 ---
w3 = AsyncWeb3(AsyncHTTPProvider(RPC_URL))
account = w3.eth.account.from_key(PRIVATE_KEY)

# --- Load Contract ---
abi_path = Path(__file__).parent.parent / "contracts" / "SupplyChain.abi.json"
with open(abi_path) as f:
    abi = json.load(f)

contract: Optional[AsyncContract] = None
if CONTRACT_ADDRESS:
    contract = w3.eth.contract(
        address=w3.to_checksum_address(CONTRACT_ADDRESS),
        abi=abi
    )

# --- Nonce Lock ---
# Prevents race conditions if two products are created at the exact same millisecond
nonce_lock = asyncio.Lock()

async def get_nonce() -> int:
    async with nonce_lock:
        return await w3.eth.get_transaction_count(account.address, block_identifier='pending')

async def register_product_on_chain(product_id_hash: str, data_hash: str) -> str:
    """
    Sends the transaction to the blockchain.
    Returns the tx_hash immediately (does not wait for mining).
    """
    if not contract:
        raise RuntimeError("Contract address not configured in .env")

    # 1. Build transaction
    tx = await contract.functions.registerProduct(
        product_id_hash, # bytes32
        data_hash        # bytes32
    ).build_transaction({
        'from': account.address,
        'nonce': await get_nonce(),
        'chainId': CHAIN_ID,
        'gas': 200000, # Fixed gas for simplicity; real apps estimate
        'maxFeePerGas': w3.to_wei(2, 'gwei'),
        'maxPriorityFeePerGas': w3.to_wei(1, 'gwei'),
    })

    # 2. Sign and Send
    signed_tx = account.sign_transaction(tx)
    tx_hash = await w3.eth.send_raw_transaction(signed_tx.raw_transaction)
    
    return tx_hash.hex()

async def confirm_transaction(tx_hash: str) -> bool:
    """
    Waits for the transaction to be mined.
    Returns True if successful, False if reverted.
    """
    try:
        receipt = await w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
        return receipt['status'] == 1
    except TransactionNotFound:
        return False
    except Exception:
        return False

async def reconcile_pending_products():
    """
    Startup hook: Checks all PENDING products in Mongo and updates their status
    based on the actual blockchain state. Handles server restarts/sleeps.
    """
    if not contract:
        return

    pending_products = await Product.find(Product.tx_status == TxStatus.PENDING).to_list()
    
    for p in pending_products:
        if not p.tx_hash:
            continue
            
        success = await confirm_transaction(p.tx_hash)
        new_status = TxStatus.CONFIRMED if success else TxStatus.FAILED
        
        if p.tx_status != new_status:
            p.tx_status = new_status
            await p.save()
            print(f"[Reconciler] Product {p.id} updated to {new_status.value}")

async def register_custody_event_on_chain(
    product_id_hash: str, event_hash: str
) -> str:
    """
    Sends a custody event transaction to the blockchain.
    Returns the tx_hash immediately (does not wait for mining).
    """
    if not contract:
        raise RuntimeError("Contract address not configured in .env")

    # 1. Build transaction
    tx = await contract.functions.recordCustodyEvent(
        product_id_hash,  # bytes32
        event_hash        # bytes32
    ).build_transaction({
        'from': account.address,
        'nonce': await get_nonce(),
        'chainId': CHAIN_ID,
        'gas': 200000,
        'maxFeePerGas': w3.to_wei(2, 'gwei'),
        'maxPriorityFeePerGas': w3.to_wei(1, 'gwei'),
    })

    # 2. Sign and Send
    signed_tx = account.sign_transaction(tx)
    tx_hash = await w3.eth.send_raw_transaction(signed_tx.raw_transaction)

    return tx_hash.hex()

async def get_on_chain_product_hash(product_id_hash: str) -> str | None:
    """Read the original product hash from the smart contract."""
    if not contract:
        return None
    try:
        # The contract returns a bytes32. web3.py returns it as a HexBytes object.
        on_chain_hash = await contract.functions.getProductHash(product_id_hash).call()
        return on_chain_hash.hex() if hasattr(on_chain_hash, "hex") else str(on_chain_hash)
    except Exception:
        return None
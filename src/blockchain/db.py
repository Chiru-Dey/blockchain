from beanie import init_beanie
from pymongo import AsyncMongoClient

from blockchain.config import settings

client: AsyncMongoClient | None = None


async def init_db() -> None:
    """Connect to Atlas and register all Beanie documents."""
    global client
    client = AsyncMongoClient(settings.mongo_uri, maxPoolSize=20)

    # Import here to avoid circular imports at module load
    from blockchain.models import CustodyEvent, Product, RevokedToken, User, ScanLog

    await init_beanie(
        database=client[settings.db_name],
        document_models=[User, Product, CustodyEvent, ScanLog, RevokedToken],
    )


async def close_db() -> None:
    global client
    if client is not None:
        client.close()
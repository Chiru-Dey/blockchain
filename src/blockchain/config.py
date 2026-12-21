from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    mongo_uri: str
    db_name: str = "supply_chain"

    # Auth
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Deployment environment (controls cookie Secure/SameSite flags).
    # Must be "production" on Render so cookies use SameSite=None; Secure
    # for cross-origin frontend/backend. Defaults to "development" for
    # local dev safety (secure cookies won't work over plain HTTP localhost).
    env: str = "development"

    # QR signing
    qr_hmac_secret: str
    frontend_base_url: str = "http://localhost:3000"

    # Chain (Anvil defaults for now; overridden for Sepolia later)
    rpc_url: str = "http://127.0.0.1:8545"
    chain_id: int = 31337
    contract_address: str = ""
    private_key: str = ""
    explorer_base_url: str = ""

    # CORS (comma-separated)
    cors_origins: str = "http://localhost:5173,http://localhost:3000,https://blockchain-api-pgiv.onrender.com"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

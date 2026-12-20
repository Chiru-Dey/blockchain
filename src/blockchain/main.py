from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from blockchain.config import settings
from blockchain.db import close_db, init_db
from blockchain.routers import auth, custody, health, products, users, verify


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    from blockchain.services.chain import reconcile_pending_products
    await reconcile_pending_products()

    yield
    await close_db()


app = FastAPI(
    title="Blockchain Supply Chain API",
    description="Tamper-evident supply chain anti-counterfeit REST API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(products.router)
app.include_router(custody.router)
app.include_router(users.router)
app.include_router(verify.router)
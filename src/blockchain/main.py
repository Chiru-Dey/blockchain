from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from blockchain.config import settings
from blockchain.db import close_db, init_db
from blockchain.rate_limit import install_rate_limiting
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

install_rate_limiting(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list
    + ["https://blockchain-frontend-ruddy.vercel.app"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
    return response


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(products.router)
app.include_router(custody.router)
app.include_router(users.router)
app.include_router(verify.router)

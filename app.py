from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from wallet.accounts import router as accounts_router
from wallet import configuration
from wallet.authentication import router as authentication_router
from wallet.database import DatabaseUnavailable, initialize_database
from wallet.deposits import router as deposits_router
from wallet.transfers import router as transfers_router

@asynccontextmanager
async def lifespan(_: FastAPI):
    configuration.settings.validate()
    initialize_database()
    yield


app = FastAPI(title="Wallet API", version="1.0.0", lifespan=lifespan)


@app.exception_handler(DatabaseUnavailable)
async def database_unavailable(_: Request, error: DatabaseUnavailable) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(authentication_router)
app.include_router(accounts_router)
app.include_router(deposits_router)
app.include_router(transfers_router)

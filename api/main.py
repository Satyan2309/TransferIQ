
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.db import init_db
from api.routes import analytics, auth, players, predictions, workspace


load_dotenv()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="TransferIQ API",
    description=(
        "Football player market-value prediction API "
        "powered by the TransferIQ Experiment C model."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


frontend_origin = os.getenv("FRONTEND_URL", "http://localhost:3000").strip().rstrip("/")
allowed_origins = list(
    dict.fromkeys(
        [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            frontend_origin,
        ]
    )
)

# Allow the local Next.js frontend to communicate
# with the FastAPI backend during development (with HttpOnly session cookies).
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register API routes.
app.include_router(auth.router)
app.include_router(workspace.router)
app.include_router(players.router)
app.include_router(predictions.router)
app.include_router(analytics.router)


@app.get("/", tags=["General"])
def root():
    return {
        "success": True,
        "application": "TransferIQ",
        "version": "1.0.0",
        "message": "TransferIQ API is running.",
        "documentation": "/docs",
    }


@app.get("/health", tags=["General"])
def health_check():
    return {
        "success": True,
        "status": "healthy",
        "application": "TransferIQ API",
    }

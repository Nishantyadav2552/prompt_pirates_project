"""FastAPI application factory."""

from fastapi import FastAPI

from .routes import router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Annual Report Intelligence",
        version="0.1.0",
        description="TCS, Infosys and HCLTech annual-report comparison and grounded Q&A",
    )

    @app.get("/")
    def root():
        return {"message": "Welcome to the FastAPI server"}

    @app.get("/health")
    def health():
        return {"status": "ok"}

    app.include_router(router)
    return app

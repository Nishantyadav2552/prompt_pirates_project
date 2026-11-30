from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.routers.metrics import router as metrics_router

app = FastAPI(
    title="Indian IT Annual Report Intelligence API",
    version="1.0.0",
)
app.include_router(metrics_router)


class Item(BaseModel):
    name: str
    description: str | None = None
    price: float


items_db: dict[int, Item] = {}
next_id = 1


@app.get("/")
def read_root():
    return {"message": "Welcome to the FastAPI server"}


@app.get("/health")
def health_check():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)

"""The FastAPI app. Run locally with: uv run fastapi dev"""

from fastapi import FastAPI

from garage_ebay.routes import items

app = FastAPI(title="garage-ebay API")
app.include_router(items.router)

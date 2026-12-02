"""The FastAPI app: the entry point the server loads. Run locally with: uv run fastapi dev

`fastapi dev` finds `app` through [tool.fastapi] in pyproject.toml.
"""

from fastapi import FastAPI  # the web framework's application class

from garage_ebay.routes import items  # the /items endpoints

app = FastAPI(title="garage-ebay API")  # title shows at the top of /docs
app.include_router(items.router)  # each new group of endpoints is added with one line like this

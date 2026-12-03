"""The FastAPI app: the entry point the server loads. Run locally with: uv run fastapi dev

DEVELOPER NOTICE: the big-picture ideas behind this file
--------------------------------------------------------
App vs server. `app` is our application: it knows the endpoints. A separate server
program (Uvicorn, started by `fastapi dev`) listens on a port (8000), receives each HTTP
request and hands it to `app`. You never call `app` yourself.

Routers. Endpoints are grouped by topic in routes/ (items now; photos and orders later).
Each group is plugged in here with one include_router line, so this file stays short.

`fastapi dev` finds `app` through [tool.fastapi] in pyproject.toml, and restarts the
server whenever you save a file.
"""

from fastapi import FastAPI
# What: FastAPI's application class.
# Used for: creating `app`, which the server runs.
# Why: FastAPI validates requests from type hints and generates the /docs page.

from garage_ebay.routes import items
# What: the /items endpoints.
# Used for: plugged into the app below.
# Why: each group of endpoints lives in its own file under routes/.

app = FastAPI(title="garage-ebay API")
# What: the application object.
# Used for: `fastapi dev` serves it at http://localhost:8000.
# Why: title shows at the top of the /docs page.

app.include_router(items.router)
# What: adds the /items endpoints to the app.
# Used for: without this line, /items/scan would return 404.
# Why: new endpoint groups (photos, orders) are added with one line like this.

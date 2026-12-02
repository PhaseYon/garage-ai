"""The FastAPI app: the entry point the server loads. Run locally with: uv run fastapi dev

`fastapi dev` finds `app` through [tool.fastapi] in pyproject.toml.
"""

# What: FastAPI's application class.
# Used for: creating `app`, which the server runs.
# Why: FastAPI validates requests from type hints and generates the /docs page.
from fastapi import FastAPI

# What: the /items endpoints.
# Used for: plugged into the app below.
# Why: each group of endpoints lives in its own file under routes/.
from garage_ebay.routes import items

# What: the application object.
# Used for: `fastapi dev` serves it at http://localhost:8000.
# Why: title shows at the top of the /docs page.
app = FastAPI(title="garage-ebay API")

# What: adds the /items endpoints to the app.
# Used for: without this line, /items/scan would return 404.
# Why: new endpoint groups (photos, orders) are added with one line like this.
app.include_router(items.router)

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from garage_ebay.routes import categories, exports, items, photos, preferences, research
from garage_ebay.services.items import ItemRuleError

app = FastAPI(title="garage-ebay API")

for module in (items, photos, research, exports, categories, preferences):
    app.include_router(module.router)


@app.exception_handler(ItemRuleError)
def item_rule_error(_: Request, error: ItemRuleError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(error)})

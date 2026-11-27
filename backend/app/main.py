from typing import Any

from fastapi import FastAPI
from pydantic import TypeAdapter

from app.api.v1 import api_router
from app.core.config import settings
from app.core.lifespan import lifespan
from app.realtime.ws import router as ws_router
from app.schemas.events import ServerEvent


class ChatAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        schema = super().openapi()
        components = schema["components"]["schemas"]
        if "ServerEvent" not in components:
            union = TypeAdapter(ServerEvent).json_schema(
                ref_template="#/components/schemas/{model}", mode="serialization"
            )
            components.update(union.pop("$defs", {}))
            components["ServerEvent"] = union
        return schema


app = ChatAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

app.include_router(api_router, prefix=settings.API_V1_STR)
app.include_router(ws_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}

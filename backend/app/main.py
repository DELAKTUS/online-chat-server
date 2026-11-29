from typing import Any

from fastapi import FastAPI

from app.api.internal import router as internal_router
from app.api.v1 import api_router
from app.core.config import settings
from app.core.lifespan import lifespan
from app.realtime.ws import router as ws_router
from app.schemas.events import client_message_adapter, server_event_adapter


class ChatAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        schema = super().openapi()
        components = schema["components"]["schemas"]
        for name, adapter in (
            ("ServerEvent", server_event_adapter),
            ("ClientMessage", client_message_adapter),
        ):
            if name not in components:
                union = adapter.json_schema(
                    ref_template="#/components/schemas/{model}", mode="serialization"
                )
                components.update(union.pop("$defs", {}))
                components[name] = union
        return schema


app = ChatAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

app.include_router(api_router, prefix=settings.API_V1_STR)
app.include_router(ws_router)
app.include_router(internal_router, prefix="/internal/xmpp", include_in_schema=False)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}

"""Two bundled synthetic services with no external integrations or persistence."""

from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Path, Query

from .http_support import install_handlers
from .models import (
    MAX_ITEM_ID,
    Catalog,
    CatalogItem,
    EchoRequest,
    EchoResponse,
    NoQuery,
    UpstreamHealth,
)

_ITEMS = (
    {"id": 1, "name": "Demo notebook"},
    {"id": 2, "name": "Demo pencil"},
)


def no_query_parameters(query: Annotated[NoQuery, Query()]) -> None:
    """Synthetic upstream routes accept no query parameters."""


def create_upstream_app(kind: Literal["catalog", "echo"]) -> FastAPI:
    if kind not in ("catalog", "echo"):
        raise ValueError("Choose the catalog or echo demonstration service.")
    app = FastAPI(
        title=f"Project 020 synthetic {kind} upstream",
        redirect_slashes=False,
        dependencies=[Depends(no_query_parameters)],
    )
    install_handlers(app)

    @app.get("/health", response_model=UpstreamHealth)
    def health():
        return {"status": "ok", "service": kind}

    if kind == "catalog":

        @app.get("/catalog", response_model=Catalog)
        def catalog():
            return {"items": [dict(item) for item in _ITEMS]}

        @app.get("/catalog/{item_id}", response_model=CatalogItem)
        def catalog_item(item_id: Annotated[int, Path(ge=1, le=MAX_ITEM_ID)]):
            for item in _ITEMS:
                if item["id"] == item_id:
                    return dict(item)
            raise HTTPException(404, "Catalog item not found.")
    else:

        @app.post("/echo", response_model=EchoResponse)
        def echo(data: EchoRequest):
            return {"message": data.message}

    return app

"""Small strict contracts for the two synthetic upstream services."""

from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    model_validator,
)

MAX_ITEM_ID = 1_000_000


def printable_text(value: str) -> str:
    if not value.isprintable() or not value.strip():
        raise ValueError("Use nonempty printable text.")
    return value


def trim_message(value):
    if not isinstance(value, str) or not value.isprintable():
        raise ValueError("Use a printable text message.")
    return value.strip()


Message = Annotated[
    StrictStr, Field(min_length=1, max_length=500), AfterValidator(printable_text)
]
ItemName = Annotated[
    StrictStr, Field(min_length=1, max_length=100), AfterValidator(printable_text)
]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoQuery(APIModel):
    """None of the configured routes accepts query parameters."""


class CatalogItem(APIModel):
    id: Annotated[StrictInt, Field(ge=1, le=MAX_ITEM_ID)]
    name: ItemName


class Catalog(APIModel):
    items: Annotated[list[CatalogItem], Field(max_length=10)]

    @model_validator(mode="after")
    def unique_ids(self):
        if len({item.id for item in self.items}) != len(self.items):
            raise ValueError("Catalog identifiers must be unique.")
        return self


class EchoRequest(APIModel):
    message: Annotated[Message, BeforeValidator(trim_message)]


class EchoResponse(APIModel):
    message: Message


class Health(APIModel):
    status: Literal["ok"]


class UpstreamHealth(Health):
    service: Literal["catalog", "echo"]


class ErrorDetail(APIModel):
    code: str
    message: str


class ErrorResponse(APIModel):
    error: ErrorDetail

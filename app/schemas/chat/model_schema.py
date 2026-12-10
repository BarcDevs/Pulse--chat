from pydantic import BaseModel


class ModelRef(BaseModel):
    provider: str
    model: str


class ModelInfoOut(BaseModel):
    primary: ModelRef
    fallback: ModelRef | None

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str


class InfoResponse(BaseModel):
    service: str
    version: str
    status: str

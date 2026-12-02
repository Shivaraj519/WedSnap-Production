from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str


class DatabaseHealthResponse(BaseModel):
    database: str
    tables_found: int


class StorageHealthResponse(BaseModel):
    storage: str
    bucket: str
    public: bool
from pydantic import BaseModel
from typing import List, Optional

class DocumentBase(BaseModel):
    title: str
    description: str
    order: int

class DocumentResponse(DocumentBase):
    id: int
    class Config:
        from_attributes = True

class ProgressUpdate(BaseModel):
    document_id: int
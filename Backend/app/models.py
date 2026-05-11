from sqlalchemy import Column, String, Boolean, ForeignKey, Integer, Table
from sqlalchemy.orm import relationship
from .database import Base
import uuid
from sqlalchemy.dialects.postgresql import UUID # O usa String si prefieres SQLite simple

# Tabla intermedia para el progreso: Relaciona Usuarios con Documentos
user_documents = Table(
    "user_documents",
    Base.metadata,
    Column("user_id", ForeignKey("user.id"), primary_key=True),
    Column("document_id", ForeignKey("document.id"), primary_key=True),
)

class Document(Base):
    __tablename__ = "document"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(String)
    content_url = Column(String) # Link al PDF o texto largo
    order = Column(Integer)      # Para saber cuál va primero

class User(Base): # Esto extiende lo que ya hicimos con FastAPI-Users
    __tablename__ = "user"
    id = Column(String, primary_key=True) # UUID como string para simplicidad
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    is_active = Column(Boolean, default=True)
    
    # Relación: Qué documentos ha leído este usuario
    read_documents = relationship(
        "Document", 
        secondary=user_documents, 
        backref="read_by_users"
    )
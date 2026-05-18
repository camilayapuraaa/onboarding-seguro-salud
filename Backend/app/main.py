import uuid
from typing import AsyncGenerator, List

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from fastapi_users import FastAPIUsers, schemas
from fastapi_users.authentication import (
    AuthenticationBackend,
    BearerTransport,
    JWTStrategy,
)
from fastapi_users.authentication import CookieTransport
from fastapi_users.db import SQLAlchemyBaseUserTableUUID
from fastapi_users.manager import BaseUserManager, UUIDIDMixin

from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase

from pydantic import BaseModel

from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    String,
    Table,
    select,
)

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)

# =========================================================
# 1. CONFIGURACIÓN APP
# =========================================================

app = FastAPI(
    title="Onboarding Seguro de Salud"
)

# =========================================================
# 2. CONFIGURACIÓN CORS
# =========================================================

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=origins,

#     # IMPORTANTE:
#     # NO usar "*" con credentials=True
#     allow_credentials=True,

#     allow_methods=["*"],
#     allow_headers=["*"],

#     # headers expuestos al frontend
#     expose_headers=["Authorization"],
# )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Permite todo por ahora para testear
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"] # Esto es clave para que Axios vea la respuesta
)

# =========================================================
# 3. BASE DE DATOS
# =========================================================

DATABASE_URL = "sqlite+aiosqlite:///./onboarding.db"
SECRET = "TU_CLAVE_SECRETA_SUPER_SEGURA"


class Base(DeclarativeBase):
    pass


engine = create_async_engine(
    DATABASE_URL,
    echo=True,
)

async_session_maker = async_sessionmaker(
    engine,
    expire_on_commit=False,
)


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        yield session


# =========================================================
# 4. TABLA RELACIÓN USER <-> DOCUMENTS
# =========================================================

user_documents = Table(
    "user_documents",
    Base.metadata,
    Column(
        "user_id",
        ForeignKey("user.id"),
        primary_key=True,
    ),
    Column(
        "document_id",
        ForeignKey("documents.id"),
        primary_key=True,
    ),
)

# =========================================================
# 5. MODELOS
# =========================================================

class User(SQLAlchemyBaseUserTableUUID, Base):
    __tablename__ = "user"

    read_documents: Mapped[List["Document"]] = relationship(
        secondary=user_documents,
        back_populates="read_by_users",
        lazy="selectin",
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    title: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    order: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    read_by_users: Mapped[List[User]] = relationship(
        secondary=user_documents,
        back_populates="read_documents",
    )

# =========================================================
# 6. USER DATABASE
# =========================================================

async def get_user_db(
    session: AsyncSession = Depends(get_async_session),
):
    yield SQLAlchemyUserDatabase(session, User)

# =========================================================
# 7. ESQUEMAS USER
# =========================================================

class UserRead(schemas.BaseUser[uuid.UUID]):
    pass


class UserCreate(schemas.BaseUserCreate):
    pass


class UserUpdate(schemas.BaseUserUpdate):
    pass

# =========================================================
# 8. ESQUEMAS DOCUMENTOS
# =========================================================

class DocumentResponse(BaseModel):
    id: int
    title: str
    content: str
    order: int

    class Config:
        from_attributes = True


class ProgressUpdate(BaseModel):
    document_id: int

# =========================================================
# 9. USER MANAGER
# =========================================================

class UserManager(
    UUIDIDMixin,
    BaseUserManager[User, uuid.UUID],
):
    reset_password_token_secret = SECRET
    verification_token_secret = SECRET

    async def on_after_register(
        self,
        user: User,
        request=None,
    ):
        print(f"Usuario registrado: {user.email}")


async def get_user_manager(
    user_db=Depends(get_user_db),
):
    yield UserManager(user_db)

# =========================================================
# 10. JWT AUTH
# =========================================================





# cookie_transport = CookieTransport(
#     cookie_name="fastapiusers", 
#     cookie_max_age=3600,
#     cookie_httponly=True, # Por seguridad
#     cookie_samesite="lax"
# )
def get_jwt_strategy() -> JWTStrategy:
    return JWTStrategy(
        secret=SECRET,
        lifetime_seconds=3600,
    )

bearer_transport = BearerTransport(
    tokenUrl="/auth/jwt/login"
)
auth_backend = AuthenticationBackend(
    name="jwt",
    transport=bearer_transport,
    get_strategy=get_jwt_strategy,
)

# # 2. Ahora sí podemos usar 'cookie_transport' porque ya existe
# auth_backend = AuthenticationBackend(
#     name="jwt",
#     transport=cookie_transport,
#     get_strategy=get_jwt_strategy,
# )

# =========================================================
# 11. FASTAPI USERS
# =========================================================

fastapi_users = FastAPIUsers[User, uuid.UUID](
    get_user_manager,
    [auth_backend],
)

current_active_user = fastapi_users.current_user(
    active=True
)

current_superuser = fastapi_users.current_user(
    active=True,
    superuser=True,
)

# =========================================================
# 12. RUTAS AUTH
# =========================================================

app.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix="/auth/jwt",
    tags=["auth"],
)

app.include_router(
    fastapi_users.get_register_router(
        UserRead,
        UserCreate,
    ),
    prefix="/auth",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/auth/users", # <-- Esto hará que la URL sea /auth/users/me
    tags=["users"],
)

# =========================================================
# 13. STARTUP
# =========================================================

@app.on_event("startup")
async def on_startup():

    async with engine.begin() as conn:
        await conn.run_sync(
            Base.metadata.create_all
        )

# =========================================================
# 14. ROOT
# =========================================================

@app.get("/")
async def root():
    return {
        "message": "API funcionando correctamente"
    }

# =========================================================
# 15. DOCUMENTOS
# =========================================================

@app.get(
    "/documents",
    response_model=List[DocumentResponse],
)
async def get_documents(
    db: AsyncSession = Depends(get_async_session),
):

    result = await db.execute(
        select(Document).order_by(Document.order)
    )

    documents = result.scalars().all()

    return documents

# =========================================================
# 16. MARCAR COMO LEÍDO
# =========================================================

@app.post("/documents/read")
async def mark_document_as_read(
    update: ProgressUpdate,
    user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_async_session),
):

    result = await db.execute(
        select(Document).where(
            Document.id == update.document_id
        )
    )

    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(
            status_code=404,
            detail="Documento no encontrado",
        )

    if doc not in user.read_documents:
        user.read_documents.append(doc)

    db.add(user)

    await db.commit()

    return {
        "message": "Documento marcado como leído"
    }

# =========================================================
# 17. PROGRESO
# =========================================================

@app.get("/me/progress")
async def get_my_progress(
    user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_async_session),
):

    total_result = await db.execute(
        select(Document)
    )

    total_docs = len(
        total_result.scalars().all()
    )

    read_count = len(user.read_documents)

    return {
        "read_count": read_count,
        "total_count": total_docs,
        "completed": read_count == total_docs,
    }

# =========================================================
# 18. ADMIN CREATE USER
# =========================================================

@app.post(
    "/admin/create-user",
    tags=["admin"],
)
async def admin_create_user(
    user_data: UserCreate,
    admin: User = Depends(current_superuser),
    user_manager: UserManager = Depends(
        get_user_manager
    ),
):

    try:

        created_user = await user_manager.create(
            user_data,
            safe=True,
        )

        return {
            "status": "success",
            "user_email": created_user.email,
        }

    except Exception as e:

        raise HTTPException(
            status_code=400,
            detail=str(e),
        )

# =========================================================
# 19. ADMIN GET USERS
# =========================================================

@app.get(
    "/admin/users",
    response_model=List[UserRead],
    tags=["admin"],
)
async def get_all_users(
    admin: User = Depends(current_superuser),
    db: AsyncSession = Depends(get_async_session),
):

    result = await db.execute(
        select(User)
    )

    users = result.scalars().all()

    return users


# =========================================================
# 20. ADMIN DELETE USER
# =========================================================

@app.delete(
    "/admin/users/{user_id}",
    tags=["admin"],
)
async def delete_user(
    user_id: uuid.UUID,
    admin: User = Depends(current_superuser),
    db: AsyncSession = Depends(get_async_session),
):

    result = await db.execute(
        select(User).where(User.id == user_id)
    )

    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Usuario no encontrado",
        )

    await db.delete(user)

    await db.commit()

    return {
        "status": "success",
        "message": "Usuario eliminado",
    }

from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings
from sqlalchemy import String, create_engine, select, Numeric
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
import uvicorn
from typing import Optional

class BaseEntity(DeclarativeBase):
    pass

class Productos(BaseEntity):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(100))
    descripcion: Mapped[str] = mapped_column(String(255))
    precio: Mapped[Decimal] = mapped_column(Numeric(precision=10, scale=2))
    stock: Mapped[int] = mapped_column()
    categoria: Mapped[str | None] = mapped_column(String(50), nullable=True)

    def __repr__(self) -> str:
        return (f"Productos(id={self.id!r}, nombre={self.nombre!r}, descripcion={self.descripcion!r}, "
            f"precio={self.precio!r}, "
            f"stock={self.stock!r}, "
            f"categoria={self.categoria!r})")
    
class InfoProductoRequest(BaseModel):
    nombre: str
    descripcion: str
    precio: Decimal = Field(..., gt=0, decimal_places=2)
    stock: int = Field(..., ge=0)
    categoria: Optional[str] = None

class InfoProductoDTO(BaseModel):
    id: int
    nombre: str
    descripcion: str
    precio: Decimal
    stock: int
    categoria: str | None = None

class ListaProductosResponse(BaseModel):
    productos: list[InfoProductoDTO]

def entity_to_dto(producto: Productos) -> InfoProductoDTO:
    return InfoProductoDTO(
        id=producto.id,
        nombre=producto.nombre,
        descripcion=producto.descripcion,
        precio=producto.precio,
        stock=producto.stock,
        categoria=producto.categoria
    )

class APPSettings(BaseSettings):
    DATABASE_URL: str = "sqlite:///productos.db" # local
    root_path: str = ""

    class Config:
        env_file = "almacen.env"

settings = APPSettings()

# echo true muestra en consola las consultas que se ejecutan
db_engine = create_engine(settings.DATABASE_URL, echo=True)

def crea_db_tables():
    BaseEntity.metadata.create_all(db_engine)

def get_db_session():
    with Session(db_engine) as session:
        yield session

@asynccontextmanager
async def lifespan(_: FastAPI):
    # Inicio
    crea_db_tables()
    yield
    # Final
    pass

app = FastAPI(lifespan=lifespan, root_path=APPSettings().root_path, docs_url="/")

@app.get("/productos")
def lista_productos(session: Session = Depends(get_db_session)) -> ListaProductosResponse:
    query = select(Productos).order_by(Productos.nombre)
    productos_db = session.scalars(query).all()
    productos_dtos = [entity_to_dto(p) for p in productos_db]
    return ListaProductosResponse(productos=productos_dtos)

@app.post("/productos")
def crea_producto(info_producto: InfoProductoRequest, session: Session = Depends(get_db_session)) -> InfoProductoDTO:
    new_producto = Productos(
        nombre=info_producto.nombre,
        descripcion=info_producto.descripcion,
        precio=info_producto.precio,
        stock=info_producto.stock,
        categoria=info_producto.categoria
    )
    session.add(new_producto)
    session.commit()
    return entity_to_dto(new_producto)

@app.get("/productos/{producto_id}")
def info_producto(producto_id: int, session: Session = Depends(get_db_session)) -> InfoProductoDTO:
    producto_db = session.scalars(select(Productos).where(Productos.id == producto_id)).one_or_none()
    if producto_db is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return entity_to_dto(producto_db)

@app.delete("/productos/{producto_id}")
def borra_producto(producto_id: int, session: Session = Depends(get_db_session)):
    producto_db = session.scalars(select(Productos).where(Productos.id == producto_id)).one_or_none()
    if producto_db is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    session.delete(producto_db)
    session.commit()

@app.put("/productos/{producto_id}")
def actualiza_producto(producto_id: int, info_producto: InfoProductoRequest, session: Session = Depends(get_db_session)) -> InfoProductoDTO:
    producto_db = session.scalars(select(Productos).where(Productos.id == producto_id)).one_or_none()
    if producto_db is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    
    producto_db.nombre = info_producto.nombre
    producto_db.descripcion = info_producto.descripcion
    producto_db.precio = info_producto.precio
    producto_db.stock = info_producto.stock
    producto_db.categoria = info_producto.categoria

    session.commit()
    return entity_to_dto(producto_db)

if __name__ == "__main__":
    # import entities to init
    uvicorn.run("app:app", port=1234, reload=True) # reload true para que se reinicie el servidor al hacer cambios en el código, modo DEV
     
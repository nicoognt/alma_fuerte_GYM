from sqlmodel import Session, SQLModel, create_engine
from typing import Annotated
from fastapi import Depends
import os
from dotenv import load_dotenv

load_dotenv()

# Si existe DATABASE_URL (en Render), usa PostgreSQL. Si no (en tu PC), usa SQLite.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///database.db")

# SQLAlchemy exige "postgresql://", pero algunos servicios entregan "postgres://"
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
    )
else:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,  # Verifica que la conexión siga viva antes de consultar
        pool_recycle=300,    # Renueva conexiones viejas (clave para bases serverless como Neon)
    )
def crear_tablas():                                                       # Crea las tablas de la BD
    SQLModel.metadata.create_all(engine)
    
def get_session():
    with Session(engine) as session:                                      # Mantiene una sesión encendida para que guarde en memoria y haga commit
        yield session
        
SessionDep = Annotated[Session, Depends(get_session)]
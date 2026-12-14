from sqlmodel import Session, SQLModel, create_engine
from typing import Annotated
from fastapi import Depends

sqlite_file_name = "practica.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"
args = {"check_same_thread": False}                                       # Acciones en varios hilos a la vez
engine = create_engine(sqlite_url, connect_args=args)                     # El que mantendrá las conexiones activas

def crear_tablas():                                                       # Crea las tablas de la BD
    SQLModel.metadata.create_all(engine)
    
def get_session():
    with Session(engine) as session:                                      # Mantiene una sesión encendida para que guarde en memoria y haga commit
        yield session
        
SessionDep = Annotated[Session, Depends(get_session)]
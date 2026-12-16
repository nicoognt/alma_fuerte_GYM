from sqlmodel import select, desc, or_, col
from database import crear_tablas, SessionDep
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from models import Socio, Pago
from typing import Annotated
from datetime import date
from dateutil.relativedelta import relativedelta
from starlette.middleware.sessions import SessionMiddleware
import os
from dotenv import load_dotenv

load_dotenv()
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASS = os.getenv("ADMIN_PASS", "almafuerte2026")
SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("Falta definir SECRET_KEY en el .env")

@asynccontextmanager
async def lifespan(app: FastAPI):
    crear_tablas()
    yield

"""Inicio de aplicación"""
app = FastAPI(title="Alma Fuerte GYM", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")

"""Directorio de los HTML"""
templates = Jinja2Templates(directory="templates")
def formato_pesos(valor: float) -> str:
    return f"${valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

templates.env.filters["pesos"] = formato_pesos

@app.middleware("http")
async def verificar_login(request: Request, call_next):
    """Middleware encargado de verificar que alguien está logueado antes de usar las rutas"""
    rutas_libres = ["/login", "/static"]
    if not any(request.url.path.startswith(r) for r in rutas_libres):
        if not request.session.get("logueado"):
            return RedirectResponse(url="/login", status_code=303)
    return await call_next(request)
app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    max_age=60 * 60 * 24 * 7,
)

@app.get("/login", include_in_schema=False)
def vista_login(request: Request):
    if request.session.get("logueado"):
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(request=request, name="login.html")

@app.post("/login", include_in_schema=False)
def procesar_login(request: Request, usuario: Annotated[str, Form()], password: Annotated[str, Form()]):
    """Revisa los datos de campo ingresados para saber si es un usuario"""
    if usuario == ADMIN_USER and password == ADMIN_PASS:
        request.session["logueado"] = True
        return RedirectResponse(url="/", status_code=303)
    
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"error": "Usuario o contraseña incorrectos"},
        status_code=401,
    )

@app.get("/logout", include_in_schema=False)
def logout(request: Request):
    """Borra el diccionario de request para eliminar las cookies"""
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)

@app.get("/", include_in_schema=False)
def home(request: Request, session: SessionDep, busqueda: str | None = None, filtro: str = "todos"):
    """Renderizado de la pantalla principal: lista de socios, barra de búsqueda y ventanas de Socios/Pagos"""
    consulta = select(Socio)
    if busqueda:
        consulta = consulta.where(or_(col(Socio.nombre).contains(busqueda),
                                      col(Socio.apellido).contains(busqueda),
                                      col(Socio.dni).contains(busqueda)))
    if filtro == "activos":
        consulta = consulta.where(Socio.activo == True)
    elif filtro == "inactivos":
        consulta = consulta.where(Socio.activo == False)
    
    consulta = consulta.order_by(Socio.apellido, Socio.nombre)
    socios = session.exec(consulta).all()
    
    if filtro == "vencida":
        socios = [s for s in socios if s.activo and s.estado_cuota == "Vencida"]
    elif filtro == "por_vencer":
        socios = [s for s in socios if s.activo and s.estado_cuota == "Por vencer"]
        
    por_vencer = [s for s in socios if s.activo and s.estado_cuota == "Por vencer"]
    vencidas = [s for s in socios if s.activo and s.estado_cuota == "Vencida"]
    return templates.TemplateResponse(request,
                                      "home.html",
                                      {"socios": socios, "por_vencer": por_vencer, "vencidas": vencidas, "busqueda": busqueda, "filtro": filtro})
    
@app.get("/nuevo-socio", include_in_schema=False)
def devolver_formulario(request: Request):
    """Renderizado de la ficha para crear un socio nuevo"""
    return templates.TemplateResponse(request, "nuevo_socio.html")

@app.post("/nuevo-socio", include_in_schema=False)
def agregar_socio(request: Request,
                  nombre: Annotated[str, Form()],
                  apellido: Annotated[str, Form()],
                  dni: Annotated[str, Form()],
                  session: SessionDep,
                  telefono: Annotated[str | None, Form()] = None,
                  observacion: Annotated[str | None, Form()] = None):
    """Creador del nuevo socio a partir del formulario anterior"""
    if not dni.isdigit():
        return templates.TemplateResponse(request, "nuevo_socio.html", {"error": "El DNI debe contener solo números"})
    if telefono:
        tel_limpio = telefono.replace("-", "").replace(" ", "").replace("+", "")
        if not tel_limpio.isdigit():
            return templates.TemplateResponse(request, "nuevo_socio.html", {"error": "El teléfono debe contener números, guiones, espacios y/o '+'"})
    db_socio = session.exec(select(Socio).where(Socio.dni == dni)).first()
    
    if db_socio:
        return templates.TemplateResponse(request, "nuevo_socio.html", {"error": f"Ya existe un socio con el DNI {dni}"})
    
    miembro = Socio(nombre=nombre, apellido=apellido, telefono=telefono, dni=dni, observacion=observacion)
    session.add(miembro)
    session.commit()
    session.refresh(miembro)
    
    return templates.TemplateResponse(request, "nuevo_socio.html", {"exito": f"Socio {miembro.nombre} agregado con éxito"})

@app.get("/socios/{socio_id}", include_in_schema=False)
def detalle_socio(socio_id: int, request: Request, session: SessionDep):
    """Renderizado de la ficha individual de cada socio"""
    socio = session.get(Socio, socio_id)
    if not socio:
        raise HTTPException(status_code=404, detail="Socio no encontrado")
    hoy = date.today()
    return templates.TemplateResponse(request, "detalle_socio.html", {"socio": socio, "hoy": hoy})


@app.post("/socios/{socio_id}/cambiar-estado", include_in_schema=False)
def cambiar_estado_socio(socio_id: int, session: SessionDep):
    """Cambio del estado de un socio a través de la interfaz"""
    miembro = session.get(Socio, socio_id)
    if miembro:
        miembro.activo = not miembro.activo
        session.add(miembro)
        session.commit()
    return RedirectResponse(url="/", status_code=303)

@app.get("/socios/{socio_id}/editar", include_in_schema=False)
def formulario_editar_socio(socio_id: int, request: Request, session: SessionDep):
    """Renderizado del panel para editar los datos de un socio"""
    socio = session.get(Socio, socio_id)
    if not socio:
        raise HTTPException(status_code=404, detail="Socio no encontrado")
    return templates.TemplateResponse(request, "editar_socio.html", {"socio": socio})

@app.post("/socios/{socio_id}/editar", include_in_schema=False)
def editar_socio(
    request: Request,
    socio_id: int,
    session: SessionDep,
    nombre: Annotated[str, Form()],
    apellido: Annotated[str, Form()],
    dni: Annotated[str, Form()],
    telefono: Annotated[str | None, Form()] = None,
    observacion: Annotated[str | None, Form()] = None
):
    """Datos enviados desde la interfaz para editar un socio"""
    socio = session.get(Socio, socio_id)
    if not socio:
        return RedirectResponse(url="/", status_code=303)
    socio_extra = session.exec(select(Socio).where(Socio.dni == dni, Socio.id != socio_id)).first()
    if socio_extra:
        return templates.TemplateResponse(request, "editar_socio.html", {"socio": socio, "error": "El DNI ingresado ya existe dentro de los usuarios registrados."})
    
    if not dni.isdigit():
          return templates.TemplateResponse(request, "editar_socio.html", {"socio": socio, "error": "El DNI debe contener solo números"})
    if telefono:
        tel_limpio = telefono.replace("-", "").replace(" ", "").replace("+", "")
        if not tel_limpio.isdigit():
            return templates.TemplateResponse(request, "editar_socio.html", {"socio": socio, "error": "El teléfono debe contener números, guiones, espacios y/o '+'"})
    
    socio.nombre = nombre
    socio.apellido = apellido
    socio.dni = dni
    socio.telefono = telefono
    socio.observacion = observacion
    
    session.add(socio)
    session.commit()
    return RedirectResponse(url="/", status_code=303)

@app.post("/socios/{socio_id}/eliminar", include_in_schema=False)
def eliminar_socio(socio_id: int, session: SessionDep):
    """Búsqueda y eliminación de un socio y sus pagos"""
    socio_objetivo = session.get(Socio, socio_id)
    if socio_objetivo:
        session.delete(socio_objetivo)
        session.commit()
    return RedirectResponse(url="/", status_code=303)
        
@app.get("/pagos", include_in_schema=False)
def mostrar_pagos(request: Request, session: SessionDep):
    """Renderizado de la tabla con los pagos"""
    pagos = session.exec(select(Pago).order_by(desc(Pago.fecha_pago), desc(Pago.id))).all()
    fecha_hoy = date.today()
    return templates.TemplateResponse(request, "pagos.html", {"pagos": pagos, "hoy": fecha_hoy})

@app.get("/nuevo-pago", include_in_schema=False)
def formulario_nuevo_pago(request: Request, session: SessionDep, socio_id: int | None = None):
    """Renderizado de la ficha para registrar un pago"""
    socios = session.exec(select(Socio).where(Socio.activo == True).order_by(Socio.apellido, Socio.nombre)).all()
    hoy = date.today()
    return templates.TemplateResponse(request, "nuevo_pago.html", {"socios": socios, "hoy": hoy, "socio_id": socio_id})

@app.post("/nuevo-pago", include_in_schema=False)
def registrar_pago(session: SessionDep,
                   socio_id: Annotated[int, Form()],
                   monto: Annotated[float, Form()],
                   fecha_pago: Annotated[date, Form()]
):
    """Creación y registro de un pago"""
    fecha_vencimiento = fecha_pago + relativedelta(months=1)
    pago_realizado = Pago(socio_id=socio_id,
                          monto=monto,
                          fecha_pago=fecha_pago,
                          fecha_vencimiento=fecha_vencimiento)
    
    session.add(pago_realizado)
    session.commit()
    return RedirectResponse(url="/pagos", status_code=303)

@app.post("/pagos/{pago_id}/eliminar", include_in_schema=False)
def eliminar_pago(pago_id: int, session: SessionDep):
    """Búsqueda y eliminación de un pago específico"""
    pago_objetivo = session.get(Pago, pago_id)
    if pago_objetivo:
        session.delete(pago_objetivo)
        session.commit()
    
    return RedirectResponse(url="/pagos", status_code=303)
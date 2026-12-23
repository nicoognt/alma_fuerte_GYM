from sqlmodel import select, desc, or_, col
from database import crear_tablas, SessionDep
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from models import Socio, Pago, FormaPago, DetallePago
from typing import Annotated
from datetime import date
from dateutil.relativedelta import relativedelta
from starlette.middleware.sessions import SessionMiddleware
import os
import secrets
from dotenv import load_dotenv

load_dotenv()

def obtener_env(nombre: str) -> str:
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(f"Falta definir {nombre} en las variables de entorno")
    return valor

ADMIN_USER = obtener_env("ADMIN_USER")
ADMIN_PASS = obtener_env("ADMIN_PASS")
SECRET_KEY = obtener_env("SECRET_KEY")

if not ADMIN_USER or not ADMIN_PASS or not SECRET_KEY:
    raise RuntimeError("Faltan definir ADMIN_USER, ADMIN_PASS o SECRET_KEY en las variables de entorno")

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
    rutas_libres = ["/login", "/static/"]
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
    if secrets.compare_digest(usuario.encode("utf-8"), ADMIN_USER.encode("utf-8")) and secrets.compare_digest(password.encode("utf-8"), ADMIN_PASS.encode("utf-8")):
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

def generar_resumen(socios):
    """Función auxiliar usada para generar los números de socios en los distintos estados"""
    resumen: dict = {"total": len(socios),
                     "activos": 0,
                     "inactivos": 0,
                     "al_dia": 0,
                     "por_vencer": 0,
                     "vencidos": 0,
                     "sin_pagos": 0,
                     "ptj_activos": 0,
                     "ptj_inactivos": 0,
                     "ptj_al_dia": 0,
                     "ptj_por_vencer": 0,
                     "ptj_vencidos": 0,
                     "ptj_sin_pagos": 0,
                    }
    for s in socios:
        if s.activo:
            resumen["activos"] += 1
            estado = s.estado_cuota
            if estado == "Al día":
                resumen["al_dia"] += 1
            elif estado == "Por vencer":
                resumen["por_vencer"] += 1
            elif estado == "Vencida":
                resumen["vencidos"] += 1
            else:
                resumen["sin_pagos"] += 1
        else:
            resumen["inactivos"] += 1
    
    if resumen["total"] > 0:
        resumen["ptj_activos"] = round(resumen["activos"] / resumen["total"] * 100)
        resumen["ptj_inactivos"] = round(resumen["inactivos"] / resumen["total"] * 100)
    
    if resumen["activos"] > 0:
        resumen["ptj_al_dia"] = round(resumen["al_dia"] / resumen["activos"] * 100)
        resumen["ptj_por_vencer"] = round(resumen["por_vencer"] / resumen["activos"] * 100)
        resumen["ptj_vencidos"] = round(resumen["vencidos"] / resumen["activos"] * 100)
        resumen["ptj_sin_pagos"] = round(resumen["sin_pagos"] / resumen["activos"] * 100)
    
    return resumen

@app.get("/", include_in_schema=False)
def home(request: Request, session: SessionDep, busqueda: str | None = None, filtro: str = "todos"):
    """Renderizado de la pantalla principal: lista de socios, barra de búsqueda y ventanas de Socios/Pagos"""
    consulta = select(Socio)
    if busqueda:
        consulta = consulta.where(or_(col(Socio.nombre).ilike(f"%{busqueda.strip()}%"),
                                      col(Socio.apellido).ilike(f"%{busqueda.strip()}%"),
                                      col(Socio.dni).ilike(f"%{busqueda.strip()}%")))
    if filtro == "activos":
        consulta = consulta.where(Socio.activo == True)
    elif filtro == "inactivos":
        consulta = consulta.where(Socio.activo == False)
    
    consulta = consulta.order_by(Socio.apellido, Socio.nombre)
    socios = session.exec(consulta).all()
    lista_total = session.exec(select(Socio)).all()
    resumen: dict = generar_resumen(lista_total)
    
    if filtro == "vencida":
        socios = [s for s in socios if s.activo and s.estado_cuota == "Vencida"]
    elif filtro == "por_vencer":
        socios = [s for s in socios if s.activo and s.estado_cuota == "Por vencer"]
        
    return templates.TemplateResponse(request,
                                      "home.html",
                                      {"socios": socios, "busqueda": busqueda, "filtro": filtro, "resumen": resumen})
    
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
    nombre = nombre.strip()
    apellido = apellido.strip()
    dni = dni.strip()
    telefono = (telefono or "").strip() or None
    observacion = (observacion or "").strip() or None
    if not dni.isdigit():
        return templates.TemplateResponse(request, "nuevo_socio.html", {"error": "El DNI debe contener solo números"})
    if len(dni) != 7 and len(dni) != 8:
        return templates.TemplateResponse(request, "nuevo_socio.html", {"error": "El DNI no tiene la cantidad correcta de dígitos"})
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
    nombre = nombre.strip()
    apellido = apellido.strip()
    dni = dni.strip()
    telefono = (telefono or "").strip() or None
    observacion = (observacion or "").strip() or None
    socio = session.get(Socio, socio_id)
    if not socio:
        return RedirectResponse(url="/", status_code=303)
    socio_extra = session.exec(select(Socio).where(Socio.dni == dni, Socio.id != socio_id)).first()
    if socio_extra:
        return templates.TemplateResponse(request, "editar_socio.html", {"socio": socio, "error": "El DNI ingresado ya existe dentro de los usuarios registrados."})
    
    if not dni.isdigit():
          return templates.TemplateResponse(request, "editar_socio.html", {"socio": socio, "error": "El DNI debe contener solo números"})
    if len(dni) != 7 and len(dni) != 8:
        return templates.TemplateResponse(request, "editar_socio.html", {"error": "El DNI no tiene la cantidad correcta de dígitos", "socio": socio})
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
    socio_seleccionado = session.get(Socio, socio_id) if socio_id else None
    hoy = date.today()
    return templates.TemplateResponse(request, "nuevo_pago.html", {"socios": socios, "hoy": hoy, "socio_seleccionado": socio_seleccionado, "formas_pago": list(FormaPago)})

@app.post("/nuevo-pago", include_in_schema=False)
def registrar_pago(request: Request,
                   session: SessionDep,
                   socio_id: Annotated[int, Form()],
                   forma_pago: Annotated[str, Form()],
                   monto: Annotated[float, Form()],
                   fecha_pago: Annotated[date, Form()],
                   forma_pago_2: Annotated[str | None, Form()] = None,
                   monto_2: Annotated[float | None, Form()] = None,
):
    """Creación y registro de un pago"""
    error = None
    socio_seleccionado = session.get(Socio, socio_id)
    fecha_vencimiento = fecha_pago + relativedelta(months=1)
    
    if forma_pago_2 is not None:
                forma_pago_2 = forma_pago_2.strip()
                if forma_pago_2 == "":
                    forma_pago_2 = None
    
    if monto <= 0:
        error = "El monto no puede ser negativo ni cero"
    elif not socio_seleccionado:
        error = "No se encontró a ningún socio"
    elif forma_pago not in FormaPago:
        error = "La forma de pago seleccionada no es válida"
        
    if error is None:
        if monto_2 is not None and forma_pago_2 is None:
            error = "Falta elegir la segunda forma de pago"
        elif forma_pago_2 is not None and monto_2 is None:
            error = "Falta agregar el segundo monto"
        elif monto_2 is not None and forma_pago_2 is not None:
            if monto_2 <= 0:
                error = "El segundo monto no puede ser negativo ni cero"
            elif forma_pago_2 not in FormaPago:
                error = "La segunda forma de pago no es válida"
            elif forma_pago_2 == forma_pago:
                error = "Las formas de pago no pueden ser iguales"

    if error:
        socios = session.exec(select(Socio).where(Socio.activo == True).order_by(Socio.apellido, Socio.nombre)).all()
        return templates.TemplateResponse(request,
                                          "nuevo_pago.html",
                                          {"error": error, "socios": socios, "socio_seleccionado": socio_seleccionado, "hoy": fecha_pago, "formas_pago": list(FormaPago)}, status_code=400)
    if socio_seleccionado and not socio_seleccionado.activo and fecha_vencimiento >= date.today():
        socio_seleccionado.activo = True
        session.add(socio_seleccionado)
    
    pago_realizado = Pago(socio_id=socio_id,
                          fecha_pago=fecha_pago,
                          fecha_vencimiento=fecha_vencimiento)
    
    session.add(pago_realizado)
    session.flush()
    
    if pago_realizado.id is not None:
        detalle_1 = DetallePago(forma_pago=forma_pago, monto=monto, pago_id=pago_realizado.id)
        session.add(detalle_1)
        if monto_2 is not None and forma_pago_2 is not None:
            detalle_2 = DetallePago(forma_pago=forma_pago_2, monto=monto_2, pago_id=pago_realizado.id)
            session.add(detalle_2)
    
    session.commit()
    return RedirectResponse(url="/pagos", status_code=303)

@app.get("/pagos/{pago_id}", include_in_schema=False)
def render_detalles_pago(request: Request,
                         pago_id: int,
                         session: SessionDep,
):
    """Renderizado de la vista detallada de un pago"""
    error = None
    pago_objetivo = session.get(Pago, pago_id)
    if pago_objetivo is None:
        error = f"No existe un pago con ID {pago_id}"
        return templates.TemplateResponse(request, "detalle_pago.html", {"error": error}, status_code=404)
    
    return templates.TemplateResponse(request, "detalle_pago.html", {"pago": pago_objetivo})

@app.post("/pagos/{pago_id}/eliminar", include_in_schema=False)
def eliminar_pago(pago_id: int, session: SessionDep):
    """Búsqueda y eliminación de un pago específico"""
    pago_objetivo = session.get(Pago, pago_id)
    if pago_objetivo:
        session.delete(pago_objetivo)
        session.commit()
    
    return RedirectResponse(url="/pagos", status_code=303)
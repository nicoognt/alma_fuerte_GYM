# Alma Fuerte GYM — Sistema de Gestión

Aplicación web para la administración de socios, registro de pagos y control de vencimientos de cuotas.

## Funcionalidades
- **Gestión de socios:** Alta, edición, baja lógica/reactivación y buscador por nombre, apellido o DNI.
- **Control de pagos y vencimientos:** Cálculo dinámico de estados (*Al día*, *Por vencer*, *Vencida*, *Sin pagos*) y alertas automáticas en la pantalla principal.
- **Avisos por WhatsApp:** Enlaces directos (*Click to Chat*) con mensajes personalizados según el estado de la cuota.
- **Interfaz adaptable:** Diseño responsivo con Bootstrap 5 y modo oscuro persistente.

## Tecnologías
- **Backend:** FastAPI, SQLModel (SQLite)
- **Frontend:** Jinja2, Bootstrap 5, JavaScript

## Instalación local
1. Clonar el repositorio:
   ```bash
   git clone <URL_DEL_REPO>
   cd <CARPETA_DEL_REPO>
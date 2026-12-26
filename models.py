from sqlmodel import SQLModel, Field, Relationship
from datetime import date
from urllib.parse import quote

class SocioBase(SQLModel):
    """Socio que puede mostrarse en público; no contiene el ID"""
    dni: str | None = Field(default=None, index=True)
    apellido: str = Field(index=True)
    nombre: str = Field(index=True)
    telefono: str | None = Field(default=None, index=True)
    observacion: str | None = None
    activo: bool = True

class Socio(SocioBase, table=True):
    """Socio que irá en la base de datos; posee el ID y las relaciones respectivas"""
    id: int | None = Field(default=None, primary_key=True)
    
    pagos: list["Pago"] = Relationship(back_populates="socio", cascade_delete=True)
    
    @property
    def estado_cuota(self) -> str:
        """Revisa si su fecha más reciente de pago está al día, por vencer o vencida"""
        if not self.pagos:
            return "Sin pagos"
        
        ultimo_vencimiento = max(pago.fecha_vencimiento for pago in self.pagos)
        dias_restantes = (ultimo_vencimiento - date.today()).days
        
        if dias_restantes < 0:
            return "Vencida"
        elif dias_restantes <= 5:
            return "Por vencer"
        return "Al día"
    
    @property
    def link_whatsapp(self):
        """Si tiene cargado un teléfono, genera el link de WhatsApp para comunicarse con él"""
        if not self.telefono:
            return None
        tel = self.telefono.replace("-", "").replace(" ", "").replace("+", "")
        if not tel.startswith("54"):
            tel = "549" + tel
            
        msg = f"¡Buenas {self.nombre}! Te escribimos desde AlmaFuerte GYM 💪."

        if self.pagos:
            ultimo_pago = max(self.pagos, key=lambda p: p.fecha_vencimiento)
            vencimiento = ultimo_pago.fecha_vencimiento.strftime('%d/%m/%Y')

            if self.estado_cuota == "Por vencer":
                msg = f"¡Buenas {self.nombre}! Te escribimos desde AlmaFuerte GYM 💪.\nTe recordamos que tu cuota vence el {vencimiento}. ¡Que tengas un excelente día 😁!"
            elif self.estado_cuota == "Vencida":
                msg = f"¡Buenas {self.nombre}! Te escribimos desde AlmaFuerte GYM 💪.\nTe recordamos que tu cuota venció el {vencimiento}. ¡Que tengas un excelente día 😁!"

        return f"https://api.whatsapp.com/send?phone={tel}&text={quote(msg)}"
    
class SocioCreate(SocioBase):
    """El que aparecerá en los formularios de creación"""
    pass

"Seccion: Pago"
class PagoBase(SQLModel):
    """Pago que puede mostrarse"""
    monto: float = Field(index=True)
    fecha_pago: date = Field(index=True)
    socio_id: int
    
class Pago(PagoBase, table=True):
    """Pago que irá en la base de datos"""
    fecha_vencimiento: date = Field(index=True)
    id: int | None = Field(default=None, primary_key=True)
    socio_id: int = Field(index=True, foreign_key="socio.id")
    
    socio: Socio = Relationship(back_populates="pagos")
    
class PagoCreate(PagoBase):
    """El que aparecerá en los formularios de creación"""
    pass


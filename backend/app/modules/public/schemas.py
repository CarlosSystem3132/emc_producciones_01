"""Esquemas de las rutas públicas (docs/03 §1, docs/04 §6.1)."""

import uuid

from pydantic import BaseModel, EmailStr, Field, model_validator

# Países admitidos en el formulario (docs/03 §1.2).
COUNTRIES = ("Bolivia", "Perú", "Brasil", "Argentina", "Otro")


class StandPick(BaseModel):
    """Stand elegido con su opción de compra (solo stand o paquete)."""

    stand_id: uuid.UUID
    package_id: uuid.UUID | None = None


class RequestIn(BaseModel):
    """Formulario de solicitud con bloqueo (docs/03 §1.2, AF-01)."""

    legal_name: str = Field(min_length=2, max_length=150)
    tax_id: str = Field(default="", max_length=40)
    rubro_id: uuid.UUID
    country: str = Field(default="Bolivia", max_length=60)
    department: str = Field(default="", max_length=80)
    city: str = Field(min_length=1, max_length=80)
    contact_name: str = Field(min_length=2, max_length=150)
    contact_position: str = Field(default="", max_length=120)
    contact_email: EmailStr
    contact_whatsapp: str = Field(min_length=5, max_length=20)
    contact_phone: str = Field(default="", max_length=30)
    stands: list[StandPick] = Field(min_length=1, max_length=4)
    comments: str = Field(default="", max_length=500)
    data_consent: bool = False
    website: str = Field(default="", max_length=100)  # honeypot: debe quedar vacío
    turnstile_token: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def _check(self) -> "RequestIn":
        if not self.data_consent:
            raise ValueError("Debes aceptar el tratamiento de datos.")
        if self.country not in COUNTRIES:
            raise ValueError("El país no es válido.")
        ids = [s.stand_id for s in self.stands]
        if len(set(ids)) != len(ids):
            raise ValueError("Un stand no puede repetirse en la solicitud.")
        return self


class ShortLeadIn(BaseModel):
    """Formulario corto: botón de WhatsApp (docs/03 §1.4, AF-03) o chat (AF-09)."""

    session_id: str = Field(default="", max_length=64)  # sesión del chat (si aplica)
    legal_name: str = Field(min_length=2, max_length=150)
    tax_id: str = Field(default="", max_length=40)
    rubro_id: uuid.UUID
    country: str = Field(default="Bolivia", max_length=60)
    department: str = Field(default="", max_length=80)
    city: str = Field(min_length=1, max_length=80)
    contact_name: str = Field(min_length=2, max_length=150)
    contact_position: str = Field(default="", max_length=120)
    contact_email: EmailStr
    contact_whatsapp: str = Field(min_length=5, max_length=20)
    message: str = Field(default="", max_length=500)
    data_consent: bool = False
    website: str = Field(default="", max_length=100)  # honeypot
    turnstile_token: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def _check(self) -> "ShortLeadIn":
        if not self.data_consent:
            raise ValueError("Debes aceptar el tratamiento de datos.")
        if self.country not in COUNTRIES:
            raise ValueError("El país no es válido.")
        return self


class ExecutiveOut(BaseModel):
    nombre: str
    cargo: str = ""
    whatsapp: str = ""
    correo: str = ""


class RequestOut(BaseModel):
    """Respuesta de la solicitud (docs/03 §1.3, AF-01 paso 10)."""

    codigo: str
    expira_en: str
    minutos: int
    ejecutivo: ExecutiveOut | None = None
    enlace_constancia: str
    enlace_whatsapp: str = ""
    aviso: str = ""


class ShortLeadOut(BaseModel):
    """Respuesta del formulario corto (AF-03): enlace `wa.me` al ejecutivo."""

    codigo: str
    ejecutivo: ExecutiveOut | None = None
    enlace_whatsapp: str = ""


class ChatIn(BaseModel):
    """Mensaje del chat flotante (docs/03 §1.5, AF-09)."""

    session_id: str = Field(default="", max_length=64)
    message: str = Field(min_length=1, max_length=500)
    website: str = Field(default="", max_length=100)  # honeypot


class ChatOut(BaseModel):
    session_id: str
    conversation_id: uuid.UUID
    respuesta: str
    intencion: str
    confianza: float
    accion_ui: str = ""

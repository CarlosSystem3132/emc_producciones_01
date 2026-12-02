"""Bloques editables de plantillas y documentos (docs/07 §5–§6).

Reglas duras:
- Tipos de bloque: `texto` (todo el HTML se escapa), `texto_formato` y
  `clausula` (solo contratos; etiquetas fuera de la lista permitida se
  eliminan, incluido `<script>`).
- Solo las variables de la lista blanca (`docs/07` §5); la sintaxis de
  plantilla (`{% %}`, `{# #}`) se rechaza.
- Un bloque `locked` no se edita (`block_locked`); un bloque inexistente se
  rechaza (`block_unknown`).
- Un contrato con alguna cláusula vacía no se publica, no se genera y no se
  envía.
"""

import html
import re
from html.parser import HTMLParser
from typing import Any

from app.core.errors import AppError

# Lista blanca de variables (docs/07 §5). El render recibe estos grupos.
VARIABLE_GROUPS: dict[str, set[str]] = {
    "empresa": {"razon_social", "nit", "rubro", "ciudad", "pais"},
    "contacto": {"nombre", "cargo", "correo", "whatsapp"},
    "stand": {
        "codigo", "zona", "tipo", "area_m2", "precio_base", "precio_m2",
        "beneficios_estandar",
    },
    "paquete": {"nombre", "precio", "beneficios"},
    "total": {"precio_stand", "precio_paquete", "precio_aplicado", "descuento", "final"},
    "ejecutivo": {"nombre", "cargo", "whatsapp", "correo"},
    "evento": {"nombre", "fecha", "fecha_larga", "anio", "lugar"},
    "documento": {"codigo", "fecha_emision", "fecha_emision_larga", "validez_hasta"},
    "bloqueo": {"minutos"},
    "remitente": {
        "razon_social", "nit", "datos_legales", "correo", "direccion", "contacto",
        "area", "ciudad", "whatsapp", "telefono_fijo",
    },
    "sitio": {"url"},
    "condiciones": {"vigencia", "pago"},
}
ALLOWED_SCALARS = {"moneda"}

ALLOWED_VARIABLES: set[str] = {
    f"{group}.{name}" for group, names in VARIABLE_GROUPS.items() for name in names
} | ALLOWED_SCALARS

BLOCK_TYPES = {"texto", "texto_formato", "clausula"}
ALLOWED_KINDS_WITH_CLAUSES = {"contrato"}

# Etiquetas permitidas en `texto_formato`/`clausula` (docs/07 §6).
ALLOWED_TAGS = {"p", "br", "strong", "b", "em", "i", "ul", "ol", "li"}

_TEMPLATE_SYNTAX = re.compile(r"\{%|\{#")
_VARIABLE = re.compile(r"\{\{\s*([a-zA-Z_][\w.]*)\s*[^}]*\}\}")


def block_error(status: int, code: str, detail: str) -> AppError:
    return AppError(status, code, "Bloque no válido", detail)


# --- Saneamiento -----------------------------------------------------------


class _TagFilter(HTMLParser):
    """Conserva solo las etiquetas permitidas; descarta el resto (y atributos)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._open: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ALLOWED_TAGS:
            self.parts.append(f"<{tag}>")
            if tag != "br":
                self._open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in ALLOWED_TAGS and tag != "br":
            self.parts.append(f"</{tag}>")
            if self._open and self._open[-1] == tag:
                self._open.pop()

    def handle_data(self, data: str) -> None:
        self.parts.append(html.escape(data, quote=False))

    def close(self) -> None:
        super().close()
        while self._open:
            self.parts.append(f"</{self._open.pop()}>")


def sanitize_content(content: str, block_type: str) -> str:
    """`texto`: todo se escapa. `texto_formato`/`clausula`: etiquetas filtradas."""
    if block_type == "texto":
        return html.escape(content, quote=False)
    parser = _TagFilter()
    parser.feed(content)
    parser.close()
    return "".join(parser.parts)


# --- Validación de variables y sintaxis ------------------------------------


def extract_variables(content: str) -> set[str]:
    """Variables `{{ grupo.campo }}` usadas en el texto."""
    return {match.group(1) for match in _VARIABLE.finditer(content)}


def validate_content(content: str) -> None:
    """Rechaza sintaxis de plantilla y variables fuera de la lista blanca."""
    if _TEMPLATE_SYNTAX.search(content):
        raise block_error(
            422, "validation_error",
            "La sintaxis de plantilla ({% %}, {# #}) no está permitida en los bloques.",
        )
    unknown = sorted(extract_variables(content) - ALLOWED_VARIABLES)
    if unknown:
        raise block_error(
            422, "validation_error",
            f"Variable(s) fuera de la lista blanca: {', '.join(unknown)}.",
        )


def validate_body(body: list[dict[str, Any]], *, kind: str) -> None:
    """Estructura de la lista de bloques (docs/07 §6)."""
    if not isinstance(body, list) or not body:
        raise block_error(422, "validation_error", "El cuerpo debe ser una lista de bloques.")
    seen_ids: set[str] = set()
    for block in body:
        block_id = str(block.get("id") or "")
        block_type = str(block.get("tipo") or "")
        if not block_id or block_id in seen_ids:
            raise block_error(422, "validation_error", "Cada bloque necesita un id único.")
        seen_ids.add(block_id)
        if block_type not in BLOCK_TYPES:
            raise block_error(422, "validation_error", f"Tipo de bloque desconocido: {block_type}.")
        if block_type == "clausula" and kind not in ALLOWED_KINDS_WITH_CLAUSES:
            raise block_error(
                422, "validation_error", "Las cláusulas solo existen en contratos."
            )
        validate_content(str(block.get("contenido") or ""))


def check_contract_clauses(body: list[dict[str, Any]], *, kind: str) -> None:
    """Un contrato con cláusulas vacías no se publica, genera ni envía."""
    if kind != "contrato":
        return
    clauses = [b for b in body if b.get("tipo") == "clausula"]
    if not clauses:
        raise block_error(
            422, "validation_error", "El contrato necesita al menos una cláusula."
        )
    empty = [str(b.get("id") or "?") for b in clauses if not str(b.get("contenido") or "").strip()]
    if empty:
        raise block_error(
            422, "validation_error",
            f"Cláusula(s) vacía(s): {', '.join(empty)}. El contrato no se publica.",
        )


# --- Edición sobre la plantilla --------------------------------------------


def apply_edits(
    body: list[dict[str, Any]], edits: dict[str, str] | None
) -> list[dict[str, Any]]:
    """Aplica `edited_blocks` {id: contenido} a los bloques de la plantilla.

    - Bloque `locked` editado → `block_locked`.
    - Bloque inexistente → `block_unknown`.
    - El contenido editado se valida y se sanea según su tipo.
    """
    result: list[dict[str, Any]] = []
    by_id = {str(b.get("id") or ""): b for b in body}
    for edit_id, _content in (edits or {}).items():
        block = by_id.get(str(edit_id))
        if block is None:
            raise block_error(422, "block_unknown", f"El bloque «{edit_id}» no existe.")
        if block.get("locked"):
            raise block_error(
                422, "block_locked", f"El bloque «{edit_id}» está bloqueado y no se edita."
            )
    for block in body:
        block_id = str(block.get("id") or "")
        if edits is not None and block_id in edits:
            content = str(edits[block_id])
            validate_content(content)
            merged = dict(block)
            merged["contenido"] = sanitize_content(content, str(block.get("tipo") or ""))
            result.append(merged)
        else:
            result.append(dict(block))
    return result

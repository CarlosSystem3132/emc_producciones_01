"""Render de documentos PDF con el diseño EXPOINCO (docs/07).

Referencia: `design/render_test.py` (mismo contrato): Jinja2 en sandbox,
`url_fetcher` restringido al directorio de layouts (sin red), una sola página
en Carta/A4 y rechazo por desborde (`document_overflow`). El backend NO
rediseña los layouts (AGENTS.md regla 11).
"""

import io
import pathlib
from datetime import date
from typing import Any

from app.core.errors import AppError

# `templates/layouts/expoinco/` vive en la raíz del repositorio (docs/07 §2).
# Este archivo está en backend/app/modules/documents/: la raíz es 4 niveles arriba.
REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
LAYOUT_DIR = REPO_ROOT / "templates" / "layouts" / "expoinco"

MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def fecha_larga(start: date, end: date | None = None) -> str:
    """Fecha larga según el HTML original (un día, rango en el mes, entre meses, entre años)."""
    if end is None or start == end:
        return f"el {start.day} de {MESES[start.month - 1]} de {start.year}"
    if (start.year, start.month) == (end.year, end.month):
        return (f"del {start.day} al {end.day} de {MESES[start.month - 1]} de {start.year}")
    if start.year == end.year:
        return (f"del {start.day} de {MESES[start.month - 1]} al "
                f"{end.day} de {MESES[end.month - 1]} de {start.year}")
    return (f"del {start.day} de {MESES[start.month - 1]} de {start.year} al "
            f"{end.day} de {MESES[end.month - 1]} de {end.year}")


def capitalizar(text: str) -> str:
    return text[:1].upper() + text[1:] if text else text


def qr_svg(url: str) -> str:
    """QR del enlace del sitio (se genera en el servidor; docs/07 §3)."""
    import segno

    buffer = io.BytesIO()
    segno.make(url, error="m").save(
        buffer, kind="svg", xmldecl=False, nl=False, scale=1,
        border=1, dark="#0D0D0D", omitsize=True,
    )
    return buffer.getvalue().decode()


class DocumentOverflow(Exception):
    """El cuerpo no cabe en una hoja: el documento se rechaza, no se recorta."""


def _build_fetcher() -> Any:
    """WeasyPrint solo lee archivos DENTRO del directorio del layout (sin red)."""
    import weasyprint.urls

    base = LAYOUT_DIR.resolve().as_uri()

    class SafeFetcher(weasyprint.urls.URLFetcher):
        def fetch(self, url: str, headers: dict[str, str] | None = None) -> Any:
            if not url.startswith(base + "/") or ".." in url:
                raise ValueError(f"Recurso bloqueado: {url}")
            return super().fetch(url, headers)

    return SafeFetcher(allowed_protocols={"file"})


def _free_margin_px(document) -> float:  # type: ignore[no-untyped-def]
    """Píxeles libres entre el final del cuerpo y el pie (negativo = desborde)."""
    from weasyprint.formatting_structure import boxes

    boxes_list = list(document.pages[0]._page_box.descendants())
    footer = next(b for b in boxes_list if getattr(b, "element_tag", "") == "footer")
    main = next(b for b in boxes_list if getattr(b, "element_tag", "") == "main")
    lines = [b for b in main.descendants() if isinstance(b, boxes.TextBox)]
    end = max((b.position_y + b.height for b in lines), default=main.position_y)
    return float(footer.position_y - end)


def render_document(
    template_name: str, context: dict, page: str = "letter", watermark: str | None = None
) -> bytes:
    """Renderiza un documento del layout EXPOINCO a PDF (una sola hoja).

    `watermark` superpone un texto diagonal (BORRADOR de contratos no
    aprobados, `docs/03` §3.14) sin tocar los layouts.
    """
    import weasyprint
    from jinja2 import FileSystemLoader, StrictUndefined
    from jinja2.sandbox import SandboxedEnvironment

    env = SandboxedEnvironment(
        loader=FileSystemLoader(str(LAYOUT_DIR)), undefined=StrictUndefined, autoescape=True
    )
    env.filters["capitalizar"] = capitalizar
    html = env.get_template(template_name).render(pagina=page, **context)
    if watermark:
        html = _inject_watermark(html, watermark)
    document = weasyprint.HTML(
        string=html, base_url=LAYOUT_DIR.as_uri() + "/", url_fetcher=_build_fetcher()
    ).render()
    free = _free_margin_px(document)
    if free < 0 or len(document.pages) != 1:
        raise AppError(
            422, "document_overflow", "Documento demasiado largo",
            f"El contenido excede la hoja en {abs(free):.0f} px; recorta el texto.",
        )
    pdf: bytes = document.write_pdf()
    return pdf


_WATERMARK_STYLE = (
    "<style>.wm{position:fixed;top:45%;left:8%;right:8%;text-align:center;"
    "font:900 72px Montserrat,Arial,sans-serif;color:rgba(120,120,120,0.18);"
    "transform:rotate(-28deg);letter-spacing:6px;z-index:99;}</style>"
)


def _inject_watermark(html: str, text: str) -> str:
    import html as html_mod

    div = f'{_WATERMARK_STYLE}<div class="wm">{html_mod.escape(text)}</div>'
    idx = html.find(">", html.find("<body"))
    if idx == -1:
        return div + html
    return html[: idx + 1] + div + html[idx + 1 :]

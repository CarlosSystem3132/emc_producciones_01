"""Prueba de render de los layouts EXPOINCO con WeasyPrint (datos de EJEMPLO, no oficiales).
Uso:  python design/render_test.py
Genera design/samples/*.pdf y *.png y verifica: 1 sola página por documento, Carta y A4.
Este archivo también es la referencia de cómo renderizar: sandbox Jinja2, url_fetcher restringido y fecha larga."""
import io, sys, pathlib
import weasyprint.urls
from datetime import date
import segno, fitz, weasyprint
from jinja2 import FileSystemLoader
from jinja2.sandbox import SandboxedEnvironment
from jinja2 import StrictUndefined

ROOT = pathlib.Path(__file__).resolve().parent.parent
LAYOUT = ROOT / "templates" / "layouts" / "expoinco"
OUT = ROOT / "design" / "samples"
MESES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre']

def fecha_larga(a: date, b: date | None = None) -> str:
    """Misma lógica del HTML original (eventInfo): un día, rango en el mismo mes, mes distinto, año distinto."""
    if b is None or a == b: return f"el {a.day} de {MESES[a.month-1]} de {a.year}"
    if (a.year, a.month) == (b.year, b.month): return f"del {a.day} al {b.day} de {MESES[a.month-1]} de {a.year}"
    if a.year == b.year: return f"del {a.day} de {MESES[a.month-1]} al {b.day} de {MESES[b.month-1]} de {a.year}"
    return f"del {a.day} de {MESES[a.month-1]} de {a.year} al {b.day} de {MESES[b.month-1]} de {b.year}"

def capitalizar(s): return s[:1].upper() + s[1:] if s else s

class SafeFetcher(weasyprint.urls.URLFetcher):
    """WeasyPrint solo puede leer archivos DENTRO del directorio del layout (sin red ni otros archivos).
    Compatible con la API de WeasyPrint >= 68 (clase URLFetcher). Fijar la versión exacta en el proyecto."""
    def fetch(self, url, headers=None):
        base = LAYOUT.resolve().as_uri()
        if not url.startswith(base + "/") or ".." in url:
            raise ValueError(f"Recurso bloqueado: {url}")
        return super().fetch(url, headers)

FETCHER = SafeFetcher(allowed_protocols={"file"})

def qr_svg(url: str) -> str:
    buf = io.BytesIO(); segno.make(url, error="m").save(buf, kind="svg", xmldecl=False, nl=False, scale=1, border=1, dark="#0D0D0D", omitsize=True)
    return buf.getvalue().decode()

class DocumentoNoCabe(Exception):
    """El contenido llega al pie: el documento se rechaza (no se recorta ni pasa a una segunda hoja)."""

def _clases(box):
    e = getattr(box, "element", None)
    return (e.get("class") or "").split() if e is not None else []

def margen_libre_px(doc) -> float:
    """Píxeles CSS libres entre la última línea de texto del cuerpo y el pie. Negativo = el texto llega al pie.
    Se miden las líneas de texto (no los bloques): el flex de la hoja comprime los bloques y ocultaría el desborde."""
    from weasyprint.formatting_structure import boxes
    cajas = list(doc.pages[0]._page_box.descendants())
    pie = next(b for b in cajas if getattr(b, "element_tag", "") == "footer")
    cuerpo = next(b for b in cajas if getattr(b, "element_tag", "") == "main")
    fin = max(b.position_y + b.height for b in cuerpo.descendants() if isinstance(b, boxes.TextBox))
    return pie.position_y - fin

def render(tpl: str, ctx: dict, pagina: str) -> bytes:
    env = SandboxedEnvironment(loader=FileSystemLoader(str(LAYOUT)), undefined=StrictUndefined, autoescape=True)
    env.filters["capitalizar"] = capitalizar
    html = env.get_template(tpl).render(pagina=pagina, **ctx)
    doc = weasyprint.HTML(string=html, base_url=LAYOUT.as_uri() + "/", url_fetcher=FETCHER).render()
    libre = margen_libre_px(doc)
    if libre < 0 or len(doc.pages) != 1:
        raise DocumentoNoCabe(f"El contenido excede la hoja en {-libre:.0f} px (páginas: {len(doc.pages)})")
    return doc.write_pdf()

# ---- DATOS DE EJEMPLO (no oficiales; los precios son los del HTML original, solo para comparar el diseño) ----
URL = "https://www.expoinmobiliariayconstruccion.com"
CTX = dict(
    titulo="EXPOINCO - Documento comercial", marca={}, moneda="USD",
    evento=dict(fecha_larga=fecha_larga(date(2027,4,21), date(2027,4,23)), anio="2027",
                lugar="Polideportivo Héroes de Octubre\nEl Alto – La Paz, Bolivia"),
    remitente=dict(razon_social="EMC Producciones", area="Dirección Comercial", ciudad="Santa Cruz de la Sierra",
                   correo="contacto@expoinmobiliariayconstruccion.com", whatsapp="+591 67344408", whatsapp_url="https://wa.me/59167344408",
                   telefono_fijo="+591 3 2101468", telefono_fijo_tel="+59132101468",
                   direccion="Calle La Paz, entre Ballivián y Sucre, Santa Cruz de la Sierra",
                   mapa_url="https://www.google.com/maps/search/?api=1&query=Calle+La+Paz+Santa+Cruz"),
    sitio=dict(url=URL), empresa=dict(razon_social="Constructora Horizonte S.R.L."),
    contacto=dict(nombre="María Quispe", cargo="Gerente Comercial"), ejecutivo=dict(nombre="Juan Pérez"),
    documento=dict(codigo="C-000123", fecha_emision_larga="30 de noviembre de 2026"),
    asunto="Constancia de solicitud de reserva de stands — EXPOINCO Internacional 2027",
    condiciones=dict(vigencia="Cierre de ubicaciones: 31 de enero"),
    stand=dict(precio_m2_fmt="$98"),
    paquetes=[dict(clave="diamante", nombre="Diamante", precio_fmt="$3.800 USD", beneficios=["Stand de 3x3 m incluido","Presencia máxima en campaña masiva: TV, radio, prensa, pantallas LED, redes y frontis principal","Entrevistas digitales y megatienda online","20 % de descuento en próximas ferias, incluyendo Miami"]),
              dict(clave="platino", nombre="Platino", precio_fmt="$2.850 USD", beneficios=["Logotipo en campaña publicitaria, frontis principal, web oficial y material impreso","Entrevistas en redes","10 % de descuento en ferias itinerantes"]),
              dict(clave="oro", nombre="Oro", precio_fmt="$1.800 USD", beneficios=["Presencia de marca en volantes, afiches, página web oficial y redes sociales del evento"])],
    qr_svg=qr_svg(URL + "/#plano"),
    cuerpo_html=("<p>De nuestra mayor consideración:</p>"
                 "<p>Por la presente confirmamos que hemos registrado su solicitud de reserva de los stands <strong>A-01</strong> y <strong>A-02</strong>. "
                 "Los stands quedan <strong>bloqueados por 30 minutos</strong>; este documento <strong>no constituye una venta</strong> y la reserva se confirma con el ejecutivo asignado.</p>"
                 "<p>Sin otro particular, le saludamos atentamente.</p>"),
)

def main():
    OUT.mkdir(parents=True, exist_ok=True); ok = True
    for tpl, nombre in (("membrete.html.j2","membrete"), ("invitacion.html.j2","invitacion")):
        for pag in ("letter","A4"):
            pdf = render(tpl, CTX, pag); f = OUT / f"{nombre}-{pag.lower()}.pdf"; f.write_bytes(pdf)
            doc = fitz.open(stream=pdf, filetype="pdf"); n = doc.page_count; w, h = doc[0].rect.width, doc[0].rect.height
            doc[0].get_pixmap(dpi=70).save(str(OUT / f"{nombre}-{pag.lower()}.png"))
            fonts = sorted({x[3] for p in doc for x in p.get_fonts()})
            estado = "OK" if n == 1 else "FALLA (más de 1 página)"; ok &= (n == 1)
            print(f"{nombre:11s} {pag:6s} páginas={n} tamaño={w/72*25.4:.1f}x{h/72*25.4:.1f} mm fuentes={fonts} -> {estado}")
    # prueba de desborde: un cuerpo demasiado largo debe rechazarse, no recortarse
    largo = dict(CTX, cuerpo_html="<p>" + "Texto largo de prueba para forzar desborde. " * 400 + "</p>")
    try:
        render("membrete.html.j2", largo, "letter"); print("DESBORDE: FALLA (aceptó un cuerpo que no cabe)"); ok = False
    except DocumentoNoCabe as e: print(f"DESBORDE: cuerpo largo rechazado OK ({e})")
    # prueba de seguridad: un recurso externo debe fallar
    try:
        FETCHER.fetch("https://example.com/x.png"); print("SEGURIDAD: FALLA (permitió URL externa)"); ok = False
    except ValueError: print("SEGURIDAD: URL externa bloqueada OK")
    sys.exit(0 if ok else 1)

if __name__ == "__main__": main()

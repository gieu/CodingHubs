"""Lee los planes de área de una carpeta pública de Google Drive y extrae, por grado,
los fragmentos que mencionan prácticas de pensamiento computacional."""
import html
import io
import re
import unicodedata
import zipfile
from urllib.request import urlopen

import openpyxl
import pypdf

CARPETA_URL = "https://drive.google.com/embeddedfolderview?id={}"
DESCARGA_URL = "https://drive.google.com/uc?export=download&id={}"
ARCHIVO_URL = "https://drive.google.com/file/d/{}/view"

PRACTICAS = {
    "Secuencias y patrones": (
        r"algoritm|secuencias? de (pasos|instrucciones|acciones)|patron(es)?\b|pseudocodigo|diagramas? de flujo"
        r"|descomposicion|descompon|abstraccion|laberint|pensamiento logico|seguir instrucciones"
    ),
    "Programación": (
        r"programacion|programar|programa (en|con|por)|scratch|code\.?org|python|makecode|pseint|app ?inventor"
        r"|codigo|bucle|ciclos? (repetitivo|para|mientras)|condicional|por bloques|lightbot"
    ),
    "Datos y simulación": (
        r"bases? de datos|\bsql\b|hojas? de calculo|excel|simulacion|simular|modelacion|modelar"
        r"|(analisis|analizar|organizar|recolectar|registrar|interpretar|representar|tabular) (de |los |la )?(datos|informacion)"
        r"|tablas? de datos|graficos estadisticos"
    ),
    "Computación física": r"micro:? ?bit|arduino|robot|sensor(es)?|tarjetas? programables?|electronica|makey|lego|actuador",
}
_REGEX = {practica: re.compile(patron) for practica, patron in PRACTICAS.items()}
_GRADOS = {
    "transicion": 0, "preescolar": 0, "primero": 1, "segundo": 2, "tercero": 3, "cuarto": 4, "quinto": 5,
    "sexto": 6, "septimo": 7, "octavo": 8, "noveno": 9, "decimo": 10, "undecimo": 11, "once": 11,
    # Abreviaturas usadas como nombre de hoja (TRA, PRI, SEG...).
    "tra": 0, "pri": 1, "seg": 2, "ter": 3, "cua": 4, "qui": 5, "sex": 6, "sep": 7, "oct": 8, "nov": 9,
    "dec": 10, "onc": 11,
}
_ENCABEZADO = re.compile(r"^(?:\d+\.\d+\s+)?grado\s+([a-z0-9]+)|^(\d{1,2})\s*o?\s*$")
_SECCION = re.compile(r"^\d+[.:]\d+\s")  # p. ej. "10.1 Actividades...": cierra el grado anterior
_GRADO_CELDA = re.compile(r"(\d{1,2})\s*[º°]")
_VARIOS_GRADOS = re.compile(r"^(?:(preescolar|transicion)\b|grados?\s+(\d{1,2}(?:\s*(?:,|y|-)?\s*\d{1,2}\b)+|\d{1,2}\b))")


def normalizar(texto):
    return unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower().strip()


def grado(texto):
    """'6º', '6.0', 'Grado 1º', 'SÉPTIMO', 'TRA' -> 6, 6, 1, 7, 0. None si no es un grado."""
    texto = normalizar(texto)
    numero = re.fullmatch(r"(?:grado\s*)?(\d{1,2})(?:\.0)?\s*o?", texto)
    if numero:
        return int(numero.group(1)) if int(numero.group(1)) <= 11 else None
    palabra = re.fullmatch(r"(?:grado\s*)?([a-z]+)", texto)
    return _GRADOS.get(palabra.group(1)) if palabra else None


def _leer(url):
    with urlopen(url, timeout=60) as respuesta:
        return respuesta.read()


def listar_archivos(carpeta_id, colegio=None):
    """Recorre la carpeta pública. Devuelve (colegio, id, nombre); el colegio es la subcarpeta
    de primer nivel o, para archivos sueltos en la raíz, el nombre del archivo."""
    pagina = _leer(CARPETA_URL.format(carpeta_id)).decode("utf-8")
    entradas = re.findall(
        r'<a href="([^"]+)"[^>]*>.*?<div class="flip-entry-title">([^<]*)</div>', pagina, flags=re.S
    )
    for enlace, nombre in entradas:
        nombre = html.unescape(nombre).strip()
        if carpeta := re.search(r"/folders/([\w-]+)", enlace):
            yield from listar_archivos(carpeta.group(1), colegio or nombre)
        elif archivo := re.search(r"/file/d/([\w-]+)", enlace):
            yield colegio or nombre, archivo.group(1), nombre


def descargar(archivo_id):
    return _leer(DESCARGA_URL.format(archivo_id))


def _limpiar(valor):
    return re.sub(r"\s+", " ", str(valor)).strip() if valor not in (None, "") else ""


def filas_xlsx(contenido):
    """(hoja, celdas) por fila; las celdas combinadas repiten su valor en todo el rango."""
    libro = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True)
    for hoja in libro.worksheets:
        combinadas = {}
        for rango in hoja.merged_cells.ranges:
            valor = hoja.cell(rango.min_row, rango.min_col).value
            for fila in range(rango.min_row, rango.max_row + 1):
                for columna in range(rango.min_col, rango.max_col + 1):
                    combinadas[(fila, columna)] = valor
        for fila in range(1, hoja.max_row + 1):
            celdas = [
                _limpiar(combinadas.get((fila, columna), hoja.cell(fila, columna).value))
                for columna in range(1, min(hoja.max_column, 60) + 1)
            ]
            if any(celdas):
                yield hoja.title, celdas


def filas_docx(contenido):
    """Párrafos y filas de tabla en orden de lectura."""
    xml = zipfile.ZipFile(io.BytesIO(contenido)).read("word/document.xml").decode("utf-8")
    texto = lambda bloque: _limpiar("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", bloque)))
    for bloque in re.findall(r"<w:tr[ >].*?</w:tr>|<w:p[ >].*?</w:p>", xml, flags=re.S):
        if bloque.startswith("<w:tr"):
            celdas = [texto(celda) for celda in re.findall(r"<w:tc>.*?</w:tc>", bloque, flags=re.S)]
        else:
            celdas = [texto(bloque)]
        if any(celdas):
            yield "", celdas


def filas_pdf(contenido):
    """Una fila por línea de texto del PDF."""
    lector = pypdf.PdfReader(io.BytesIO(contenido))
    for pagina in lector.pages:
        for linea in (pagina.extract_text() or "").splitlines():
            if linea.strip():
                yield "", [_limpiar(linea)]


def menciones(filas):
    """Asigna cada fila a un grado y devuelve (grado, práctica, texto) por celda que menciona una práctica.

    El grado sale, en este orden, del nombre de la hoja, de la columna GRADO o del último encabezado
    tipo 'Grado sexto' / '6º'. Las filas sin grado identificable se omiten."""
    resultado, vistos = [], set()
    columna_grado, hoja_actual, grado_actual = None, None, None
    for hoja, celdas in filas:
        if hoja != hoja_actual:
            hoja_actual, columna_grado = hoja, None
            grado_actual = grado(hoja) if hoja else grado_actual
        encabezado = [normalizar(celda) for celda in celdas]
        if hoja and grado_actual is None and columna_grado is None and (
            "grado" in encabezado or "grados" in encabezado
        ):
            columna_grado = encabezado.index("grado" if "grado" in encabezado else "grados")
            continue
        if columna_grado is not None:
            grado_fila = grado(celdas[columna_grado]) if columna_grado < len(celdas) else None
        elif hoja:
            grado_fila = grado_actual
        else:
            primera = encabezado[0]
            unica = len(celdas) == 1
            titulo = _ENCABEZADO.match(primera) if unica and (len(primera) < 140 or ":" in primera[:25]) else None
            en_tabla = next((m for c in celdas if (m := _GRADO_CELDA.fullmatch(c.strip()))), None)
            varios = _VARIOS_GRADOS.match(primera) if unica else None
            if varios:  # 'Grados 3 – 4 y 5 Minecraft…': el texto de la línea cuenta para todos esos grados
                grado_actual = (0,) if varios.group(1) else tuple(
                    int(n) for n in re.findall(r"\d{1,2}", varios.group(2)) if int(n) <= 11
                )
            elif titulo and " hasta " not in primera and (nuevo := grado(titulo.group(1) or titulo.group(2))) is not None:
                grado_actual = nuevo
                if len(primera) < 140:
                    continue
            elif en_tabla and int(en_tabla.group(1)) <= 11:
                grado_actual = int(en_tabla.group(1))
            elif unica and (_SECCION.match(primera) or (len(celdas[0]) < 80 and (
                celdas[0].endswith(":") or celdas[0].isupper()
            ))):
                grado_actual = None  # un título de sección cierra el grado anterior
                continue
            grado_fila = grado_actual
        if grado_fila is None:
            continue
        for indice, celda in enumerate(celdas):
            if indice == columna_grado or len(celda) < 12:
                continue
            texto = re.sub(r"datos personales|descomposicion numerica", "", normalizar(celda))
            for practica, regex in _REGEX.items():
                if not regex.search(texto):
                    continue
                for g in grado_fila if isinstance(grado_fila, tuple) else (grado_fila,):
                    if (g, practica, texto[:200]) not in vistos:
                        vistos.add((g, practica, texto[:200]))
                        resultado.append((g, practica, celda))
    return resultado

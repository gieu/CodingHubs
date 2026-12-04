import hashlib
from pathlib import Path
from textwrap import shorten, wrap

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from actions.marco_actions import centrar_texto
from actions import planes_drive
from actions.planes_drive import (
    ARCHIVO_URL, PRACTICAS, descargar, filas_docx, filas_pdf, filas_xlsx, listar_archivos, menciones, normalizar,
)
from constants.footer_constants import FOOTER_HTML, IMAGENES_BASE64
from constants.header_constants import header
from constants.marco_constants import CODIGO_IE_NOMBRES, MAPPING
from utils.chart_config import get_chart_config


CARPETA_ID = "1nKoVfCBxVNXBUaNIlsKcj-iCD_tQm4Ra"
CARPETA_URL = f"https://drive.google.com/drive/folders/{CARPETA_ID}"
DIMENSION_2_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSnTVsXcL0Ag4rEfO0EmKu3NO-qPgnAlj1smalQE_CQlcop-00LyQ1KHemBf4xUp2CaLmbukJVz7SQw/pub?gid=586390731&single=true&output=csv"
CORTES = {"dim2_pre_2024": "Inicio 2024", "dim2_post_2024": "Cierre 2024", "dim2_post_2025": "Cierre 2025"}
INDICADORES = {
    "nivel_inclusion_explicita_proporcion": "Inclusión explícita",
    "nivel_conexion_areas_proporcion": "Conexión con otras áreas",
    "nivel_tema_repite_niveles": "Temas que se retoman",
    "nivel_equipos_proporcion": "Equipos y software",
}
# shortcut: carpetas cuyo nombre no coincide con el del Marco; agregar aquí si llega otra así.
ALIAS_CARPETAS = {"tecnologico": "francisco jose de caldas"}
LECTORES = {"xlsx": filas_xlsx, "docx": filas_docx, "pdf": filas_pdf}
# Paleta categórica validada para daltonismo (protan, deutan, tritan).
COLOR_PRACTICAS = dict(zip(PRACTICAS, ("#257DE0", "#F47230", "#00B894", "#6A4CE2")))
NIVELES = [nivel for nivel in MAPPING if nivel != "0"]
COLOR_TEXTO, COLOR_SUAVE, COLOR_TRAMO = "#2C3E50", "#64748B", "#CBD5E1"


def grado_label(grado):
    return "Transición" if grado == 0 else f"{grado}.º"


def nombre_corto(codigo_ie):
    return codigo_ie.replace("Institución Educativa ", "").replace("Instituto Técnico ", "").strip()


@st.cache_data(ttl=6 * 3600, show_spinner="Leyendo los planes de área en Google Drive…")
def cargar_planes(formatos, version_extractor):
    """Documentos de la carpeta y menciones de pensamiento computacional por grado.

    Los argumentos solo forman la clave de la caché: si cambian los formatos o el extractor,
    se vuelve a leer el Drive en lugar de servir el resultado anterior."""
    documentos, encontradas = [], []
    for carpeta, archivo_id, nombre in listar_archivos(CARPETA_ID):
        extension = nombre.rsplit(".", 1)[-1].lower()
        lector = LECTORES.get(extension) if extension in formatos else None
        estado = "Formato no leído"
        if lector:
            try:
                propias = menciones(lector(descargar(archivo_id)))
                encontradas += [
                    {"carpeta": carpeta, "Grado": grado, "Práctica": practica, "Texto": texto, "Documento": nombre}
                    for grado, practica, texto in propias
                ]
                estado = f"Leído · {len(propias)} menciones" if propias else "Leído · sin menciones por grado"
            except Exception as error:  # un archivo dañado o inaccesible no debe tumbar la página
                estado = f"No se pudo leer ({type(error).__name__})"
        documentos.append({"carpeta": carpeta, "Documento": nombre, "Enlace": ARCHIVO_URL.format(archivo_id), "Estado": estado})
    columnas = ["carpeta", "Grado", "Práctica", "Texto", "Documento"]
    return pd.DataFrame(documentos), pd.DataFrame(encontradas, columns=columnas)


@st.cache_data(ttl=600)
def cargar_dimension_2():
    df = pd.read_csv(DIMENSION_2_URL)
    df["colegio"] = [
        f"{nombre_corto(ie)} · {CODIGO_IE_NOMBRES[ie]}" if ie in CODIGO_IE_NOMBRES else nombre_corto(ie)
        for ie in df["codigo_ie"]
    ]
    return df


def colegio_de_carpeta(carpeta, colegios):
    """'I.E Instituto Chipre' -> 'Instituto Chipre'; los archivos sueltos usan el texto antes de '_'."""
    clave = normalizar(carpeta.split("_")[0]).replace("i.e ", "").replace("instituto ", "").strip()
    clave = ALIAS_CARPETAS.get(clave, clave)
    return next((colegio for colegio in colegios if clave in normalizar(colegio)), carpeta)


def grafica_planes_niveles(orden, menciones_df, dim2):
    filas = dict(zip(orden, range(len(orden) - 1, -1, -1)))
    figura = make_subplots(
        rows=1, cols=2, shared_yaxes=True, column_widths=[0.72, 0.28], horizontal_spacing=0.04,
        subplot_titles=("Prácticas mencionadas en cada grado", "Dimensión 2"),
    )
    for titulo in figura.layout.annotations:
        titulo.update(font=dict(size=14, color=COLOR_TEXTO))
    for inicio, fin, etiqueta, color in (
        (-0.5, 5.5, "Trans. y primaria", "#EAF3FC"), (5.5, 11.5, "Secundaria", "#FFFFFF"),
    ):
        figura.add_shape(
            type="rect", xref="x", yref="y", x0=inicio, x1=fin, y0=-0.6, y1=len(orden) - 0.2,
            fillcolor=color, line_width=0, layer="below",
        )
        figura.add_annotation(
            x=(inicio + fin) / 2, y=len(orden) - 0.42, xref="x", yref="y", text=etiqueta,
            showarrow=False, font=dict(size=11, color=COLOR_SUAVE),
        )

    # Grados sin ninguna mención: punto gris tenue para que se vean los huecos.
    con_docs = set(menciones_df["colegio"])
    presentes = set(zip(menciones_df["colegio"], menciones_df["Grado"]))
    vacios = [(c, g) for c in orden if c in con_docs for g in range(12) if (c, g) not in presentes]
    figura.add_trace(go.Scatter(
        x=[g for _, g in vacios], y=[filas[c] for c, _ in vacios], mode="markers", name="Sin menciones",
        marker=dict(size=6, color="#E2E8F0"), customdata=[[c, grado_label(g)] for c, g in vacios],
        hovertemplate="<b>%{customdata[0]}</b> · %{customdata[1]}<br>Sin menciones en los planes<extra></extra>",
    ), row=1, col=1)

    for indice, practica in enumerate(PRACTICAS):
        grupo = menciones_df[menciones_df["Práctica"] == practica].groupby(["colegio", "Grado"])["Texto"]
        resumen = grupo.agg(
            n="size",
            ejemplos=lambda textos: "<br>".join(
                "• " + "<br>  ".join(wrap(shorten(t, 150, placeholder="…"), 55)) for t in textos.head(2)
            ),
        ).reset_index()
        resumen = resumen[resumen["colegio"].isin(filas)]
        figura.add_trace(go.Scatter(
            x=resumen["Grado"], y=resumen["colegio"].map(filas) + (1.5 - indice) * 0.15, mode="markers", name=practica,
            marker=dict(size=10, color=COLOR_PRACTICAS[practica], line=dict(width=1.5, color="white")),
            customdata=list(zip(resumen["colegio"], resumen["Grado"].map(grado_label), resumen["n"], resumen["ejemplos"])),
            hovertemplate=(
                f"<b>%{{customdata[0]}}</b> · %{{customdata[1]}}<br>{practica}: %{{customdata[2]}} menciones"
                "<br>%{customdata[3]}<extra></extra>"
            ),
        ), row=1, col=1)

    for colegio in orden:
        if colegio not in con_docs:
            figura.add_annotation(
                x=5.5, y=filas[colegio], xref="x", yref="y", text="Sin plan de área en la carpeta de Drive",
                showarrow=False, font=dict(size=11, color=COLOR_SUAVE),
            )

    niveles = dim2.set_index("colegio")
    con_nivel = [c for c in orden if c in niveles.index]
    for colegio in con_nivel:
        figura.add_trace(go.Scatter(
            x=[MAPPING[niveles.at[colegio, "dim2_post_2024"]], MAPPING[niveles.at[colegio, "dim2_post_2025"]]],
            y=[filas[colegio]] * 2, mode="lines", line=dict(color=COLOR_TRAMO, width=3), hoverinfo="skip", showlegend=False,
        ), row=1, col=2)
    for corte, marcador, modo in (
        ("dim2_post_2024", dict(size=11, color="white", line=dict(width=2, color=COLOR_SUAVE)), "markers"),
        ("dim2_post_2025", dict(size=13, color="#282255"), "markers+text"),
    ):
        valores = [niveles.at[c, corte] for c in con_nivel]
        figura.add_trace(go.Scatter(
            x=[MAPPING[v] for v in valores], y=[filas[c] for c in con_nivel], mode=modo, name=CORTES[corte],
            marker=marcador, text=valores, textposition="middle right", textfont=dict(size=12, color=COLOR_TEXTO),
            customdata=con_nivel, hovertemplate=f"<b>%{{customdata}}</b><br>{CORTES[corte]}: %{{text}}<extra></extra>",
        ), row=1, col=2)

    figura.update_layout(
        height=110 + 58 * len(orden), margin=dict(l=8, r=8, t=40, b=10), paper_bgcolor="white", plot_bgcolor="white",
        font=dict(color=COLOR_TEXTO), legend=dict(orientation="h", yanchor="top", y=-0.06, x=0, font=dict(size=12)),
        hoverlabel=dict(bgcolor="white", font_color=COLOR_TEXTO, align="left"),
    )
    figura.update_yaxes(
        tickvals=list(filas.values()), ticktext=list(filas), range=[-0.6, len(orden) - 0.2], tickfont=dict(size=13),
        automargin=True, fixedrange=True, showgrid=False, zeroline=False,
    )
    figura.update_xaxes(
        row=1, col=1, range=[-0.6, 11.6], tickvals=list(range(12)), ticktext=["T"] + [f"{g}.º" for g in range(1, 12)],
        fixedrange=True, showgrid=False, zeroline=False,
    )
    figura.update_xaxes(
        row=1, col=2, range=[0.5, len(NIVELES) + 0.9], tickvals=[MAPPING[n] for n in NIVELES], ticktext=NIVELES,
        gridcolor="#EEF2F6", fixedrange=True, zeroline=False,
    )
    return figura


def mapa_indicadores(dim2, orden):
    tabla = dim2.set_index("colegio").reindex([c for c in orden if c in set(dim2["colegio"])])
    niveles = tabla[list(INDICADORES)].astype(str).values.tolist()
    figura = go.Figure(go.Heatmap(
        x=list(INDICADORES.values()), y=list(tabla.index), z=[[MAPPING.get(n, 0) - 1 for n in fila] for fila in niveles],
        text=niveles, texttemplate="%{text}", textfont=dict(color=COLOR_TEXTO, size=14),
        hovertemplate="<b>%{y}</b><br>%{x} · Nivel %{text}<extra></extra>",
        colorscale=[(0, "#F1F5F9"), (1, "#5DA9E9")], zmin=0, zmax=len(NIVELES) - 1, showscale=False, xgap=4, ygap=4,
    ))
    figura.update_layout(
        height=60 + 38 * len(tabla), margin=dict(l=4, r=4, t=42, b=4), font=dict(color=COLOR_TEXTO, size=12),
        paper_bgcolor="white", plot_bgcolor="white", hoverlabel=dict(bgcolor="white", font_color=COLOR_TEXTO),
    )
    figura.update_xaxes(side="top", fixedrange=True, tickfont_size=12)
    figura.update_yaxes(autorange="reversed", fixedrange=True, automargin=True)
    return figura


centrar_texto("Planes de estudio de Manizales", "h1")
header("#282255")

try:
    version_extractor = hashlib.md5(Path(planes_drive.__file__).read_bytes()).hexdigest()
    documentos, menciones_df = cargar_planes(tuple(LECTORES), version_extractor)
    dim2 = cargar_dimension_2()
except Exception:
    st.error("No se pudieron leer la carpeta de Google Drive o la hoja del Marco. Intenta de nuevo en unos minutos.")
    st.stop()

colegios_marco = list(dim2["colegio"])
documentos["colegio"] = documentos["carpeta"].map(lambda carpeta: colegio_de_carpeta(carpeta, colegios_marco))
menciones_df["colegio"] = menciones_df["carpeta"].map(lambda carpeta: colegio_de_carpeta(carpeta, colegios_marco))
niveles_dim2 = dim2.set_index("colegio")
nivel_2025 = niveles_dim2["dim2_post_2025"].map(MAPPING).to_dict()
nivel_2024 = niveles_dim2["dim2_post_2024"].map(MAPPING).to_dict()
orden = sorted(
    set(colegios_marco) | set(documentos["colegio"]),
    key=lambda c: (nivel_2025.get(c, -1), nivel_2024.get(c, -1)), reverse=True,
)
subieron = sum(nivel_2025[c] > nivel_2024[c] for c in colegios_marco)
chart_config = {**get_chart_config(), "editable": False, "displaylogo": False}

st.markdown(
    "¿Cómo incluyeron los colegios el pensamiento computacional en sus planes de estudio "
    "y cómo se relaciona eso con su resultado en la **dimensión 2 del Marco** (plan de área)?"
)
col_menciones, col_subieron = st.columns(2)
col_menciones.metric("Menciones de pensamiento computacional", len(menciones_df), border=True)
col_subieron.metric("Subieron en la dimensión 2", f"{subieron} de {len(colegios_marco)}", border=True)

st.subheader("En qué grados aparece el pensamiento computacional y qué nivel alcanzó cada colegio")
st.plotly_chart(
    grafica_planes_niveles(orden, menciones_df, dim2),
    config={
        **chart_config, "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d", "resetScale2d"],
        "toImageButtonOptions": {**chart_config["toImageButtonOptions"], "filename": "planes_estudio_manizales"},
    },
    theme=None, key="planes_manizales_grafica",
)
st.caption(
    "Izquierda: cada punto de color indica que el plan o la malla del colegio menciona esa práctica en ese grado; "
    "los puntos grises son grados sin menciones. Pasa el cursor para ver cuántas menciones hay y dos ejemplos. "
    "Derecha: nivel de la dimensión 2 al cierre de 2024 (círculo vacío) y de 2025 (círculo lleno). "
    "Los datos se leen directamente de la carpeta de Drive y de la hoja del Marco."
)

with st.expander("Ver como tabla"):
    st.dataframe(
        pd.DataFrame(
            {
                "Colegio": colegio,
                "Grados con menciones": f"{grupo['Grado'].nunique()} de 12",
                "Prácticas presentes": f"{grupo['Práctica'].nunique()} de {len(PRACTICAS)}",
                "Menciones": len(grupo),
                "Dimensión 2 · 2024 → 2025": (
                    f"{niveles_dim2.at[colegio, 'dim2_post_2024']} → {niveles_dim2.at[colegio, 'dim2_post_2025']}"
                    if colegio in nivel_2025 else "Sin nivel"
                ),
            }
            for colegio in orden
            for grupo in [menciones_df[menciones_df["colegio"] == colegio]]
        ),
        hide_index=True,
    )

tab_colegio, tab_indicadores = st.tabs(["Por colegio", "Indicadores de la dimensión 2"])

with tab_colegio:
    colegio = st.selectbox("Colegio", orden, key="planes_manizales_colegio")
    if colegio in nivel_2025:
        fila = niveles_dim2.loc[colegio]
        st.markdown(
            f"**Dimensión 2 del Marco** · Cierre 2024 **{fila['dim2_post_2024']}** → Cierre 2025 **{fila['dim2_post_2025']}**"
        )
        st.caption(" · ".join(f"{etiqueta} {fila[columna]}" for columna, etiqueta in INDICADORES.items()))
    propios = menciones_df[menciones_df["colegio"] == colegio]
    if propios.empty:
        st.info("No hay menciones de pensamiento computacional organizadas por grado en los documentos de este colegio.")
    else:
        practicas = st.pills(
            "Práctica", PRACTICAS, selection_mode="multi", default=list(PRACTICAS), key="planes_manizales_practicas"
        )
        filtradas = propios[propios["Práctica"].isin(practicas)].sort_values(["Grado", "Práctica"])
        st.dataframe(
            filtradas.assign(Grado=filtradas["Grado"].map(grado_label))[["Grado", "Práctica", "Texto", "Documento"]],
            hide_index=True,
            column_config={"Texto": st.column_config.TextColumn(width="large")},
        )
    st.markdown("**Documentos en la carpeta**")
    propios_docs = documentos[documentos["colegio"] == colegio]
    if propios_docs.empty:
        st.caption("Este colegio no tiene documentos en la carpeta.")
    for _, doc in propios_docs.iterrows():
        st.markdown(f"- [{doc['Documento']}]({doc['Enlace']}) · {doc['Estado']}")

with tab_indicadores:
    st.subheader("Cuatro indicadores del plan de área")
    st.caption("Dimensión 2 · Plan de área, cierre 2025. Cada celda muestra un nivel de la escala ordinal de 1A a 5.")
    st.plotly_chart(mapa_indicadores(dim2, orden), config=chart_config, theme=None, key="planes_manizales_indicadores")
    with st.expander("Ver niveles de la dimensión 2 por corte"):
        st.dataframe(niveles_dim2.reindex([c for c in orden if c in nivel_2025])[list(CORTES)].rename(columns=CORTES))

with st.expander("Cómo se construyó y alcance"):
    st.markdown(
        f"- La página recorre la [carpeta de planes de área]({CARPETA_URL}) y lee los archivos Word, Excel y PDF. "
        "Cada subcarpeta corresponde a un colegio. Otros formatos se listan, pero no se leen.\n"
        "- En cada documento se identifica el grado por el nombre de la hoja, la columna *Grado* o el encabezado "
        "de la sección. Luego se buscan palabras clave de cuatro prácticas: "
        "**secuencias y patrones** (algoritmos, secuencias, patrones), **programación** (Scratch, bloques, "
        "condicionales, Python), **datos y simulación** (hojas de cálculo, bases de datos, simulación) y "
        "**computación física** (micro:bit, Arduino, robótica, sensores).\n"
        "- Una mención es un fragmento del plan que nombra la práctica: muestra que el plan la propone, "
        "no cómo se realizó en clase. El número de menciones depende también de lo detallado que sea cada documento.\n"
        "- Los niveles vienen de la [hoja de indicadores de la dimensión 2]"
        "(https://docs.google.com/spreadsheets/d/e/2PACX-1vSnTVsXcL0Ag4rEfO0EmKu3NO-qPgnAlj1smalQE_CQlcop-00LyQ1KHemBf4xUp2CaLmbukJVz7SQw/pubhtml?gid=586390731&single=true)."
    )
    st.dataframe(documentos[["colegio", "Documento", "Estado"]].rename(columns={"colegio": "Colegio"}), hide_index=True)

st.divider()
st.write("© 2026 Universidad del Norte")
st.markdown(FOOTER_HTML.format(imagenes_base64=IMAGENES_BASE64), unsafe_allow_html=True)

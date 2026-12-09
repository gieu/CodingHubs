"""Resultados de estudiantes de Bucaramanga por nodo (2024-2026)."""
import pandas as pd
import plotly.express as px
import streamlit as st

from actions.observaciones_2026_actions import CATEGORY_COLORS, chart_config
from constants.footer_constants import FOOTER_HTML, IMAGENES_BASE64
from constants.header_constants import header
from utils.estudiantes_bucaramanga import (
    DESCRIPCIONES, MOTIVACION, NIVELES, SOURCE_URL, agregar, leer_consolidado, habilidades_nodo_vs_ciudad, niveles_nodo_vs_ciudad, porcentajes_niveles, ranking_nodos,
)

# Paleta compartida de las páginas de Manizales y Bucaramanga (observaciones, encuentros, marco).
TINTA, REJILLA, GRIS = "#282255", "#E8EEF5", "#8D8D96"
AZUL, VERDE, NARANJA, MORADO, ROJO, AMARILLO = CATEGORY_COLORS[:6]
COLORES_NIVEL = {"Básico": ROJO, "Intermedio": AMARILLO, "Avanzado": VERDE}
COLORES_AMBITO = {"Nodo": AZUL, "Bucaramanga": MORADO}
GRUPOS = {"Total": "total", "Mujeres": "mujeres", "Hombres": "hombres"}


def plot(fig, key, height=420):
    fig.update_layout(height=height, template="plotly_white", font=dict(color=TINTA, size=13), title=dict(x=0, font=dict(size=17)),
                      legend=dict(orientation="h", yanchor="bottom", y=1.1, x=0, title=None), margin=dict(l=40, r=40, t=120, b=40))
    fig.update_xaxes(gridcolor=REJILLA)
    fig.update_yaxes(gridcolor=REJILLA)
    # Sin modo editable: evita los textos "Click to enter…" dentro de las gráficas.
    st.plotly_chart(fig, width="stretch", config={**chart_config, "editable": False}, key=key)


def extremo(serie, funcion):
    valor = funcion(serie.round(1))
    return " / ".join(serie.index[serie.round(1).eq(valor)]), valor


header(TINTA)
st.title("Estudiantes 2026 · Bucaramanga")
st.caption("Resultados de pensamiento computacional por nodo: niveles 2024-2026, habilidades y motivación del corte final 2026.")

@st.cache_data(ttl=300)
def cargar():
    return agregar(leer_consolidado())


try:
    padron, niveles, habilidades, motivacion = cargar()
except Exception:
    st.error("No fue posible cargar el consolidado de estudiantes desde Drive. Verifica que el archivo permita lectura y vuelve a intentarlo.")
    st.markdown(f"[Abrir consolidado en Drive]({SOURCE_URL})")
    st.stop()
etiquetas = dict(zip(padron["nodo"], padron["nodo"] + " · " + padron["nombre"]))
col_nodo, col_grupo = st.columns([3, 2])
nodo = col_nodo.selectbox("Nodo", padron["nodo"], format_func=etiquetas.get)
grupo_label = col_grupo.radio("Grupo", list(GRUPOS), horizontal=True)
grupo = GRUPOS[grupo_label]

# --- Indicadores clave ---
hab = habilidades_nodo_vs_ciudad(habilidades, nodo, grupo)
cortes = niveles_nodo_vs_ciudad(niveles, nodo, grupo)
del_nodo = cortes[cortes["ambito"] == "Nodo"].set_index("anio")
pct = porcentajes_niveles(del_nodo)
ranking = ranking_nodos(niveles, habilidades, grupo)
total_nodos = len(ranking)

por_anio = del_nodo["encuestados"]
c1, c2, c3, c4 = st.columns(4, border=True)
c1.metric("Encuestados (promedio por año)", f"{por_anio.mean():.1f}".removesuffix(".0"),
          help="Promedio de encuestas de 2024, 2025 y 2026, como en el informe por nodo: "
               + " · ".join(f"{anio}: {int(v)}" for anio, v in por_anio.items()))
c2.metric("Encuestados 2026", int(por_anio.loc[2026]), f"{int(por_anio.loc[2026] - por_anio.loc[2025]):+d} vs 2025")
c3.metric("Nivel avanzado 2026", f"{pct.loc[2026, 'avanzado']:.1f} %",
          f"{pct.loc[2026, 'avanzado'] - pct.loc[2025, 'avanzado']:+.1f} pp vs 2025")
c4.metric("Puesto en % avanzado 2026", f"{ranking.loc[nodo, 'puesto_avanzado']} de {total_nodos}")
c5, c6 = st.columns(2, border=True)
if hab.empty:
    c5.metric("Mejor habilidad 2026", "Sin datos")
    c6.metric("Habilidad a reforzar 2026", "Sin datos")
else:
    mejor, valor_mejor = extremo(hab["promedio"], max)
    reforzar, valor_reforzar = extremo(hab["promedio"], min)
    c5.metric("Mejor habilidad 2026", mejor, f"{valor_mejor:.1f} % de respuestas correctas", delta_color="off", delta_arrow="off")
    c6.metric("Habilidad a reforzar 2026", reforzar, f"{valor_reforzar:.1f} % de respuestas correctas", delta_color="off", delta_arrow="off")
st.caption("El % por nivel se calcula sobre puntajes válidos de `puntaje_PC_estudiante` (básico ≤ 39, intermedio > 39 y ≤ 69, avanzado > 69), "
           "no sobre el total de encuestados. Mejor habilidad y habilidad a reforzar son los extremos de los promedios del corte final 2026.")

st.markdown("---")

# --- Habilidades 2026 ---
st.header("Habilidades 2026")
if hab.empty:
    st.info("No hay promedios de habilidades para este nodo y grupo.")
else:
    tabla_hab = hab.reset_index().melt(id_vars=["habilidad", "n"], value_vars=["promedio", "ciudad"], var_name="ambito", value_name="valor")
    tabla_hab["ambito"] = tabla_hab["ambito"].map({"promedio": "Nodo", "ciudad": "Bucaramanga"})
    tabla_hab["descripcion"] = tabla_hab["habilidad"].map(DESCRIPCIONES).fillna("")
    fig = px.bar(tabla_hab, y="habilidad", x="valor", color="ambito", barmode="group", orientation="h",
                 text=tabla_hab["valor"].map(lambda v: f"{v:.1f}"), color_discrete_map=COLORES_AMBITO,
                 hover_data={"descripcion": True}, labels={"descripcion": "Descripción", "habilidad": "Habilidad"},
                 category_orders={"habilidad": list(hab.index)}, title=f"Promedio por habilidad (0-100) · {grupo_label}")
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_xaxes(range=[0, 105], title="Promedio")
    fig.update_yaxes(title="")
    plot(fig, "habilidades", height=520)
    st.caption("Bucaramanga = promedio de los diez nodos, incluido el nodo seleccionado, ponderado por el número de estudiantes (n) de cada nodo.")
    st.markdown("\n".join(f"- **{h}:** {DESCRIPCIONES[h]}" for h in hab.index if h in DESCRIPCIONES))
    with st.expander("Ver cifras · Habilidades"):
        st.dataframe(hab.reset_index().assign(descripcion=lambda d: d["habilidad"].map(DESCRIPCIONES)).rename(columns={"habilidad": "Habilidad", "promedio": "Nodo", "ciudad": "Bucaramanga",
                                                      "diferencia": "Diferencia (pts)", "n": "n", "descripcion": "Descripción"}).round(1),
                     hide_index=True, width="stretch")

st.markdown("---")

# --- Niveles por año ---
st.header("Niveles de pensamiento computacional 2024-2026")
pct_cortes = porcentajes_niveles(cortes).rename(columns=dict(zip(NIVELES, COLORES_NIVEL)))
largo = cortes[["ambito", "anio"]].join(pct_cortes).melt(id_vars=["ambito", "anio"], var_name="Nivel", value_name="Porcentaje")
fig = px.bar(largo, x="anio", y="Porcentaje", color="Nivel", facet_col="ambito", color_discrete_map=COLORES_NIVEL,
             text=largo["Porcentaje"].map(lambda v: f"{v:.0f}%"), title=f"Distribución por nivel · {grupo_label}",
             category_orders={"ambito": ["Nodo", "Bucaramanga"]})
fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
fig.update_xaxes(type="category", title="")
fig.update_yaxes(range=[0, 100], ticksuffix="%", title="")
plot(fig, "niveles", height=460)
st.caption("Bucaramanga = suma de los diez nodos, incluido el nodo seleccionado.")
with st.expander("Ver cifras · Niveles"):
    st.dataframe(cortes.rename(columns={"ambito": "Ámbito", "anio": "Año", "encuestados": "Encuestados", "basico": "Básico",
                                        "intermedio": "Intermedio", "avanzado": "Avanzado"}), hide_index=True, width="stretch")

st.markdown("---")

# --- Motivación ---
st.header("Motivación 2026")
mot = motivacion.set_index("nodo")
tabla_mot = mot.loc[[nodo]].rename(index={nodo: "Nodo"})
tabla_mot.loc["Bucaramanga"] = mot.mean()
tabla_mot = tabla_mot.rename(columns=MOTIVACION).reset_index(names="ambito").melt(id_vars="ambito", var_name="Dimensión", value_name="Promedio")
nivel_mot = pd.cut(tabla_mot["Promedio"], [0, 33, 66, 100], labels=["bajo", "medio", "alto"], include_lowest=True)
fig = px.bar(tabla_mot, x="Dimensión", y="Promedio", color="ambito", barmode="group", color_discrete_map=COLORES_AMBITO,
             text=[f"{v:.1f} · {n}" for v, n in zip(tabla_mot["Promedio"], nivel_mot)],
             title="Promedios de motivación (0-100) · total del nodo")
fig.update_traces(textposition="inside", insidetextanchor="end", textfont=dict(color="white", size=13))
for umbral in (33, 66):
    fig.add_hline(y=umbral, layer="below", line=dict(color=GRIS, dash="dash", width=1), annotation_text=f"{umbral}",
                  annotation_position="right", annotation_font_color=GRIS)
fig.update_yaxes(range=[0, 105], title="")
fig.update_xaxes(title="")
plot(fig, "motivacion")
st.caption("Solo disponible para el total del nodo (sin desglose por sexo). Bucaramanga = media simple de los diez nodos, incluido el nodo seleccionado. "
           "Niveles del informe por nodo: bajo hasta 33, medio hasta 66 y alto por encima de 66 (líneas punteadas).")

st.markdown("---")

# --- Comparación entre nodos ---
st.header("Comparación entre nodos 2026")
comparacion = ranking.join(padron.set_index("nodo")["nombre"]).reset_index(names="nodo").sort_values("puesto_avanzado")
comparacion["Nodo"] = comparacion["nodo"].map(etiquetas)
fig = px.bar(comparacion, x="pct_avanzado", y="Nodo", orientation="h", text=comparacion["pct_avanzado"].map(lambda v: f"{v:.1f}%"),
             color=comparacion["nodo"].eq(nodo).map({True: "Nodo seleccionado", False: "Otros nodos"}),
             color_discrete_map={"Nodo seleccionado": AZUL, "Otros nodos": GRIS},
             title=f"% de estudiantes en nivel avanzado 2026 · {grupo_label}")
fig.update_yaxes(categoryorder="total ascending", title="")
fig.update_xaxes(range=[0, 100], ticksuffix="%", title="")
fig.update_traces(textposition="outside", cliponaxis=False)
plot(fig, "ranking", height=480)
with st.expander("Ver cifras · Comparación"):
    st.dataframe(comparacion[["Nodo", "pct_avanzado", "puesto_avanzado", "promedio_habilidades", "puesto_habilidades"]]
                 .rename(columns={"pct_avanzado": "% avanzado", "puesto_avanzado": "Puesto avanzado",
                                  "promedio_habilidades": "Promedio habilidades", "puesto_habilidades": "Puesto habilidades"}).round(1),
                 hide_index=True, width="stretch")

with st.expander("Fuente y criterios"):
    st.markdown(
        f"Calculado en vivo desde el [consolidado longitudinal]({SOURCE_URL}) en Drive (cortes `post_2024`, `post_2025` y `final_2026`; "
        "se excluye `pre_2024`), con los mismos criterios de los informes por nodo de Bucaramanga. Habilidades: promedio de las columnas "
        "`% Correctas - …` del corte final 2026. Motivación: promedio de `sentir`, `hacer` y `capacidad_decidir` del corte final 2026. "
        "Mujeres = total − hombres, así que incluye a quienes respondieron «Prefiero no decir».Actualización cada cinco minutos. Solo se muestran agregados por nodo, "
        "nunca datos individuales de estudiantes."
    )

st.markdown("---")
st.markdown(FOOTER_HTML.format(imagenes_base64=IMAGENES_BASE64), unsafe_allow_html=True)

"""Gráficas de observaciones 2026, calculadas sobre las respuestas disponibles."""

import math
import re
import textwrap
import unicodedata
from uuid import uuid4

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from utils.chart_config import get_chart_config


chart_config = {**get_chart_config(), "displaylogo": False}
# Misma paleta categórica y escala verde de Encuentros colaborativos.
CATEGORY_COLORS = [
    "#46BAD2", "#00A651", "#ff7f00", "#271D67", "#E74C3C",
    "#F39C12", "#34495E", "#16A085", "#E67E22", "#8E44AD",
]
GREEN_SCALE = [
    "#E8F5E8", "#C8E6C8", "#A5D6A7", "#81C784", "#66BB6A",
    "#4CAF50", "#43A047", "#388E3C", "#2E7D32", "#1B5E20",
]
MOMENT_COLORS = {
    "Pretest": CATEGORY_COLORS[0], "Postest": CATEGORY_COLORS[1],
    "2024_1": CATEGORY_COLORS[0], "2024_2": CATEGORY_COLORS[1],
    "2025_1": CATEGORY_COLORS[2], "2025_2": CATEGORY_COLORS[3],
    "2026_1": CATEGORY_COLORS[4],
}
HISTORICAL_COMPARISON_MOMENTS = ("2024_1", "2026_1")
ACTION_COLORS = {
    "Instrucción docente": CATEGORY_COLORS[0],
    "Interacción": CATEGORY_COLORS[1],
    "Gestión de aula": CATEGORY_COLORS[2],
    "Tareas no docente": CATEGORY_COLORS[3],
    "Sin dato": "#8D8D96",
}
INSTANT = "Número de instantánea"


def _normalized(value):
    if pd.isna(value):
        return ""
    text = unicodedata.normalize("NFKD", str(value).strip().lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _response(value, checklist=False):
    """No confundir 0 con una casilla marcada ni un vacío con una respuesta No."""
    text = _normalized(value)
    if not text or text in {"nan", "none", "<na>"}:
        return False if checklist else pd.NA
    if text in {"1", "1.0", "true", "si", "yes"} or re.match(r"^si\b", text):
        return True
    if text in {"0", "0.0", "false", "no"}:
        return False
    if text.startswith(("no aplica", "no se puede", "no fue posible")):
        return False if checklist else pd.NA
    if not checklist and re.match(r"^(no|parcialmente)\b", text):
        return False
    return True if checklist else pd.NA


def _flag(df, column, checklist=False):
    if column not in df:
        return pd.Series(pd.NA, index=df.index, dtype="boolean")
    return df[column].map(lambda value: _response(value, checklist)).astype("boolean")


def _prepare(source):
    df = source.copy().reset_index(drop=True)
    df.columns = [str(column).strip() for column in df.columns]
    if "momento" not in df:
        df["momento"] = "Período disponible"
    else:
        df["momento"] = df["momento"].map(
            lambda value: {"pre": "Pretest", "pretest": "Pretest", "post": "Postest", "postest": "Postest"}.get(
                _normalized(value), str(value).strip() if pd.notna(value) else "Sin momento"
            )
        )
    return df


def _moments(df):
    values = df["momento"].drop_duplicates().tolist()
    historical = [m for m in values if re.fullmatch(r"\d{4}_\d+", str(m))]
    other = [m for m in values if m not in {"Pretest", "Postest"} and m not in historical]
    return [m for m in ["Pretest", "Postest"] if m in values] + sorted(
        historical, key=lambda moment: tuple(map(int, moment.split("_")))
    ) + other


def _wrap(text, width=40):
    return "<br>".join(textwrap.wrap(str(text), width=width))


def _label(moment, n):
    """Nombre del momento con su N debajo, para leyendas y títulos."""
    return f"{moment}<br>n={int(n)}" if pd.notna(n) else str(moment)


def _show(fig, margin=None, legend=None):
    # Construir las trazas con listas evita arrays binarios incompatibles con
    # algunas versiones del frontend Streamlit y conserva los números reales.
    fig.update_layout(
        template="plotly_white", font=dict(color="#282255", size=13),
        title=dict(x=0, font=dict(size=17)),
        legend=legend or dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        margin=margin or dict(l=25, r=35, t=125, b=55),
    )
    st.plotly_chart(fig, config=chart_config, width="stretch", key=str(uuid4()))


def _missing(title, columns):
    st.info(f"{title}: la fuente actual no contiene los campos {', '.join(columns)}.")


def _percent_rows(df, mapping, checklist=False, totals=None):
    rows = []
    for moment in _moments(df):
        part = df[df["momento"] == moment]
        for column, label in mapping.items():
            if column not in part:
                continue
            responses = _flag(part, column, checklist)
            total = int(totals.get(moment, 0) if totals is not None else responses.notna().sum())
            if total and responses.notna().any():
                count = int(responses.fillna(False).sum())
                rows.append(dict(momento=moment, categoria=label, porcentaje=count / total * 100,
                                 cantidad=count, total=total))
    return pd.DataFrame(rows, columns=["momento", "categoria", "porcentaje", "cantidad", "total"])


def _bars(rows, title, colors=None, horizontal=True):
    if rows.empty:
        st.info(f"{title}: no hay respuestas disponibles para graficar.")
        return
    colors = colors or MOMENT_COLORS
    categories = rows["categoria"].drop_duplicates().tolist()
    fig = go.Figure()
    for index, moment in enumerate(_moments(rows)):
        part = rows[rows["momento"] == moment].set_index("categoria").reindex(categories)
        # No agregar un 0 a una categoría cuyo denominador no está disponible.
        values = [float(v) if pd.notna(v) else None for v in part["porcentaje"]]
        custom = [[int(row.cantidad), int(row.total), category]
                  if pd.notna(row.total) else [None, None, category]
                  for category, row in part.iterrows()]
        axis = {"x": values, "y": [_wrap(c) for c in categories], "orientation": "h"} if horizontal else {
            "x": [_wrap(c, 23) for c in categories], "y": values}
        fig.add_trace(go.Bar(
            **axis, name=_label(moment, part["total"].max()), marker_color=colors.get(moment, CATEGORY_COLORS[index % len(CATEGORY_COLORS)]),
            text=[f"{v:.1f}%" if v is not None else "" for v in values],
            textposition="outside", cliponaxis=False, customdata=custom,
            hovertemplate="%{customdata[2]}<br>%{text}<br>Observaciones: %{customdata[0]} de %{customdata[1]}<extra>%{fullData.name}</extra>",
        ))
    fig.update_layout(title=_wrap(title, 70), barmode="group",
                      height=max(400, len(categories) * 55 + 210) if horizontal else 460,
                      legend_title_text="Momento")
    if horizontal:
        fig.update_xaxes(range=[0, 112], ticksuffix="%", title="Porcentaje de observaciones")
        fig.update_yaxes(autorange="reversed", title=None)
    else:
        fig.update_yaxes(range=[0, 112], ticksuffix="%", title="Porcentaje de observaciones")
        fig.update_xaxes(title=None)
    _show(fig)


def _categorical_rows(df, column, totals=None):
    if column not in df:
        return pd.DataFrame(columns=["momento", "categoria", "porcentaje", "cantidad", "total"])
    clean = df.copy()
    clean[column] = clean[column].astype("string").str.strip().fillna("Sin dato").replace("", "Sin dato")
    if column == "grado":
        clean[column] = clean[column].str.replace("º", "°", regex=False)
    rows = clean.groupby(["momento", column], observed=True).size().reset_index(name="cantidad")
    categories = clean[column].drop_duplicates().tolist()
    totals = clean.groupby("momento").size() if totals is None else totals
    combinations = pd.MultiIndex.from_product(
        [_moments(clean), categories], names=["momento", column]
    )
    rows = rows.set_index(["momento", column]).reindex(combinations, fill_value=0).reset_index()
    rows["total"] = rows["momento"].map(totals)
    rows["porcentaje"] = rows["cantidad"] / rows["total"] * 100
    return rows.rename(columns={column: "categoria"})


def instantaneas(instantaneas, observaciones):
    st.subheader("Instantáneas")
    df = _prepare(instantaneas)
    totals_by_moment = _prepare(observaciones).groupby("momento").size()
    if df.empty:
        st.info("No hay instantáneas en los datos seleccionados.")
        return
    if INSTANT not in df:
        _missing("Instantáneas", [INSTANT])
        return
    df[INSTANT] = pd.to_numeric(df[INSTANT], errors="coerce")
    invalid = int(df[INSTANT].isna().sum())
    df = df.dropna(subset=[INSTANT])
    # Some exported slots have a snapshot number but no form answers.
    answer_columns = [
        "¿Qué está haciendo el/la docente ahora?", "accion_docente_cat", "accion_docente_clean",
        "interaccion", "interaccion_det", "participacion", "escucha", "notas", "preguntas",
        "socializacion", "socializacion_quien", "distraccion", "no_involucrados",
        "uso_tech", "uso_tech_quien", "trabajo_ind", "trabajo_grupo", "liderazgo", "autonomia", "comentarios",
        "¿Están haciendo uso de herramientas computacionales?",
        "¿Quiénes están haciendo uso de herramientas computacionales?",
    ]
    available_answers = [c for c in answer_columns if c in df]
    empty_slots = 0
    if available_answers:
        has_answer = df[available_answers].apply(
            lambda column: column.notna() & column.astype("string").str.strip().ne("").fillna(False)
        ).any(axis=1)
        empty_slots = int((~has_answer).sum())
        df = df[has_answer].copy()
    if empty_slots:
        st.caption(f"Se excluyen {empty_slots} filas con número de instantánea pero sin respuestas del formulario.")
    if df.empty:
        st.info("No hay números de instantánea válidos para graficar.")
        return
    st.caption(f"{len(df)} instantáneas con respuestas. Se incluyen todos los números con registros disponibles. "
               "Los porcentajes usan el total de clases observadas de cada momento, incluso si una clase no tiene respuesta en esa instantánea.")
    if invalid:
        st.caption(f"{invalid} registros sin número de instantánea quedan fuera de estos gráficos.")
    # Unificar variantes del formulario antes de contar acciones y categorías.
    if "accion_docente_clean" in df:
        aliases = {
            _normalized(label): action
            for action, labels in {
                "Hacer preguntas": [
                    "Hacer preguntas", "Está haciendo preguntas a toda la clase",
                    "Está haciendo preguntas a los/las estudiantes",
                ],
                "Retroalimentar trabajos": [
                    "Retroalimentar trabajos",
                    "Está retroalimentando el trabajo realizado por los/las estudiantes",
                    "Está retroalimentando el trabajo realizado por los/las estudiantes (en parejas o grupos)",
                ],
            }.items()
            for label in labels
        }
        canonical = df["accion_docente_clean"].map(lambda value: aliases.get(_normalized(value)))
        matched = canonical.notna()
        df.loc[matched, "accion_docente_clean"] = canonical[matched]
        df.loc[matched, "accion_docente_cat"] = "Interacción"
    if "accion_docente_cat" in df:
        clean = df.copy()
        clean["accion_docente_cat"] = clean["accion_docente_cat"].fillna("Sin dato")
        categories = sorted(clean["accion_docente_cat"].unique().tolist())
        palette = {c: ACTION_COLORS.get(c, CATEGORY_COLORS[i % len(CATEGORY_COLORS)])
                   for i, c in enumerate(categories)}
        moments = _moments(clean)
        moments = [moment for moment in moments if totals_by_moment.get(moment, 0) > 0]
        if not moments:
            st.info("No hay observaciones generales para calcular los porcentajes de instantáneas.")
            return
        columns = min(3, len(moments))
        rows = (len(moments) + columns - 1) // columns
        fig = make_subplots(
            rows=rows, cols=columns, shared_yaxes=True, shared_xaxes=True,
            subplot_titles=[f"{m} (n={int(totals_by_moment[m])})" for m in moments], horizontal_spacing=0.06, vertical_spacing=0.14,
        )
        shown_categories = set()
        for index, moment in enumerate(moments):
            row, col = divmod(index, columns)
            row += 1
            col += 1
            part = clean[clean["momento"] == moment]
            numbers = sorted(part[INSTANT].unique().tolist())
            total = int(totals_by_moment[moment])
            counts = part.groupby([INSTANT, "accion_docente_cat"]).size()
            for category in categories:
                values = [100 * counts.get((number, category), 0) / total for number in numbers]
                fig.add_trace(
                    go.Scatter(
                        x=numbers, y=values, mode="lines+markers", name=category,
                        showlegend=category not in shown_categories,
                        line=dict(color=palette[category]),
                        customdata=[[int(counts.get((n, category), 0)), total] for n in numbers],
                        hovertemplate="Instantánea %{x}<br>%{y:.1f}%<br>Observaciones: %{customdata[0]} de %{customdata[1]}<extra>%{fullData.name}</extra>",
                    ),
                    row=row, col=col,
                )
                shown_categories.add(category)
            fig.update_xaxes(tickmode="array", tickvals=numbers, title="Instantánea", row=row, col=col)
            fig.update_yaxes(range=[0, 105], title="Porcentaje (%)" if col == 1 else None, row=row, col=col)
        fig.update_layout(
            title="Distribución porcentual de observaciones por momento",
            height=max(420, rows * 290 + 120),
        )
        _show(
            fig,
            margin=dict(l=45, r=220, t=80, b=45),
            legend=dict(orientation="v", x=1.02, y=1, title="Observación"),
        )
    else:
        _missing("Distribución porcentual", ["accion_docente_cat"])

    if "accion_docente_clean" not in df:
        _missing("Acciones del docente", ["accion_docente_clean"])
        return
    df["accion_docente_clean"] = df["accion_docente_clean"].fillna("Sin dato")
    priority = ["Dar instrucciones", "Explicar temas", "Retroalimentar trabajos"]
    available = df["accion_docente_clean"].unique().tolist()
    actions = [action for action in priority if action in available]
    actions += sorted(action for action in available if action not in priority)
    for moment in _moments(df):
        total = int(totals_by_moment.get(moment, 0))
        if not total:
            continue
        part = df[df["momento"] == moment]
        numbers = sorted(part[INSTANT].unique().tolist())
        counts = part.groupby(["accion_docente_clean", INSTANT]).size().unstack(fill_value=0)
        counts = counts.reindex(index=actions, columns=numbers, fill_value=0)
        percentages = counts / total * 100
        fig = go.Figure(go.Heatmap(
            x=numbers, y=[_wrap(a) for a in actions], z=percentages.to_numpy().tolist(),
            colorscale=GREEN_SCALE, zmin=0, zmax=100,
            customdata=[[[int(count), total] for count in row] for row in counts.to_numpy()], texttemplate="%{z:.1f}%",
            colorbar=dict(title="Porcentaje"),
            hovertemplate="Acción: %{y}<br>Instantánea %{x}<br>%{z:.1f}%<br>Observaciones: %{customdata[0]} de %{customdata[1]}<extra></extra>",
        ))
        fig.update_layout(title=_wrap(f"¿Qué está haciendo el docente? — {moment} (n={total})", 70),
                          height=max(450, len(actions) * 38 + 170))
        fig.update_xaxes(tickmode="array", tickvals=numbers, title="Instantánea")
        fig.update_yaxes(autorange="reversed")
        _show(fig)


GENERAL_PRACTICES = {
    "objetivos_aprend": "Inicio de clase: Objetivos de Aprendizaje",
    "conoc_previos": "Inicio de clase: Conocimientos Previos",
    "conceptos_clave": "Inicio de clase: Conceptos Clave",
    "vocabulario_comp": "Desarrollo de clase: Vocabulario adecuado",
    "conexion_vida": "Desarrollo de clase: Conexión con la vida diaria",
    "prep_material": "Desarrollo de clase: Preparación de materiales",
    "gestion_material": "Desarrollo de clase: Gestión de materiales",
    "valoracion_esfuerzo": "Desarrollo de clase: Valoración del esfuerzo",
    "apoyo_estudiantes": "Desarrollo de clase: Apoyo a estudiantes",
    "uso_grafico_anclaje": "Cierre de clase: Gráfico de anclaje",
    "metacognicion": "Cierre de clase: Metacognición y reflexión",
}



def _comparison(rows, title, *, grouped=False):
    if rows.empty:
        st.info(f"{title}: no hay respuestas disponibles para comparar.")
        return
    categories = rows["categoria"].drop_duplicates().tolist()

    def category_axis(values):
        if grouped:
            groups, labels = zip(*(value.split(": ", 1) for value in values))
            return [list(groups), [_wrap(label) for label in labels]]
        return [_wrap(value) for value in values]

    moments = _moments(rows)
    endpoints = ["Pretest", "Postest"] if {"Pretest", "Postest"}.issubset(moments) else list(HISTORICAL_COMPARISON_MOMENTS)
    fig = go.Figure()
    for category in categories:
        part = rows[rows["categoria"] == category]
        if set(endpoints).issubset(part["momento"]):
            values = part.set_index("momento").loc[endpoints, "porcentaje"].tolist()
            fig.add_trace(go.Scatter(x=values, y=category_axis([category] * 2),
                                    mode="lines", line=dict(color="lightgray", width=2),
                                    showlegend=False, hoverinfo="skip"))
    for moment in moments:
        part = rows[rows["momento"] == moment]
        part_categories = part["categoria"].tolist()
        baseline = moment == "Pretest"
        fig.add_trace(go.Scatter(
            x=part["porcentaje"].tolist(),
            y=category_axis(part_categories),
            mode="markers+text", name=_label(moment, part["total"].max()),
            marker=dict(color=MOMENT_COLORS.get(moment, CATEGORY_COLORS[0]),
                        size=17 if baseline else 10,
                        symbol="circle-open" if baseline else "diamond",
                        line=dict(width=2)),
            text=[f"{v:.1f}%" for v in part["porcentaje"]],
            textposition="top left" if baseline else "bottom right",
            cliponaxis=False,
            customdata=part[["cantidad", "total"]].assign(categoria=part_categories).values.tolist(),
            hovertemplate="%{customdata[2]}<br>%{x:.1f}%<br>Respuestas Sí: %{customdata[0]} de %{customdata[1]}<extra>%{fullData.name}</extra>",
        ))
    fig.update_layout(title=title, height=max(600 if grouped else 440, len(categories) * 48 + 200))
    fig.update_xaxes(range=[-5, 112], ticksuffix="%", title="Porcentaje de clases observadas")
    fig.update_yaxes(gridcolor="lightgray", gridwidth=1, showgrid=True,
                     autorange="reversed", title=None)
    if not grouped:
        fig.update_yaxes(categoryorder="array", categoryarray=category_axis(categories), automargin=True)
    _show(fig, margin=dict(l=300 if grouped else 25, r=35, t=125, b=55))


# Mismas etiquetas que el tablero de colprograma.
GENDER_PRACTICES = {
    "equidad_corrige_sexismo": "Corrección de sexismo",
    "equidad_liderazgo_fem": "Liderazgo femenino",
    "equidad_acciones_afirm": "Acciones afirmativas",
    "equidad_reflexion": "Reflexión sobre equidad",
    "equidad_lenguaje_inc": "Lenguaje inclusivo",
    "equidad_ninguna": "Ninguna práctica observada",
    "equidad_otra": "Otra práctica",
}


def _gender_practices(df):
    st.subheader("Prácticas pedagógicas en pro de la equidad de género")
    equity = {c: label for c, label in GENDER_PRACTICES.items() if c in df}
    if not equity:
        _missing("Prácticas de equidad de género", list(GENDER_PRACTICES))
        return
    st.caption("Cada minigráfica muestra el porcentaje de observaciones en las que se registró la práctica. "
               "Es una pregunta de selección múltiple: una clase puede incluir varias prácticas y, por tanto, "
               "los porcentajes no suman 100%.")
    totals = df.groupby("momento").size()
    rows = _percent_rows(df, equity, checklist=True, totals=totals)
    if rows.empty:
        st.info("Prácticas de equidad de género: no hay respuestas disponibles para graficar.")
        return
    moments = _moments(rows)
    # Una práctica sin ningún registro solo dibuja ceros: se nombra en una nota en vez de ocupar un panel.
    with_data = rows.groupby("categoria")["cantidad"].sum()
    empty = [label for label in equity.values() if with_data.get(label, 0) == 0]
    labels = [label for label in equity.values() if label not in empty]
    rows = rows[rows["categoria"].isin(labels)].copy()
    if rows.empty:
        st.info("Prácticas de equidad de género: ningún observador registró estas prácticas en la selección.")
        return
    rows["momento_n"] = rows["momento"].map(lambda m: f"{m} (n={int(totals[m])})")
    fig = px.bar(
        rows, x="porcentaje", y="momento_n", color="categoria", facet_col="categoria",
        facet_col_wrap=3, facet_row_spacing=0.16, facet_col_spacing=0.11, orientation="h",
        text="porcentaje", custom_data=["cantidad", "total"],
        color_discrete_map=dict(zip(GENDER_PRACTICES.values(), CATEGORY_COLORS)),
        category_orders={"momento_n": [f"{m} (n={int(totals[m])})" for m in moments], "categoria": labels},
        labels={"porcentaje": "Observaciones (%)"},
    )
    fig.update_traces(
        texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False,
        hovertemplate="Momento: %{y}<br>Observaciones: %{customdata[0]} de %{customdata[1]}"
                      "<br>Porcentaje: %{x:.1f}%<extra></extra>",
    )
    fig.for_each_annotation(lambda a: a.update(text=f"<b>{a.text.split('=')[-1]}</b>",
                                               font=dict(size=14, color="#282255"), yshift=8))
    axis_max = min(100, max(20, int(math.ceil(rows["porcentaje"].max() * 1.1 / 10) * 10)))
    # Margen extra a la derecha para que la etiqueta de una barra al 100% no se corte.
    ticks = list(range(0, axis_max + 1, 20 if axis_max > 60 else 10))
    fig.update_xaxes(range=[0, axis_max * 1.15], tickvals=ticks, ticktext=[f"{t}%" for t in ticks],
                     showticklabels=True, title="Observaciones (%)",
                     showgrid=True, gridcolor="#E8EEF5", zeroline=True, zerolinecolor="#8D8D96")
    # Espacio arriba y abajo para que las barras no toquen el título del panel.
    fig.update_yaxes(title="", showticklabels=True, range=[-0.7, len(moments) - 0.3],
                     ticks="outside", ticklen=8, tickcolor="rgba(0,0,0,0)")
    fig.update_layout(title="Porcentaje de observaciones con cada práctica de equidad de género",
                      height=120 + 380 * math.ceil(len(labels) / 3), showlegend=False, bargap=0.3,
                      uniformtext=dict(minsize=11, mode="show"))
    _show(fig, margin=dict(l=55, r=45, t=110, b=65))
    if empty:
        st.caption(f"Sin registros en ningún momento (no se grafican): {', '.join(empty)}. "
                   "Ningún observador marcó estas opciones en las fuentes seleccionadas.")


def _class_gender(df):
    st.subheader("Composición del curso por género")
    columns = ["est_femenino", "est_masculino"]
    if any(c not in df for c in columns):
        _missing("Composición del curso por género", [c for c in columns if c not in df])
        return
    counts = df[columns].apply(pd.to_numeric, errors="coerce")
    valid = counts.notna().all(axis=1)
    data = counts[valid].groupby(df.loc[valid, "momento"]).agg(["sum", "size"])
    if data.empty:
        st.info("Composición del curso por género: no hay conteos de estudiantes registrados.")
        return
    moments = [m for m in _moments(df) if m in data.index]
    st.caption("Porcentaje de estudiantes mujeres y hombres presentes en las clases observadas de cada momento. "
               "Se suman los estudiantes de todas las clases del momento; n indica el número de clases.")
    fig = go.Figure()
    for column, name, color in [("est_femenino", "Mujeres", "#ff7f00"), ("est_masculino", "Hombres", "#00A651")]:
        students = [int(data.loc[m, (column, "sum")]) for m in moments]
        totals = [int(data.loc[m, ("est_femenino", "sum")] + data.loc[m, ("est_masculino", "sum")]) for m in moments]
        pct = [s / t * 100 if t else 0 for s, t in zip(students, totals)]
        fig.add_trace(go.Bar(
            y=[f"{m} (n={int(data.loc[m, (column, 'size')])})" for m in moments], x=pct, name=name,
            orientation="h", marker_color=color, text=[f"{v:.1f}% ({s})" for v, s in zip(pct, students)],
            textposition="inside", insidetextanchor="middle", textfont=dict(color="white", size=13),
            customdata=[[s, t] for s, t in zip(students, totals)],
            hovertemplate=f"{name}: %{{customdata[0]}} de %{{customdata[1]}} estudiantes<br>%{{x:.1f}}%<extra></extra>",
        ))
    fig.update_layout(title="Composición por género de los cursos observados", barmode="stack",
                      height=160 + 62 * len(moments), bargap=0.3, legend_traceorder="normal")
    fig.update_xaxes(range=[0, 100], ticksuffix="%", title="Estudiantes (%)", gridcolor="#E8EEF5")
    fig.update_yaxes(title=None, autorange="reversed", ticks="outside", ticklen=8, tickcolor="rgba(0,0,0,0)")
    _show(fig)
    if "total_estudiantes" in df:
        total = pd.to_numeric(df.loc[valid, "total_estudiantes"], errors="coerce")
        mismatch = int((counts.loc[valid].sum(axis=1) != total).sum())
        if mismatch:
            st.caption(f"Nota: en {mismatch} clase(s) mujeres + hombres no coincide con el total de estudiantes "
                       "registrado; los porcentajes usan la suma de mujeres y hombres.")


def observaciones_generales(obs_generales, momentos_practicas=None):
    st.subheader("Observaciones Generales")
    df = _prepare(obs_generales)
    if df.empty:
        st.info("No hay observaciones generales en los datos seleccionados.")
        return
    st.caption(f"{len(df)} observaciones de clase. Los porcentajes de prácticas usan el total de clases observadas "
               "de cada momento. Solo las respuestas Sí suman al numerador; los vacíos y No aplica permanecen en el denominador.")
    absent = [c for c in GENERAL_PRACTICES if c not in df]
    if absent:
        _missing("Prácticas generales no disponibles", absent)
    practices = df if momentos_practicas is None else df[df["momento"].isin(momentos_practicas)]
    _comparison(
        _percent_rows(practices, GENERAL_PRACTICES, totals=df.groupby("momento").size()),
        "Porcentaje de observaciones con respuesta Sí en cada práctica",
        grouped=True,
    )

    _gender_practices(df)
    _class_gender(df)

    st.subheader("Uso de guías de aprendizaje")
    if "guia_pedagogica" not in df:
        _missing("Uso de guías", ["guia_pedagogica"])
        return
    guide_flag = _flag(df, "guia_pedagogica")
    guides = df.copy()
    guides["uso_guia"] = guide_flag.map({True: "Sí", False: "No"}).fillna("Sin dato / No aplica")
    _bars(_categorical_rows(guides, "uso_guia"), "Distribución de observaciones según uso de guías", horizontal=False)
    users = df[guide_flag.fillna(False)].copy()
    users_2026 = users[users["momento"].astype("string").str.startswith("2026", na=False)]
    if not users_2026.empty and "asignatura" in users_2026:
        subjects = users_2026["asignatura"].astype("string").str.strip().fillna("Sin asignatura registrada").replace("", "Sin asignatura registrada").value_counts()
        st.caption("Uso de guías en 2026 por asignatura (clases observadas): " +
                   "; ".join(f"{subject}: {count}" for subject, count in subjects.items()) + ".")
    elif df["momento"].astype("string").str.startswith("2026", na=False).any():
        st.caption("No hay uso de guías con asignatura registrada en las observaciones seleccionadas de 2026.")

    st.subheader("Grado observado vs Grado de guía")
    if all(c in users for c in ["grado", "grado_guia"]):
        grades = users[users["momento"].astype("string").str.startswith("2026", na=False)].copy()
        for col in ["grado", "grado_guia"]:
            grades[col] = pd.to_numeric(grades[col].astype("string").str.extract(r"(\d+)", expand=False), errors="coerce")
        grades = grades.dropna(subset=["grado", "grado_guia"])
        if grades.empty:
            st.info("No hay observaciones con uso de guía y ambos grados registrados.")
        else:
            st.caption(f"{len(grades)} observaciones con guía y ambos grados registrados. El número y el tamaño de cada punto indican cuántas observaciones tiene ese par; la diagonal marca grados iguales. Por encima, la guía indica un grado mayor que el observado; por debajo, uno menor.")
            counts = grades.groupby(["momento", "grado", "grado_guia"]).size().reset_index(name="cantidad")
            fig = go.Figure()
            axis_min, axis_max = -0.5, 11.5
            fig.add_trace(go.Scatter(
                x=[0, 11], y=[0, 11], mode="lines",
                name="Mismo grado", line=dict(color="#8D8D96", dash="dash", width=1.5),
                hoverinfo="skip",
            ))
            for i, moment in enumerate(_moments(counts)):
                part = counts[counts["momento"] == moment]
                fig.add_trace(go.Scatter(
                    x=part["grado"].tolist(), y=part["grado_guia"].tolist(), mode="markers+text",
                    name=_label(moment, part["cantidad"].sum()), marker=dict(color=MOMENT_COLORS.get(moment, CATEGORY_COLORS[i % len(CATEGORY_COLORS)]),
                                            size=(part["cantidad"] * 5 + (24 if moment == "Pretest" else 12)).tolist(),
                                            symbol={"Pretest": "circle-open", "Postest": "diamond"}.get(moment, "circle"),
                                            line=dict(width=2), opacity=0.9),
                    text=part["cantidad"].astype(str).tolist(),
                    textposition=["bottom center" if grade == 11 else "top center"
                                  for grade in part["grado_guia"]],
                    customdata=part["cantidad"].tolist(),
                    hovertemplate="Grado observado %{x}<br>Grado de guía %{y}<br>Observaciones: %{customdata}<extra>%{fullData.name}</extra>"))
            fig.update_layout(title="Grado observado vs grado de guía", height=620)
            grade_ticks = list(range(12))
            fig.update_xaxes(title="Grado observado", tickmode="array", tickvals=grade_ticks,
                             range=[axis_min, axis_max])
            fig.update_yaxes(title="Grado de guía", tickmode="array", tickvals=grade_ticks,
                             range=[axis_min, axis_max])
            _, chart_column, _ = st.columns([1, 3, 1])
            with chart_column:
                _show(fig)
    else:
        _missing("Comparación de grados", [c for c in ["grado", "grado_guia"] if c not in users])

    st.subheader("Distribución de observaciones con uso de guías de aprendizaje")
    st.caption(f"{len(users)} observaciones con respuesta Sí al uso de guías. "
               "Los porcentajes usan el total de clases observadas de cada momento.")
    totals = df.groupby("momento").size()
    for column, label in {"sexo_docente": "Sexo del docente", "grado": "Grado observado", "asignatura": "Asignatura"}.items():
        if column not in users:
            _missing(label, [column])
            continue
        _bars(_categorical_rows(users, column, totals), f"Observaciones con uso de guías por {label.lower()}", horizontal=False)


PRIMM = {
    "Predecir": {"act_conectada_predecir": "Presenta código y pregunta qué hará"},
    "Ejecutar": {"act_conectada_ejecutar_replicar": "Replican código presentado", "act_conectada_ejecutar_entregar": "Ejecutan código entregado"},
    "Investigar": {"act_conectada_investigar_libre": "Exploración libre", "act_conectada_investigar_guiada": "Exploración guiada", "act_conectada_investigar_compartir": "Comparten hallazgos"},
    "Modificar": {"act_conectada_modificar_ind": "Cambios independientes", "act_conectada_modificar_docente": "Cambios liderados por docente", "act_conectada_modificar_apoyo": "Cambios con apoyo ocasional"},
    "Hacer": {"act_conectada_hacer_ind": "Reto individual", "act_conectada_hacer_apoyo": "Reto con apoyo", "act_conectada_hacer_replicar": "Replican solución del docente"},
}


def _group_detail(df, mapping, title, checklist=False, horizontal=True, totals=None):
    missing = [c for c in mapping if c not in df]
    if missing:
        _missing(title + " (campos no disponibles)", missing)
    _bars(_percent_rows(df, mapping, checklist, totals), title, horizontal=horizontal)


def observaciones_ti(obs_generales):
    df = _prepare(obs_generales)
    st.subheader("Actividades conectadas y desconectadas")
    required = ["act_conectada_presente", "act_desconectada_presente"]
    if not all(c in df for c in required):
        _missing("Tipos de actividad", [c for c in required if c not in df])
        return
    connected = _flag(df, required[0])
    disconnected = _flag(df, required[1])
    valid = connected.notna() & disconnected.notna()
    if not valid.any():
        st.info("No hay respuestas sobre actividades TI en la fuente actual.")
        return
    totals = df.groupby("momento").size()
    def classify(index):
        if not valid[index]:
            return "Sin dato"
        c, d = bool(connected[index]), bool(disconnected[index])
        return "Ambas" if c and d else "Conectada" if c else "Desconectada" if d else "Ninguna"
    classified = df.copy()
    classified["tipo_actividad"] = [classify(i) for i in classified.index]
    st.caption(f"{int(valid.sum())} de {len(df)} observaciones con respuesta válida en ambos tipos de actividad. "
               "Se cuentan observaciones de clase, no docentes únicos. Todos los porcentajes de esta sección "
               "usan el total de clases observadas de cada momento.")
    _bars(_categorical_rows(classified, "tipo_actividad"), "Distribución de observaciones según tipo de actividad", horizontal=False)

    st.subheader("Prácticas en actividades desconectadas")
    disconnected_df = df[disconnected.fillna(False)].copy()
    st.caption(f"{len(disconnected_df)} observaciones con actividad desconectada.")
    _group_detail(disconnected_df, {
        "act_desconectada_compartir": "Estudiantes comparten la solución",
        "act_desconectada_cierre": "Onda semántica: cierre relacionado con el tema",
        "act_desconectada_eficacia": "Aplicación efectiva de conceptos o subhabilidades",
    }, "Prácticas en actividades desconectadas", totals=totals)

    st.subheader("Prácticas en actividades conectadas")
    connected_df = df[connected.fillna(False)].copy()
    st.caption(f"{len(connected_df)} observaciones con actividad conectada. Las casillas sin seleccionar cuentan como 0; "
               "cada observación se cuenta una vez por grupo PRIMM. Las categorías pueden coincidir.")
    group_df = connected_df[["momento"]].copy()
    group_map = {}
    for group, mapping in PRIMM.items():
        available = [c for c in mapping if c in connected_df]
        if available:
            group_df[group] = pd.concat([_flag(connected_df, c, True).fillna(False) for c in available], axis=1).any(axis=1)
            group_map[group] = group
    _bars(_percent_rows(group_df, group_map, totals=totals), "Observaciones por grupo PRIMM", horizontal=False)
    st.subheader("Distribución por práctica dentro de cada grupo PRIMM")
    for group, mapping in PRIMM.items():
        if group not in group_df:
            _missing(f"PRIMM: {group}", list(mapping))
            continue
        subset = connected_df[group_df[group]].copy()
        st.caption(f"{group}: {len(subset)} observaciones con al menos una práctica de este grupo.")
        _group_detail(subset, mapping, f"PRIMM — {group}: distribución por práctica", checklist=True, totals=totals)

    st.subheader("Estrategias conectadas")
    _group_detail(connected_df, {
        "estrategia_pares": "Programación por pares", "estrategia_parsons": "Preguntas de Parsons",
        "estrategia_vivo": "Programación en vivo", "estrategia_lectura": "Lectura de código",
        "estrategia_evaluacion": "Evaluación de pares", "estrategia_proyectos": "Aprendizaje basado en proyectos",
        "estrategia_diseno": "Pensamiento de diseño", "estrategia_tinkering": "Tinkering",
        "estrategia_ninguna": "No se observa ninguna estrategia",
    }, "Estrategias en observaciones con actividad conectada", checklist=True, totals=totals)


def observaciones_stem(obs_generales):
    df = _prepare(obs_generales)
    st.subheader("Subhabilidades y Weintrop")
    main = {"practicas_datos": "Prácticas de datos", "practicas_programacion": "Prácticas de programación",
            "simulaciones": "Simulaciones", "pensamiento_sistemico": "Pensamiento sistémico"}
    required = ["subhabilidades_comp", *main]
    if not all(c in df for c in required):
        _missing("Análisis STEM de subhabilidades y Weintrop", [c for c in required if c not in df])
        return
    sub = _flag(df, "subhabilidades_comp")
    flags = pd.concat([_flag(df, c) for c in main], axis=1)
    valid = sub.notna() & flags.notna().all(axis=1)
    total_by_moment = df.groupby("momento").size()
    valid_by_moment = df[valid].groupby("momento").size()
    completeness = "; ".join(
        f"{moment}: {int(valid_by_moment.get(moment, 0))}/{int(total_by_moment.get(moment, 0))}"
        for moment in _moments(df)
    )
    st.caption(f"Respuestas completas de subhabilidades y Weintrop por momento: {completeness}.")
    without_data = [moment for moment in _moments(df) if valid_by_moment.get(moment, 0) == 0]
    if without_data:
        st.info(f"Sin datos válidos de subhabilidades y Weintrop en: {', '.join(without_data)}. "
                "Estos momentos tienen clases observadas, pero faltan respuestas en la fuente para calcular estas gráficas; no equivalen a 0%.")
    if not valid.any():
        return
    st.caption("Todos los porcentajes de esta sección usan el total de clases observadas de cada momento; "
               "las clases que no aplican una práctica o no tienen respuesta cuentan en el denominador.")
    weintrop = flags.fillna(False).any(axis=1)
    typed = df.copy()
    typed["tipo_practica"] = [
        "Sin dato" if not valid[i] else "Ambas" if sub[i] and weintrop[i] else "Solo subhabilidades" if sub[i]
        else "Solo Weintrop" if weintrop[i] else "Ninguna"
        for i in typed.index]
    _bars(_categorical_rows(typed, "tipo_practica"), "Distribución de observaciones según tipo de práctica STEM", horizontal=False)
    st.subheader("Detalle de subhabilidades aplicadas")
    subskills_title = "Subhabilidades en observaciones que las aplican"
    subskills = {
        "descomposicion": "Descomposición", "patrones": "Patrones", "algoritmico": "Pensamiento algorítmico",
        "depuracion": "Depuración", "abstraccion": "Abstracción", "logico": "Pensamiento lógico",
    }
    absent = [column for column in subskills if column not in df]
    if absent:
        _missing(subskills_title + " (campos no disponibles)", absent)
    comparison = df[sub.fillna(False) & df["momento"].isin(HISTORICAL_COMPARISON_MOMENTS)]
    _comparison(_percent_rows(comparison, subskills, totals=total_by_moment), subskills_title)
    st.subheader("Detalle de prácticas de Weintrop aplicadas")
    _group_detail(df[weintrop].copy(), main, "Distribución general de prácticas de Weintrop", horizontal=False,
                  totals=total_by_moment)
    dimensions = {
        "practicas_datos": {"recoleccion_datos": "Recolección de datos", "patrones_datos": "Patrones en datos", "organizacion_datos": "Organización de datos", "visualizacion_datos": "Visualización de datos"},
        "practicas_programacion": {"descomposicion_prog": "Descomposición", "instrucciones_prog": "Instrucciones paso a paso", "codificacion": "Codificación", "depuracion_prog": "Depuración"},
        "simulaciones": {"uso_simuladores": "Uso de simuladores", "evaluacion_simulaciones": "Evaluación de simulaciones"},
        "pensamiento_sistemico": {"datos_numericos": "Datos numéricos", "relaciones_numericas": "Relaciones numéricas", "impacto_variables": "Impacto de variables"},
    }
    for column, mapping in dimensions.items():
        _group_detail(df[_flag(df, column).fillna(False)].copy(), mapping, f"{main[column]}: distribución por subpráctica",
                      horizontal=False, totals=total_by_moment)

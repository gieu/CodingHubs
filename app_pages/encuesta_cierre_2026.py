import inspect
from urllib.error import URLError

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from actions.marco_actions import centrar_texto
from constants.footer_constants import FOOTER_HTML, IMAGENES_BASE64
from constants.header_constants import header
from utils.biobots_bucaramanga import AGREEMENT, clean, wrapped
from utils.chart_config import get_chart_config
from utils.encuesta_cierre import (
    APLICACION, CONOCIMIENTO, DOCENTES_URL, HISTORICO_2024_URL, HISTORICO_2025_URL, MASTERS_URL, PREFIJO_APLICACION,
    SIN_IMPLEMENTACION, PREFIJO_CONOCIMIENTO, PREFIJO_SATISFACCION, columna, conteo_grados, distribucion_global,
    distribucion_por_area, estudiantes, preparar, preparar_2024, preparar_2025, puntajes, resumen_escala,
)

# ==========================================
# SISTEMA VISUAL (paletas validadas con el validador de daltonismo y contraste)
# ==========================================
# Misma fuente que el CSS global de la app (header_constants); sin comillas internas, que Plotly invalida.
FUENTE = 'Segoe UI, Tahoma, Geneva, Verdana, sans-serif'
TINTA, TINTA_2, REJILLA, EJE, FONDO = '#191919', '#666666', '#e7e7e7', '#c2c2c2', '#ffffff'
RAMPA = ['#84b9f3', '#519ced', '#2370cd', '#0f4a96']  # escalas ordinales de 4 niveles (claro = menos)
ACUERDO_COLORES = ['#c93a3a', '#f09595', '#d9d9d9', '#84b9f3', '#1757ac']  # divergente: desacuerdo · neutro · acuerdo
GRUPO = {'Coding Hub Masters': '#257de0', 'Docentes acompañados': '#f47230'}
CORTO = {'Coding Hub Masters': 'Masters', 'Docentes acompañados': 'Docentes'}
ANIO = {'2024': '#84b9f3', '2025': '#2370cd', '2026': '#0f4a96'}  # rampa ordinal: más oscuro = más reciente
ANIOS = tuple(ANIO)
SEXO = {'Niñas': '#6a4ce2', 'Niños': '#00b894'}
CLAROS = {'#84b9f3', '#d9d9d9', '#f09595', '#00b894'}
SEGMENTOS = {
    'Sexo': 'Sexo',
    'Área de enseñanza': 'Seleccione su área principal',
    'Nivel educativo': 'Seleccione el nivel educativo',
    'Cohorte': 'Cohorte',
    'Tipo de docente': 'Tipo de docente',
    'Institución educativa': 'Por favor seleccione su Institución',
}
# editable=False: el modo edición del proyecto muestra "Click to enter…" en títulos vacíos y descoloca la leyenda.
# height y delta_arrow de st.metric no existen en versiones anteriores de Streamlit (producción): se usan si están.
_PARAMS_METRIC = inspect.signature(st.metric).parameters
METRIC_EXTRA = {k: v for k, v in (('height', 'stretch'), ('delta_arrow', 'off')) if k in _PARAMS_METRIC}
CHART_CONFIG = {**get_chart_config(), 'editable': False, 'displaylogo': False,
                'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'autoScale2d']}


@st.cache_data(ttl=600)
def cargar(url):
    return preparar(pd.read_csv(url))


@st.cache_data(ttl=3600)
def cargar_2025():
    return preparar_2025(pd.read_csv(HISTORICO_2025_URL))


@st.cache_data(ttl=3600)
def cargar_2024():
    return preparar_2024(pd.read_csv(HISTORICO_2024_URL))


def estilo(fig, titulo, subtitulo=None, alto=None, leyenda=True, filas_leyenda=1):
    """Tipografía, tintas y rejilla comunes a todas las gráficas de la página."""
    sub = f"<br><span style='font-size:13px;color:{TINTA_2}'>{subtitulo}</span>" if subtitulo else ''
    fig.update_layout(
        title=dict(text=f'<b>{titulo}</b>{sub}', x=0, xref='container', xanchor='left', y=1, yref='container',
                   yanchor='top', pad=dict(t=14, l=12), font=dict(size=17, color=TINTA)),
        font=dict(family=FUENTE, size=13, color=TINTA),
        paper_bgcolor=FONDO, plot_bgcolor=FONDO,
        margin=dict(l=8, r=40, t=46 + (20 if subtitulo else 0) + (22 * filas_leyenda + 4 if leyenda else 0), b=40),
        showlegend=leyenda,
        # La leyenda se ancla al área del gráfico: con xref='container' Plotly empuja el margen izquierdo.
        legend=dict(orientation='h', x=0, xanchor='left', y=1, yanchor='bottom', title_text='', traceorder='normal',
                    bgcolor='rgba(0,0,0,0)',
                    font=dict(size=12, color=TINTA_2)),
        hoverlabel=dict(bgcolor=FONDO, bordercolor=EJE, font=dict(family=FUENTE, size=13, color=TINTA)),
        barcornerradius=4,
    )
    if alto:
        fig.update_layout(height=alto)
        # La leyenda horizontal baja unos píxeles bajo y=1 y tapaba la primera barra: se sube ~8 px.
        if leyenda:
            fig.update_layout(legend_y=1 + 8 / max(100, alto - fig.layout.margin.t - 40))
    ejes = dict(gridcolor=REJILLA, linecolor=EJE, zeroline=False, automargin=True, tickfont=dict(color=TINTA_2),
                title_font=dict(size=12, color=TINTA_2))
    fig.update_xaxes(**ejes)
    fig.update_yaxes(**ejes)
    return fig


def mostrar(fig, clave, tabla=None):
    st.plotly_chart(fig, config=CHART_CONFIG, theme=None, key=clave)
    if tabla is not None:
        with st.expander("Ver datos"):
            st.dataframe(tabla, width='stretch')


def encabezado(titulo, subtitulo, leyenda, filas_leyenda=1):
    """Título, subtítulo y leyenda con el mismo estilo que los títulos de Plotly de la página."""
    items = ''.join(
        f"<span style='display:inline-flex;align-items:center;gap:6px;margin-right:18px;white-space:nowrap'>"
        f"<span style='width:11px;height:11px;border-radius:2px;background:{color}'></span>{nombre}</span>"
        for nombre, color in leyenda)
    st.markdown(
        f"<div style='padding:6px 0 0 12px;font-family:{FUENTE}'>"
        f"<div style='font-size:17px;font-weight:700;color:{TINTA};line-height:1.3'>{titulo}</div>"
        f"<div style='font-size:13px;color:{TINTA_2}'>{subtitulo}</div>"
        f"<div style='display:flex;flex-wrap:wrap;align-content:flex-end;row-gap:4px;margin-top:12px;font-size:12px;"
        f"color:{TINTA_2};min-height:{20 * filas_leyenda}px'>{items}</div></div>", unsafe_allow_html=True)


def barras_escala(datos, eje, orden, colores, titulo, subtitulo, clave, ordenar=True, ancho=52, mostrar_n=True,
                  filas_leyenda=1, todas=None):
    """Barras 100% apiladas para escalas ordenadas; filas ordenadas de mejor a peor resultado."""
    datos = datos[datos['n'] > 0]
    if datos.empty:
        st.info("No hay respuestas para esta pregunta.")
        return
    peso = {r: i for i, r in enumerate(orden)}
    puntaje = (datos['Respuesta'].map(peso) * datos['Porcentaje']).groupby(datos[eje], sort=False).sum()
    filas = list(puntaje.sort_values(ascending=False).index) if ordenar else list(puntaje.index)
    filas = list(todas) if todas else filas  # todas: filas fijas; las que no tienen respuestas dicen "Sin datos"
    base = datos.groupby(eje)['Base'].first()
    bases_distintas = base.nunique() > 1
    etiquetas = [wrapped(str(f), ancho) + (f"<br><span style='font-size:11px;color:{TINTA_2}'>Sin datos</span>"
                                          if f not in base.index else
                                          f"<br><span style='color:{TINTA_2}'>n = {base[f]}</span>"
                                          if mostrar_n and bases_distintas else '')
                 for f in filas]
    if mostrar_n and not bases_distintas:
        subtitulo = f'{subtitulo} · {base.iloc[0]} respuestas por pregunta'
    fig = go.Figure()
    for respuesta, color in zip(orden, colores):
        d = datos[datos['Respuesta'] == respuesta].set_index(eje).reindex(filas)
        if d['n'].isna().all():
            continue
        pct = d['Porcentaje'].fillna(0)
        fig.add_bar(
            name=respuesta, orientation='h', x=pct, y=etiquetas,
            marker=dict(color=color, line=dict(color=FONDO, width=2)),
            # Horizontal siempre; en segmentos angostos se omite (el valor queda en el tooltip y en "Ver datos").
            text=[f'{p:.0f}%' if p >= 9 else '' for p in pct], textposition='inside', insidetextanchor='middle',
            textangle=0,
            textfont=dict(color=TINTA if color in CLAROS else '#ffffff', size=12),
            customdata=list(zip(d['n'].fillna(0).astype(int), base.reindex(filas))),
            hovertemplate=f'<b>{respuesta}</b><br>%{{x:.1f}}% · %{{customdata[0]}} de %{{customdata[1]}}<extra></extra>',
        )
    lineas = max(e.count('<br>') + 1 for e in etiquetas)
    alto_fila = max(42, 18 * lineas + 18)
    # Título y leyenda en HTML: se envuelven según el ancho real y nunca se montan sobre la gráfica.
    encabezado(titulo, subtitulo, [(t.name, t.marker.color) for t in fig.data], filas_leyenda)
    estilo(fig, titulo, alto=70 + alto_fila * len(filas), leyenda=False)
    fig.update_layout(title=None, margin_t=8)
    fig.update_layout(barmode='stack', bargap=0.28)
    fig.update_xaxes(range=[0, 100], ticksuffix='%', dtick=25, showgrid=True)
    fig.update_yaxes(autorange='reversed', showgrid=False, linecolor=FONDO)
    tabla = (datos.pivot_table(index=eje, columns='Respuesta', values='Porcentaje', sort=False)
             .reindex(index=filas, columns=[o for o in orden if o in set(datos['Respuesta'])]).round(1))
    tabla.insert(0, 'Respuestas', base.reindex(filas))
    mostrar(fig, clave, tabla)


ESCALAS = (
    ('Aumento de conocimientos', PREFIJO_CONOCIMIENTO, CONOCIMIENTO, CONOCIMIENTO[2:]),
    ('Aplicación exitosa', PREFIJO_APLICACION, APLICACION, APLICACION[3:]),
)


def formato_porcentaje(valor):
    return 'Sin datos' if valor is None else f'{valor:.0f}%'


def comparacion(por_grupo, subtitulo, clave):
    """Conocimientos y aplicación lado a lado, una fila por grupo (o grupo y año)."""
    escalas = (('Aumento de conocimientos', PREFIJO_CONOCIMIENTO, CONOCIMIENTO),
               ('Aplicación en el aula', PREFIJO_APLICACION, APLICACION))
    for col, (titulo, prefijos, orden) in zip(st.columns(2, gap='large'), escalas):
        datos = pd.concat([distribucion_global(df, prefijos, orden).assign(Grupo=corto(n))
                           for n, df in por_grupo.items() if df is not None])
        with col:
            # La base son respuestas persona x área, no personas: se muestra solo en la tabla y el tooltip.
            barras_escala(datos, 'Grupo', orden, RAMPA, titulo, subtitulo, f'{clave}_{prefijos[0][:4]}',
                          ordenar=False, mostrar_n=False, filas_leyenda=2,  # mismo alto en ambas columnas
                          todas=[corto(n) for n in por_grupo])


def corto(nombre):
    for largo, breve in CORTO.items():
        nombre = nombre.replace(largo, breve)
    return nombre


def tarjetas(df, con_estudiantes=True):
    """KPIs del grupo: respuestas, aumento de conocimientos, aplicación exitosa y estudiantes."""
    cols = st.columns(4 if con_estudiantes else 3)
    tarjeta = dict(border=True, delta_color='off', **METRIC_EXTRA)
    cols[0].metric("Encuestas autorizadas", len(df), **tarjeta)
    for col, (titulo, prefijos, orden, positivas) in zip(cols[1:3], ESCALAS):
        pct, base = resumen_escala(df, prefijos, orden, positivas)
        col.metric(titulo, formato_porcentaje(pct), f'{base} respuestas entre todas las áreas', **tarjeta)
    if con_estudiantes:
        est = estudiantes(df).sum()
        total = est.sum()
        cols[3].metric("Estudiantes reportados", f"{int(total):,}".replace(',', '.'),
                       f"{est['Niñas'] / total * 100:.0f}% niñas" if total else None, **tarjeta,
                       help="Suma de los estudiantes reportados por cada docente. Una persona puede figurar en varios reportes.")


def nombre_grupo(nombre):
    st.markdown(f"<span style='color:{GRUPO[nombre]};font-size:1.1rem'>●</span> **{nombre}**", unsafe_allow_html=True)


def practica_masters(df, clave):
    """Cuenta una respuesta de implementación por encuesta autorizada."""
    grados = next((c for c in df.columns if c.startswith('Grados en los que realizó')), None)
    if grados is None or df.empty:
        return
    respuestas = clean(df[grados])
    categorias = ['Reportó implementación', 'Indicó que no implementó', 'Sin respuesta']
    estados = respuestas.str.startswith(SIN_IMPLEMENTACION).map({False: categorias[0], True: categorias[1]})
    conteo = estados.reindex(df.index).fillna(categorias[2]).value_counts().reindex(categorias, fill_value=0)
    visibles = conteo[conteo > 0]
    fig = go.Figure(go.Bar(
        y=visibles.index, x=visibles.to_list(), orientation='h',
        marker_color=[GRUPO['Coding Hub Masters'] if estado == categorias[0] else EJE for estado in visibles.index],
        text=visibles.to_list(), textposition='outside', cliponaxis=False,
        hovertemplate='%{y}<br>%{x} encuestas<extra></extra>',
    ))
    estilo(fig, 'Implementación reportada · Coding Hub Masters',
           f'{len(df)} encuestas autorizadas', alto=120 + 42 * len(visibles), leyenda=False)
    fig.update_xaxes(range=[0, max(1, len(df) * 1.15)], title_text='Encuestas')
    fig.update_yaxes(autorange='reversed', showgrid=False)
    mostrar(fig, f'practica_masters_{clave}', conteo.rename_axis('Reporte').to_frame('Masters'))


def brecha(por_grupo, colores, clave):
    """Cada burbuja agrupa a los docentes con el mismo promedio de conocimiento y de aplicación."""
    datos = pd.concat([pd.DataFrame({
        'Grupo': nombre,
        'Conocimiento': puntajes(df, PREFIJO_CONOCIMIENTO).mean(axis=1),
        'Aplicación': puntajes(df, PREFIJO_APLICACION).mean(axis=1),
    }).dropna() for nombre, df in por_grupo.items()])
    if datos.empty:
        st.info("No hay docentes con respuestas en ambas escalas.")
        return
    datos = datos.value_counts().rename('Docentes').reset_index()
    varios = len(por_grupo) > 1
    fig = px.scatter(datos, x='Conocimiento', y='Aplicación', size='Docentes', size_max=26, color='Grupo',
                     color_discrete_map=colores, facet_col='Grupo' if varios else None,
                     category_orders={'Grupo': list(por_grupo)}, custom_data=['Docentes'])
    fig.for_each_annotation(lambda a: a.update(text=f"<b>{a.text.split('=')[-1]}</b>", font=dict(size=13, color=TINTA)))
    fig.update_traces(marker=dict(opacity=0.9, line=dict(color=FONDO, width=2)),
                      hovertemplate='<b>%{customdata[0]} docente(s)</b><br>Conocimientos: %{x:.2f}'
                                    '<br>Aplicación: %{y:.2f}<extra></extra>')
    fig.add_shape(type='rect', x0=3, x1=4.25, y0=3, y1=4.25, fillcolor='#eef5fd', line_width=0, layer='below',
                  row='all', col='all')
    fig.add_hline(3, line_color=EJE, line_width=1)
    fig.add_vline(3, line_color=EJE, line_width=1)
    fig.add_annotation(x=3.04, y=4.24, text='Aprendió y aplicó', xanchor='left', yanchor='top', showarrow=False,
                       font=dict(size=11, color='#1757ac'), row=1, col=1)
    fig.add_annotation(x=4.2, y=0.95, text='Aprendió, falta llevarlo al aula', xanchor='right', yanchor='bottom',
                       showarrow=False, font=dict(size=11, color=TINTA_2), row=1, col=1)
    estilo(fig, 'Relación entre conocimientos y aplicación en el aula',
           'Promedio de cada docente en ambas escalas (1 a 4) · el tamaño indica cuántos docentes comparten el punto',
           alto=460, leyenda=False)
    fig.update_xaxes(range=[0.85, 4.25], dtick=1, title_text='Aumento de conocimientos')
    fig.update_yaxes(range=[0.85, 4.25], dtick=1)
    fig.update_yaxes(title_text='Aplicación en el aula', col=1)
    mostrar(fig, f'brecha_{clave}')
    datos['Arriba'] = ((datos['Conocimiento'] >= 3) & (datos['Aplicación'] >= 3)) * datos['Docentes']
    resumen = datos.groupby('Grupo')[['Docentes', 'Arriba']].sum().reindex(por_grupo, fill_value=0)
    for nombre, df in por_grupo.items():
        base, arriba = resumen.loc[nombre]
        st.caption(f"**{nombre}:** {base} de {len(df)} encuestas autorizadas tienen datos en ambas escalas. "
                   f"{arriba} de esas {base} promedian 3 o más en ambas.")


def mapa_segmentos(df, clave):
    opciones = {k: v for k, v in SEGMENTOS.items() if any(c.startswith(v) for c in df.columns)}
    segmento = st.selectbox("Comparar por", list(opciones), key=f'segmento_{clave}')
    etiquetas = (df[columna(df, opciones[segmento])].astype('string')
                 .str.replace('Institución Educativa ', '', regex=False).str.strip().replace('', pd.NA).fillna('Sin dato'))
    partes = []
    for bloque, prefijos in (('Conocimiento', PREFIJO_CONOCIMIENTO), ('Aplicación', PREFIJO_APLICACION)):
        tabla = puntajes(df, prefijos)
        tabla.columns = [f'{bloque} · {c}' for c in tabla.columns]
        partes.append(tabla)
    tabla = pd.concat(partes, axis=1)
    validos = tabla.notna().any(axis=1)
    tabla, etiquetas = tabla[validos], etiquetas[validos]
    grupos_segmento = tabla.groupby(etiquetas)
    medias = grupos_segmento.mean().T
    bases_por_area = grupos_segmento.count().T
    if medias.empty:
        st.info("No hay respuestas de conocimientos o aplicación para comparar.")
        return
    n = etiquetas.value_counts()
    columnas_x = [f'{wrapped(c, 22)}<br>n = {n[c]}' for c in medias.columns]
    filas_y = [wrapped(i, 64) for i in medias.index]
    # El color usa el rango observado (no 1-4) para que diferencias de décimas sean visibles; el texto da el valor real.
    zmin = max(1.0, float(int(medias.min().min() * 2)) / 2 - 0.5)
    fig = go.Figure(go.Heatmap(
        z=medias.values, x=columnas_x, y=filas_y, customdata=bases_por_area.values,
        zmin=zmin, zmax=4, xgap=2, ygap=2, hoverongaps=False,
        colorscale=[[0, '#f3f8fe'], [1, '#0f4a96']],
        colorbar=dict(thickness=10, outlinewidth=0, tickfont=dict(color=TINTA_2)),
        hovertemplate='%{y}<br>%{x}<br><b>Promedio: %{z:.2f}</b><br>Respuestas del área: %{customdata}<extra></extra>',
    ))
    for i, fila in enumerate(filas_y):
        for j, col in enumerate(columnas_x):
            valor = medias.values[i][j]
            if pd.notna(valor):
                fig.add_annotation(x=col, y=fila, text=f'{valor:.1f}', showarrow=False,
                                   font=dict(size=12, color='#ffffff' if (valor - zmin) / (4 - zmin) >= 0.5 else TINTA))
            else:
                fig.add_annotation(x=col, y=fila, text='Sin respuestas', showarrow=False,
                                   font=dict(size=11, color=TINTA_2))
    lineas = max(f.count('<br>') + 1 for f in filas_y)
    estilo(fig, f'Puntaje promedio por {segmento.lower()}',
           f'Escala de 1 a 4 · el color va de {zmin:g} (claro) a 4 (oscuro) para resaltar diferencias', leyenda=False,
           alto=170 + max(40, 17 * lineas + 14) * len(filas_y))
    fig.update_xaxes(side='top', showgrid=False, linecolor=FONDO, tickangle=0, ticks='')
    fig.update_yaxes(autorange='reversed', showgrid=False, linecolor=FONDO, ticks='')
    fig.update_layout(margin=dict(t=125))
    mostrar(fig, f'mapa_{clave}', medias.round(2).set_axis(list(medias.columns), axis=1))
    if ((bases_por_area > 0) & (bases_por_area < 5)).any().any():
        st.caption("Algunos promedios se basan en menos de 5 respuestas: interpretar con cautela.")


def implementacion(df, clave):
    c1, c2 = st.columns(2, gap='large')
    with c1:
        grados = conteo_grados(df[columna(df, 'Grados en los que realizó')])
        fig = go.Figure(go.Bar(
            x=grados['Grado'], y=grados['Docentes'], marker=dict(color=GRUPO['Coding Hub Masters']),
            text=grados['Docentes'].where(grados['Docentes'] > 0, ''), textposition='outside', cliponaxis=False,
            textfont=dict(color=TINTA_2), hovertemplate='<b>%{x}</b><br>%{y} docentes<extra></extra>'))
        estilo(fig, 'Docentes que implementaron por grado', 'Respuesta múltiple: un docente puede contar en varios grados',
               alto=400, leyenda=False)
        fig.update_layout(bargap=0.35)
        fig.update_xaxes(type='category', showgrid=False)
        fig.update_yaxes(title_text='Docentes', rangemode='tozero')
        mostrar(fig, f'grados_{clave}', grados.set_index('Grado'))
    with c2:
        est = estudiantes(df)
        est = est[est.sum(axis=1) > 0].assign(Total=lambda d: d['Niñas'] + d['Niños']).sort_values('Total')
        fig = go.Figure([go.Bar(name=sexo, y=est.index, x=est[sexo], orientation='h',
                                marker=dict(color=color, line=dict(color=FONDO, width=2)),
                                hovertemplate=f'<b>%{{y}}</b><br>{sexo}: %{{x}}<extra></extra>')
                         for sexo, color in SEXO.items()])
        fig.add_scatter(x=est['Total'], y=est.index, mode='text', text=est['Total'].astype(int),
                        textposition='middle right', textfont=dict(color=TINTA_2, size=12), cliponaxis=False,
                        showlegend=False, hoverinfo='skip')
        estilo(fig, 'Estudiantes reportados por institución', 'Suma de los reportes de los docentes',
               alto=max(400, 34 * len(est) + 140))
        fig.update_layout(barmode='stack', bargap=0.3)
        fig.update_xaxes(title_text='Estudiantes', range=[0, max(1, est['Total'].max() * 1.15)])
        fig.update_yaxes(showgrid=False)
        mostrar(fig, f'estudiantes_{clave}', est.astype(int))


def detalle(nombre, df, anio, clave):
    tarjetas(df, con_estudiantes=any(c.startswith('Número de estudiantes') for c in df.columns))
    tiene_implementacion = any(c.startswith('Grados en los que realizó') for c in df.columns)
    st.subheader("Del aprendizaje a la práctica")
    if nombre == 'Coding Hub Masters' and tiene_implementacion:
        practica_masters(df, clave)
    brecha({nombre: df}, {nombre: GRUPO[nombre]}, clave)
    st.subheader("Conocimientos y aplicación por área")
    barras_escala(distribucion_por_area(df, PREFIJO_CONOCIMIENTO, CONOCIMIENTO), 'Área', CONOCIMIENTO, RAMPA,
                  'Aumento de conocimientos, habilidades y confianza', f'{nombre} {anio} · ordenado de mayor a menor aumento',
                  f'conocimiento_{clave}')
    barras_escala(distribucion_por_area(df, PREFIJO_APLICACION, APLICACION), 'Área', APLICACION, RAMPA,
                  'Aplicación de lo aprendido en el aula', f'{nombre} {anio} · ordenado de mayor a menor aplicación',
                  f'aplicacion_{clave}')
    st.subheader("Diferencias entre grupos")
    mapa_segmentos(df, clave)
    if tiene_implementacion:
        st.subheader("Implementación con estudiantes")
        implementacion(df, clave)


def pesas(filas, titulo, subtitulo, clave):
    """Un punto por año en cada indicador; los años sin datos se nombran bajo la etiqueta de la fila."""
    fig = go.Figure()
    etiquetas, posiciones = {}, {}
    for f in filas:
        valores = {a: f[a] for a in ANIOS if f.get(a) is not None}
        faltan = [a for a in ANIOS if a not in valores]
        etiquetas[f['Indicador']] = f['Indicador'] + (
            f"<br><span style='font-size:11px;color:{TINTA_2}'>Sin datos {' ni '.join(faltan)}</span>" if faltan else '')
        if len(valores) > 1:
            fig.add_scatter(x=[min(valores.values()), max(valores.values())], y=[etiquetas[f['Indicador']]] * 2,
                            mode='lines', line=dict(color=EJE, width=3), showlegend=False, hoverinfo='skip')
        orden = sorted(valores, key=valores.get)
        for i, anio in enumerate(orden):
            posiciones[(f['Indicador'], anio)] = ('middle left' if i == 0 and len(orden) > 1 else
                                                  'middle right' if i == len(orden) - 1 else 'top center')
    for anio in ANIOS:
        con_datos = [f for f in filas if f.get(anio) is not None]
        fig.add_scatter(
            x=[f[anio] for f in con_datos], y=[etiquetas[f['Indicador']] for f in con_datos], mode='markers+text',
            name=anio, cliponaxis=False,
            marker=dict(size=16, color=ANIO[anio], line=dict(color=FONDO, width=2)),
            text=[formato_porcentaje(f[anio]) for f in con_datos],
            textposition=[posiciones[(f['Indicador'], anio)] for f in con_datos],
            textfont=dict(size=12, color=TINTA if anio == ANIOS[-1] else TINTA_2),
            customdata=[f[f'Respuestas {anio}'] for f in con_datos],
            hovertemplate=f'%{{y}}<br><b>{anio}</b>: %{{x:.1f}}% · %{{customdata}} respuestas<extra></extra>')
    estilo(fig, titulo, subtitulo, alto=170 + 62 * len(filas))
    fig.update_xaxes(range=[0, 100], ticksuffix='%', dtick=25)
    fig.update_yaxes(autorange='reversed', showgrid=False, linecolor=FONDO)
    mostrar(fig, clave, pd.DataFrame(filas).set_index('Indicador').round(1))


def linea_tiempo(datos_anio):
    """Participación de cada año y qué indicadores midió."""
    tabla = pd.DataFrame([{'Año': anio, 'Grupo': nombre, 'Encuestas': len(datos.get(nombre, pd.DataFrame()))}
                          for anio, datos in datos_anio.items() for nombre in grupos])
    fig = go.Figure([go.Bar(
        name=g, x=d['Año'], y=d['Encuestas'], marker_color=GRUPO[g],
        text=[str(v) if v else 'Sin datos' for v in d['Encuestas']], textposition='outside', cliponaxis=False,
        textfont=dict(color=TINTA_2, size=12), hovertemplate=f'<b>{g}</b> · %{{x}}<br>%{{y}} encuestas<extra></extra>')
        for g, d in tabla.groupby('Grupo', sort=False)])
    estilo(fig, 'Encuestas autorizadas por año', 'Personas que respondieron y autorizaron el uso de sus datos',
           alto=420)
    fig.update_layout(barmode='group', bargap=0.3, bargroupgap=0.08)
    fig.update_xaxes(type='category', categoryorder='array', categoryarray=list(ANIOS), showgrid=False)
    fig.update_yaxes(range=[0, max(1, tabla['Encuestas'].max()) * 1.2])
    mostrar(fig, 'linea_encuestas', tabla.pivot(index='Año', columns='Grupo', values='Encuestas'))
    st.markdown(
        "| Qué se midió | 2024 | 2025 | 2026 |\n|---|:-:|:-:|:-:|\n"
        "| Encuestas autorizadas | ✓ | ✓ | ✓ |\n"
        "| Conocimientos y aplicación en el aula | Sin datos | ✓ | ✓ |\n"
        "| Satisfacción por aspecto | ✓ | ✓ | Sin datos |\n"
        "| Recomendación (Masters) | ✓ | ✓ | Sin datos |")


def evolucion():
    datos_anio = {'2024': grupos_2024, '2025': grupos_2025, '2026': grupos}
    st.subheader("Evolución 2024 → 2026")
    linea_tiempo(datos_anio)

    st.subheader("Conocimientos y aplicación en el aula")
    filas = []
    for nombre in grupos:
        for titulo, prefijos, orden, positivas in ESCALAS:
            fila = {'Indicador': f'{CORTO[nombre]} · {titulo}'}
            for anio in ANIOS:
                df = datos_anio[anio].get(nombre, pd.DataFrame())
                fila[anio], fila[f'Respuestas {anio}'] = resumen_escala(df, prefijos, orden, positivas)
            filas.append(fila)
    st.caption("La encuesta de 2024 no midió conocimientos ni aplicación. Cada año reúne respuestas por área de su "
               "propia encuesta; las áreas evaluadas y las personas que respondieron pueden variar.")
    pesas(filas, 'Respuestas positivas por año', '% de respuestas positivas · todas las áreas', 'evol_pesas')

    st.subheader("Distribución de respuestas por año")
    por_anio = {f'{nombre} {anio}': datos_anio[anio].get(nombre) for nombre in grupos for anio in ANIOS}
    comparacion(por_anio, '% de respuestas · todas las áreas', 'evol')

    st.subheader("Brecha entre aprender y aplicar, por año")
    for nombre in grupos:
        nombre_grupo(nombre)
        brecha({'2025': grupos_2025[nombre], '2026': grupos[nombre]}, ANIO, f'evol_{nombre}')
        st.caption("**2024:** sin datos; esa encuesta no midió conocimientos ni aplicación.")

    st.subheader("Satisfacción")
    st.caption("La encuesta de satisfacción 2026 no incluyó preguntas de satisfacción. 2024 y 2025 evaluaron los mismos "
               "aspectos con preguntas parecidas.")
    por_anio = {anio: {(f['Grupo'], f['Aspecto']): f for f in acuerdo_por_aspecto(datos)}
                for anio, datos in datos_anio.items()}
    filas = []
    for grupo, aspecto in dict.fromkeys([k for anio in ANIOS for k in por_anio[anio]]):
        fila = {'Indicador': f'{CORTO[grupo]} · {aspecto}'}
        for anio, aspectos in por_anio.items():
            dato = aspectos.get((grupo, aspecto), {})
            fila[anio], fila[f'Respuestas {anio}'] = dato.get('Acuerdo'), dato.get('Respuestas')
        filas.append(fila)
    if filas:
        pesas(filas, 'Satisfacción por aspecto', '% de respuestas "De acuerdo" o "Totalmente de acuerdo"',
              'evol_satisfaccion')
    st.markdown("**Saldo de recomendación · Coding Hub Masters**",
                help="% de respuestas de 9 a 10 menos % de respuestas de 1 a 6.")
    altura = {k: v for k, v in METRIC_EXTRA.items() if k == 'height'}
    anterior = None
    for col, (anio, datos) in zip(st.columns(3), datos_anio.items()):
        rec = recomendaciones(datos.get('Coding Hub Masters', pd.DataFrame()))
        if rec.empty:
            col.metric(anio, "Sin datos", border=True, **altura)
            continue
        saldo = saldo_recomendacion(rec)
        col.metric(anio, f"{saldo:+.0f}", border=True, **altura,
                   delta=None if anterior is None else f"{saldo - anterior[1]:+.0f} frente a {anterior[0]}")
        anterior = (anio, saldo)


def recomendaciones(df):
    rec = pd.to_numeric(df.get('Recomendación', pd.Series(dtype=float)), errors='coerce').dropna()
    return rec[rec.isin(range(1, 11))]


def saldo_recomendacion(rec):
    return (rec.ge(9).mean() - rec.le(6).mean()) * 100


def acuerdo_por_aspecto(grupos_sat):
    filas = []
    for nombre, df in grupos_sat.items():
        bloques = dict.fromkeys(c.split(' [')[0] for c in df.columns if c.startswith(PREFIJO_SATISFACCION))
        for bloque in bloques:
            pct, base = resumen_escala(df, (f'{bloque} [',), AGREEMENT, AGREEMENT[3:])
            if base:
                filas.append({'Grupo': nombre, 'Aspecto': bloque.removeprefix(PREFIJO_SATISFACCION),
                              'Acuerdo': pct, 'Respuestas': base})
    return filas


def satisfaccion(grupos_sat, anio):
    filas = acuerdo_por_aspecto(grupos_sat)
    if filas:
        resumen = pd.DataFrame(filas).sort_values('Acuerdo', ascending=False)
        fig = go.Figure([go.Bar(name=g, orientation='h', x=d['Acuerdo'], y=d['Aspecto'].map(lambda a: wrapped(a, 40)),
                                marker=dict(color=GRUPO[g]), text=d['Acuerdo'].map(formato_porcentaje),
                                textposition='outside', cliponaxis=False, textfont=dict(color=TINTA_2),
                                customdata=d['Respuestas'],
                                hovertemplate=f'<b>%{{y}}</b><br>{g}: %{{x:.1f}}% de acuerdo · %{{customdata}} respuestas<extra></extra>')
                         for g, d in resumen.groupby('Grupo', sort=False)])
        estilo(fig, 'Satisfacción por aspecto del programa',
               f'% de respuestas "De acuerdo" o "Totalmente de acuerdo" · encuesta {anio}', alto=150 + 52 * len(resumen))
        fig.update_layout(bargap=0.3)
        fig.update_xaxes(range=[0, 108], ticksuffix='%', dtick=25)
        fig.update_yaxes(categoryorder='array', categoryarray=list(resumen['Aspecto'].map(lambda a: wrapped(a, 40)))[::-1],
                         showgrid=False)
        mostrar(fig, f'satisfaccion_resumen_{anio}', resumen.set_index('Aspecto').round(1))

    masters = grupos_sat['Coding Hub Masters']
    recomendacion = recomendaciones(masters)
    if not recomendacion.empty:
        st.subheader("Recomendación del programa")
        c1, c2 = st.columns([1, 3], gap='large')
        saldo = saldo_recomendacion(recomendacion)
        c1.metric("Saldo de recomendación", f"{saldo:+.0f}", border=True,
                  help="Porcentaje de respuestas de 9 a 10 menos porcentaje de respuestas de 1 a 6.")
        c1.metric("Promedio (1–10)", f"{recomendacion.mean():.1f}", border=True)
        categorias = pd.cut(recomendacion, [0, 6, 8, 10], labels=['Detractores (1–6)', 'Pasivos (7–8)', 'Promotores (9–10)'])
        conteo = categorias.value_counts().reindex(categorias.cat.categories)
        datos = pd.DataFrame({'Grupo': 'Coding Hub Masters', 'Respuesta': conteo.index, 'n': conteo.values,
                              'Base': len(recomendacion), 'Porcentaje': conteo.values / len(recomendacion) * 100})
        with c2:
            barras_escala(datos, 'Grupo', list(conteo.index), ['#c93a3a', '#d9d9d9', '#1757ac'],
                          'Probabilidad de recomendar el programa', f'{len(recomendacion)} de {len(masters)} encuestas autorizadas',
                          f'nps_{anio}', ordenar=False, mostrar_n=False)

    for nombre, df in grupos_sat.items():
        st.subheader(f"Detalle · {nombre}")
        bloques = dict.fromkeys(c.split(' [')[0] for c in df.columns if c.startswith(PREFIJO_SATISFACCION))
        for i, bloque in enumerate(bloques):
            barras_escala(distribucion_por_area(df, (f'{bloque} [',), AGREEMENT), 'Área', AGREEMENT, ACUERDO_COLORES,
                          bloque.removeprefix(PREFIJO_SATISFACCION), 'Ordenado de mayor a menor acuerdo',
                          f'satisfaccion_{anio}_{nombre}_{i}', ancho=60)


def selector_anio(clave, opciones=None):
    opciones = list(opciones or anios)
    return st.radio("Año", opciones, horizontal=True, key=f'anio_{clave}') if len(opciones) > 1 else opciones[0]


# ==========================================
# APLICACIÓN PRINCIPAL
# ==========================================
centrar_texto("Satisfacción", "h1")
header("#282255")

try:
    grupos = {'Coding Hub Masters': cargar(MASTERS_URL), 'Docentes acompañados': cargar(DOCENTES_URL)}
except (URLError, pd.errors.EmptyDataError, pd.errors.ParserError, KeyError):
    st.error("No se pudieron leer las respuestas de la encuesta de satisfacción desde Google Sheets.")
    st.stop()

try:
    grupos_2025 = cargar_2025()
except (URLError, pd.errors.EmptyDataError, pd.errors.ParserError, KeyError):
    st.warning("No se pudo leer la encuesta de satisfacción 2025; los análisis históricos no están disponibles.")
    grupos_2025 = {}
anios = {'2026': grupos, '2025': grupos_2025} if grupos_2025 else {'2026': grupos}
try:
    grupos_2024 = cargar_2024()
except (URLError, pd.errors.EmptyDataError, pd.errors.ParserError, KeyError, StopIteration):
    st.warning("No se pudo leer la encuesta de satisfacción 2024; se omite de la comparación histórica.")
    grupos_2024 = {}
# 2024 solo midió satisfacción: no entra en las pestañas de conocimientos y aplicación.
anios_satisfaccion = {a: g for a, g in (('2025', grupos_2025), ('2024', grupos_2024)) if g}
anios_voces = {**anios, **anios_satisfaccion}

st.markdown(
    "Cuánto aumentaron los conocimientos, habilidades y confianza de los docentes y en qué medida llevaron "
    "lo aprendido al aula, según las encuestas de satisfacción de **Coding Hub Masters** y **docentes acompañados**."
)
st.caption("Fuente: encuestas de satisfacción 2024, 2025 y 2026 en Google Sheets. "
           "Solo se incluyen respuestas con autorización de tratamiento de datos.")

pestanas = ["Resumen", "Coding Hub Masters", "Docentes acompañados", "Voces de los docentes"]
if grupos_2025:
    pestanas[1:1] = ["Comparación histórica", "Satisfacción"]
tabs = dict(zip(pestanas, st.tabs(pestanas)))

with tabs["Resumen"]:
    for nombre, df in grupos.items():
        nombre_grupo(nombre)
        tarjetas(df)
    st.subheader("Comparación entre grupos · 2026")
    comparacion(grupos, '% de respuestas · todas las áreas', 'resumen')
    st.caption("Las áreas evaluadas no son idénticas entre ambas encuestas; la comparación agrupa todas las áreas de cada una.")
    st.subheader("Del aprendizaje a la práctica")
    practica_masters(grupos['Coding Hub Masters'], 'resumen')
    brecha(grupos, GRUPO, 'comparacion')

if grupos_2025:
    with tabs["Comparación histórica"]:
        evolucion()
    with tabs["Satisfacción"]:
        anio_sat = selector_anio('satisfaccion', anios_satisfaccion)
        satisfaccion(anios_satisfaccion[anio_sat], anio_sat)

for nombre, clave in (('Coding Hub Masters', 'masters'), ('Docentes acompañados', 'docentes')):
    with tabs[nombre]:
        anio = selector_anio(clave)
        detalle(nombre, anios[anio][nombre], anio, f'{clave}_{anio}')

with tabs["Voces de los docentes"]:
    c1, c2, c3 = st.columns([1, 2, 2])
    with c1:
        anio = selector_anio('voces', anios_voces)
    with c2:
        grupo = st.radio("Grupo", list(grupos), horizontal=True, key='voces_grupo')
    df = anios_voces[anio][grupo]
    preguntas = [c for c in df.columns if c.startswith('¿')]
    with c3:
        pregunta = st.selectbox("Pregunta", preguntas, format_func=lambda p: p.split('\n')[0], key='voces_pregunta')
    textos = clean(df[pregunta])
    buscar = st.text_input("Buscar en las respuestas", placeholder="Ej. micro:bit, huerta, IA", key='voces_buscar')
    if buscar:
        textos = textos[textos.str.contains(buscar, case=False, regex=False)]
    st.caption(f"{len(textos)} respuestas")
    columnas_voces = st.columns(2)
    for i, texto in enumerate(textos):
        with columnas_voces[i % 2].container(border=True):
            st.markdown(texto)


st.markdown("---")
st.write("© 2026 Universidad del Norte")
st.markdown(FOOTER_HTML.format(imagenes_base64=IMAGENES_BASE64), unsafe_allow_html=True)

from urllib.error import URLError

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from actions.marco_actions import centrar_texto
from constants.footer_constants import FOOTER_HTML, IMAGENES_BASE64
from constants.header_constants import header
from utils.biobots_bucaramanga import AGREEMENT, clean, distribution, wrapped
from utils.chart_config import get_chart_config
from utils.encuesta_cierre import (
    APLICACION, CONOCIMIENTO, DOCENTES_URL, HISTORICO_2025_URL, MASTERS_URL, PREFIJO_APLICACION,
    PREFIJO_CONOCIMIENTO, PREFIJO_SATISFACCION, columna, conteo_grados, distribucion_global, estudiantes, nps,
    porcentaje, preparar, preparar_2025, puntajes,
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
ANIO = {'2025': '#84b9f3', '2026': '#1757ac'}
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
CHART_CONFIG = {**get_chart_config(), 'editable': False, 'displaylogo': False,
                'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'autoScale2d']}


@st.cache_data(ttl=600)
def cargar(url):
    return preparar(pd.read_csv(url))


@st.cache_data(ttl=3600)
def cargar_2025():
    return preparar_2025(pd.read_csv(HISTORICO_2025_URL))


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
                    font=dict(size=12, color=TINTA_2)),
        hoverlabel=dict(bgcolor=FONDO, bordercolor=EJE, font=dict(family=FUENTE, size=13, color=TINTA)),
        barcornerradius=4,
    )
    if alto:
        fig.update_layout(height=alto)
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


def barras_escala(datos, eje, orden, colores, titulo, subtitulo, clave, ordenar=True, ancho=52, mostrar_n=True,
                  ancho_util=1150, filas_leyenda=None):
    """Barras 100% apiladas para escalas ordenadas; filas ordenadas de mejor a peor resultado."""
    datos = datos[datos['n'] > 0]
    if datos.empty:
        st.info("No hay respuestas para esta pregunta.")
        return
    peso = {r: i for i, r in enumerate(orden)}
    puntaje = (datos['Respuesta'].map(peso) * datos['Porcentaje']).groupby(datos[eje], sort=False).sum()
    filas = list(puntaje.sort_values(ascending=False).index) if ordenar else list(puntaje.index)
    base = datos.groupby(eje)['Base'].first()
    varia = mostrar_n and base.nunique() > 1
    etiquetas = [wrapped(str(f), ancho) + (f"<br><span style='color:{TINTA_2}'>n = {base[f]}</span>" if varia else '')
                 for f in filas]
    fig = go.Figure()
    for respuesta, color in zip(orden, colores):
        d = datos[datos['Respuesta'] == respuesta].set_index(eje).reindex(filas)
        if d['n'].isna().all():
            continue
        pct = d['Porcentaje'].fillna(0)
        fig.add_bar(
            name=respuesta, orientation='h', x=pct, y=etiquetas,
            marker=dict(color=color, line=dict(color=FONDO, width=2)),
            text=[f'{p:.0f}%' if p >= 7 else '' for p in pct], textposition='inside', insidetextanchor='middle',
            textfont=dict(color=TINTA if color in CLAROS else '#ffffff', size=12),
            customdata=list(zip(d['n'].fillna(0).astype(int), base.reindex(filas))),
            hovertemplate=f'<b>{respuesta}</b><br>%{{x:.1f}}% · %{{customdata[0]}} de %{{customdata[1]}}<extra></extra>',
        )
    lineas = max(e.count('<br>') + 1 for e in etiquetas)
    alto_fila = max(42, 18 * lineas + 18)
    # Estimación del ancho de la leyenda horizontal para reservar las filas que ocupa al envolverse.
    ancho_leyenda = sum(len(t.name) * 6.5 + 44 for t in fig.data)
    filas_leyenda = filas_leyenda or -(-int(ancho_leyenda) // ancho_util)
    estilo(fig, titulo, subtitulo, alto=130 + 22 * filas_leyenda + alto_fila * len(filas), filas_leyenda=filas_leyenda)
    fig.update_layout(barmode='stack', bargap=0.28)
    fig.update_xaxes(range=[0, 100], ticksuffix='%', dtick=25, showgrid=True)
    fig.update_yaxes(autorange='reversed', showgrid=False, linecolor=FONDO)
    tabla = (datos.pivot_table(index=eje, columns='Respuesta', values='Porcentaje', sort=False)
             .reindex(index=filas, columns=[o for o in orden if o in set(datos['Respuesta'])]).round(1))
    tabla.insert(0, 'Respuestas', base.reindex(filas))
    mostrar(fig, clave, tabla)


def tabla_por_area(df, prefijos):
    return distribution(df, prefijos).rename(columns={'Indicador': 'Área'})


def comparacion(por_grupo, subtitulo, clave):
    """Conocimientos y aplicación lado a lado, una fila por grupo (o grupo y año)."""
    escalas = (('Aumento de conocimientos', PREFIJO_CONOCIMIENTO, CONOCIMIENTO),
               ('Aplicación en el aula', PREFIJO_APLICACION, APLICACION))
    for col, (titulo, prefijos, orden) in zip(st.columns(2, gap='large'), escalas):
        datos = pd.concat([distribucion_global(df, prefijos, orden).assign(Grupo=corto(n)) for n, df in por_grupo.items()])
        with col:
            # La base son respuestas persona x área, no personas: se muestra solo en la tabla y el tooltip.
            barras_escala(datos, 'Grupo', orden, RAMPA, titulo, subtitulo, f'{clave}_{prefijos[0][:4]}',
                          ordenar=False, mostrar_n=False, filas_leyenda=2)  # mismo alto en ambas columnas


def corto(nombre):
    for largo, breve in CORTO.items():
        nombre = nombre.replace(largo, breve)
    return nombre


def tarjetas(df, con_estudiantes=True):
    """KPIs del grupo: respuestas, aumento de conocimientos, aplicación exitosa y estudiantes."""
    valorados = puntajes(df, PREFIJO_CONOCIMIENTO).dropna(how='all')
    cols = st.columns(4 if con_estudiantes else 3)
    tarjeta = dict(border=True, height='stretch', delta_color='off', delta_arrow='off')
    cols[0].metric("Respuestas", len(df), f"{len(valorados)} valoraron su aprendizaje", **tarjeta,
                   help="Personas que respondieron; solo una parte respondió la valoración por áreas")
    cols[1].metric("Aumentaron conocimientos", f"{porcentaje(df, PREFIJO_CONOCIMIENTO, CONOCIMIENTO[2:]):.0f}%",
                   "aumento o aumento sustancial", **tarjeta,
                   help="'Han aumentado' o 'han aumentado sustancialmente', sobre todas las áreas")
    cols[2].metric("Aplicaron con éxito", f"{porcentaje(df, PREFIJO_APLICACION, APLICACION[3:]):.0f}%",
                   "en el aula", **tarjeta, help="'He aplicado con éxito', sobre todas las áreas")
    if con_estudiantes:
        est = estudiantes(df).sum()
        total = est.sum()
        cols[3].metric("Estudiantes alcanzados", f"{int(total):,}".replace(',', '.'),
                       f"{est['Niñas'] / total * 100:.0f}% niñas" if total else None, **tarjeta)


def nombre_grupo(nombre):
    st.markdown(f"<span style='color:{GRUPO[nombre]};font-size:1.1rem'>●</span> **{nombre}**", unsafe_allow_html=True)


def brecha(por_grupo, colores, clave):
    """Cada burbuja agrupa a los docentes con el mismo promedio de conocimiento y de aplicación."""
    datos = pd.concat([pd.DataFrame({
        'Grupo': nombre,
        'Conocimiento': puntajes(df, PREFIJO_CONOCIMIENTO).mean(axis=1),
        'Aplicación': puntajes(df, PREFIJO_APLICACION).mean(axis=1),
    }).dropna().round(1) for nombre, df in por_grupo.items()])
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
                      hovertemplate='<b>%{customdata[0]} docente(s)</b><br>Conocimientos: %{x:.1f}'
                                    '<br>Aplicación: %{y:.1f}<extra></extra>')
    fig.add_shape(type='rect', x0=3, x1=4.25, y0=3, y1=4.25, fillcolor='#eef5fd', line_width=0, layer='below',
                  row='all', col='all')
    fig.add_hline(3, line_color=EJE, line_width=1)
    fig.add_vline(3, line_color=EJE, line_width=1)
    fig.add_annotation(x=3.04, y=4.24, text='Aprendió y aplicó', xanchor='left', yanchor='top', showarrow=False,
                       font=dict(size=11, color='#1757ac'), row=1, col=1)
    fig.add_annotation(x=4.2, y=0.95, text='Aprendió, falta llevarlo al aula', xanchor='right', yanchor='bottom',
                       showarrow=False, font=dict(size=11, color=TINTA_2), row=1, col=1)
    estilo(fig, 'Del aprendizaje a la práctica',
           'Promedio de cada docente en ambas escalas (1 a 4) · el tamaño indica cuántos docentes comparten el punto',
           alto=460, leyenda=False)
    fig.update_xaxes(range=[0.85, 4.25], dtick=1, title_text='Aumento de conocimientos')
    fig.update_yaxes(range=[0.85, 4.25], dtick=1)
    fig.update_yaxes(title_text='Aplicación en el aula', col=1)
    mostrar(fig, f'brecha_{clave}')
    datos['Arriba'] = ((datos['Conocimiento'] >= 3) & (datos['Aplicación'] >= 3)) * datos['Docentes']
    resumen = [f"**{nombre}:** {g['Arriba'].sum()} de {g['Docentes'].sum()} promedian 3 o más en ambas escalas"
               for nombre in por_grupo for g in [datos[datos['Grupo'] == nombre]]]
    st.caption(' · '.join(resumen))


def mapa_segmentos(df, clave):
    opciones = {k: v for k, v in SEGMENTOS.items() if any(c.startswith(v) for c in df.columns)}
    segmento = st.selectbox("Comparar por", list(opciones), key=f'segmento_{clave}')
    etiquetas = df[columna(df, opciones[segmento])].astype(str).str.replace('Institución Educativa ', '', regex=False)
    partes = []
    for bloque, prefijos in (('Conocimiento', PREFIJO_CONOCIMIENTO), ('Aplicación', PREFIJO_APLICACION)):
        tabla = puntajes(df, prefijos)
        tabla.columns = [f'{bloque} · {c}' for c in tabla.columns]
        partes.append(tabla)
    tabla = pd.concat(partes, axis=1)
    validos = tabla.notna().any(axis=1)
    tabla, etiquetas = tabla[validos], etiquetas[validos]
    medias = tabla.groupby(etiquetas).mean().T
    n = etiquetas.value_counts()
    columnas_x = [f'{wrapped(c, 22)}<br>n = {n[c]}' for c in medias.columns]
    filas_y = [wrapped(i, 64) for i in medias.index]
    # El color usa el rango observado (no 1-4) para que diferencias de décimas sean visibles; el texto da el valor real.
    zmin = max(1.0, float(int(medias.min().min() * 2)) / 2 - 0.5)
    fig = go.Figure(go.Heatmap(
        z=medias.values, x=columnas_x, y=filas_y, zmin=zmin, zmax=4, xgap=2, ygap=2,
        colorscale=[[0, '#f3f8fe'], [1, '#0f4a96']],
        colorbar=dict(title=dict(text='Promedio', font=dict(size=12, color=TINTA_2)), thickness=10,
                      outlinewidth=0, tickfont=dict(color=TINTA_2)),
        hovertemplate='%{y}<br>%{x}<br><b>Promedio: %{z:.2f}</b><extra></extra>',
    ))
    for i, fila in enumerate(filas_y):
        for j, col in enumerate(columnas_x):
            valor = medias.values[i][j]
            if pd.notna(valor):
                fig.add_annotation(x=col, y=fila, text=f'{valor:.1f}', showarrow=False,
                                   font=dict(size=12, color='#ffffff' if (valor - zmin) / (4 - zmin) >= 0.5 else TINTA))
    lineas = max(f.count('<br>') + 1 for f in filas_y)
    estilo(fig, f'Puntaje promedio por {segmento.lower()}',
           f'Escala de 1 a 4 · el color va de {zmin:g} (claro) a 4 (oscuro) para resaltar diferencias', leyenda=False,
           alto=170 + max(40, 17 * lineas + 14) * len(filas_y))
    fig.update_xaxes(side='top', showgrid=False, linecolor=FONDO, tickangle=0, ticks='')
    fig.update_yaxes(autorange='reversed', showgrid=False, linecolor=FONDO, ticks='')
    fig.update_layout(margin=dict(t=125))
    mostrar(fig, f'mapa_{clave}', medias.round(2).set_axis(list(medias.columns), axis=1))
    if n.min() < 5:
        st.caption("Hay grupos con menos de 5 respuestas: interpretar con cautela.")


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
                        textposition='middle right', textfont=dict(color=TINTA_2, size=12),
                        showlegend=False, hoverinfo='skip')
        estilo(fig, 'Estudiantes participantes por institución', 'Ordenado por total de estudiantes',
               alto=max(400, 34 * len(est) + 140))
        fig.update_layout(barmode='stack', bargap=0.3)
        fig.update_xaxes(title_text='Estudiantes')
        fig.update_yaxes(showgrid=False)
        mostrar(fig, f'estudiantes_{clave}', est.astype(int))


def detalle(nombre, df, anio, clave):
    tarjetas(df, con_estudiantes=any(c.startswith('Número de estudiantes') for c in df.columns))
    st.subheader("Conocimientos y aplicación por área")
    barras_escala(tabla_por_area(df, PREFIJO_CONOCIMIENTO), 'Área', CONOCIMIENTO, RAMPA,
                  'Aumento de conocimientos, habilidades y confianza', f'{nombre} {anio} · ordenado de mayor a menor aumento',
                  f'conocimiento_{clave}')
    barras_escala(tabla_por_area(df, PREFIJO_APLICACION), 'Área', APLICACION, RAMPA,
                  'Aplicación de lo aprendido en el aula', f'{nombre} {anio} · ordenado de mayor a menor aplicación',
                  f'aplicacion_{clave}')
    st.subheader("Brecha entre aprender y aplicar")
    brecha({nombre: df}, {nombre: GRUPO[nombre]}, clave)
    st.subheader("Diferencias entre grupos")
    mapa_segmentos(df, clave)
    if any(c.startswith('Grados en los que') for c in df.columns):
        st.subheader("Implementación con estudiantes")
        implementacion(df, clave)


def pesas(filas, titulo, subtitulo, clave):
    """Dumbbell 2025 → 2026: una fila por indicador, el segmento muestra el cambio."""
    fig = go.Figure()
    for f in filas:
        fig.add_scatter(x=[f['2025'], f['2026']], y=[f['Indicador']] * 2, mode='lines',
                        line=dict(color=EJE, width=3), showlegend=False, hoverinfo='skip')
    for anio in ('2025', '2026'):
        otro = '2026' if anio == '2025' else '2025'
        fig.add_scatter(
            x=[f[anio] for f in filas], y=[f['Indicador'] for f in filas], mode='markers+text', name=anio,
            marker=dict(size=16, color=ANIO[anio], line=dict(color=FONDO, width=2)),
            text=[f'{f[anio]:.0f}%' for f in filas],
            textposition=['middle left' if f[anio] <= f[otro] else 'middle right' for f in filas],
            textfont=dict(size=12, color=TINTA if anio == '2026' else TINTA_2),
            hovertemplate=f'%{{y}}<br><b>{anio}</b>: %{{x:.1f}}%<extra></extra>')
    estilo(fig, titulo, subtitulo, alto=170 + 56 * len(filas))
    fig.update_xaxes(range=[0, 100], ticksuffix='%', dtick=25)
    fig.update_yaxes(autorange='reversed', showgrid=False, linecolor=FONDO)
    mostrar(fig, clave, pd.DataFrame(filas).set_index('Indicador').round(1))


def evolucion():
    indicadores = (('Aumentaron conocimientos', PREFIJO_CONOCIMIENTO, CONOCIMIENTO[2:]),
                   ('Aplicaron con éxito', PREFIJO_APLICACION, APLICACION[3:]))
    filas = [{'Indicador': f'{CORTO[nombre]} · {titulo}',
              '2025': porcentaje(grupos_2025[nombre], p, pos), '2026': porcentaje(grupos[nombre], p, pos)}
             for nombre in grupos for titulo, p, pos in indicadores]
    mejoras = [f for f in filas if f['2026'] > f['2025']]
    mayor = max(filas, key=lambda f: f['2026'] - f['2025'])
    titulo = 'Todos los indicadores mejoraron frente a 2025' if len(mejoras) == len(filas) else 'Cambio frente a 2025'
    st.markdown(f"**{titulo}.** El mayor avance está en *{mayor['Indicador'].lower()}*: "
                f"de {mayor['2025']:.0f}% a {mayor['2026']:.0f}% (+{mayor['2026'] - mayor['2025']:.0f} pp).")
    pesas(filas, 'Cambio de 2025 a 2026', '% de respuestas positivas sobre todas las áreas de cada encuesta', 'evol_pesas')
    st.caption("Las áreas evaluadas cambian entre años (2025 incluía, por ejemplo, IA y micro:bit por radio), "
               "por eso se compara el total de cada encuesta y no área por área.")

    st.subheader("Distribución de respuestas por año")
    por_anio = {f'{nombre} {anio}': anios[anio][nombre] for nombre in grupos for anio in ('2025', '2026')}
    comparacion(por_anio, '% de respuestas · todas las áreas', 'evol')

    st.subheader("Brecha entre aprender y aplicar, por año")
    for nombre in grupos:
        nombre_grupo(nombre)
        brecha({'2025': grupos_2025[nombre], '2026': grupos[nombre]}, ANIO, f'evol_{nombre}')


def satisfaccion_2025():
    filas = []
    for nombre, df in grupos_2025.items():
        bloques = dict.fromkeys(c.split(' [')[0] for c in df.columns if c.startswith(PREFIJO_SATISFACCION))
        filas += [{'Grupo': nombre, 'Aspecto': b.removeprefix(PREFIJO_SATISFACCION),
                   'Acuerdo': porcentaje(df, (b,), AGREEMENT[3:])} for b in bloques]
    resumen = pd.DataFrame(filas).sort_values('Acuerdo', ascending=False)
    mejor, peor = resumen.iloc[0], resumen.iloc[-1]
    st.markdown(f"**Mejor valorado:** {mejor['Aspecto']} ({mejor['Acuerdo']:.0f}% de acuerdo, {CORTO[mejor['Grupo']]}). "
                f"**Menor acuerdo:** {peor['Aspecto']} ({peor['Acuerdo']:.0f}%, {CORTO[peor['Grupo']]}).")
    fig = go.Figure([go.Bar(name=g, orientation='h', x=d['Acuerdo'], y=d['Aspecto'].map(lambda a: wrapped(a, 40)),
                            marker=dict(color=GRUPO[g]), text=d['Acuerdo'].map(lambda p: f'{p:.0f}%'),
                            textposition='outside', cliponaxis=False, textfont=dict(color=TINTA_2),
                            hovertemplate=f'<b>%{{y}}</b><br>{g}: %{{x:.1f}}% de acuerdo<extra></extra>')
                     for g, d in resumen.groupby('Grupo', sort=False)])
    estilo(fig, 'Satisfacción por aspecto del programa',
           '% de respuestas "De acuerdo" o "Totalmente de acuerdo" · encuesta 2025', alto=150 + 52 * len(resumen))
    fig.update_layout(bargap=0.3)
    fig.update_xaxes(range=[0, 108], ticksuffix='%', dtick=25)
    fig.update_yaxes(categoryorder='array', categoryarray=list(resumen['Aspecto'].map(lambda a: wrapped(a, 40)))[::-1],
                     showgrid=False)
    mostrar(fig, 'satisfaccion_resumen', resumen.set_index('Aspecto').round(1))

    masters = grupos_2025['Coding Hub Masters']
    recomendacion = pd.to_numeric(masters.get('Recomendación', pd.Series(dtype=float)), errors='coerce').dropna()
    if not recomendacion.empty:
        st.subheader("Recomendación del programa")
        c1, c2 = st.columns([1, 3], gap='large')
        c1.metric("NPS · Coding Hub Masters", f"{nps(recomendacion):+.0f}", border=True,
                  help="% que puntúa 9-10 menos % que puntúa 0-6 a la pregunta '¿recomendaría el programa?'")
        c1.metric("Promedio (0-10)", f"{recomendacion.mean():.1f}", border=True)
        categorias = pd.cut(recomendacion, [-1, 6, 8, 10], labels=['Detractores (0-6)', 'Pasivos (7-8)', 'Promotores (9-10)'])
        conteo = categorias.value_counts().reindex(categorias.cat.categories)
        datos = pd.DataFrame({'Grupo': 'Coding Hub Masters', 'Respuesta': conteo.index, 'n': conteo.values,
                              'Base': len(recomendacion), 'Porcentaje': conteo.values / len(recomendacion) * 100})
        with c2:
            barras_escala(datos, 'Grupo', list(conteo.index), ['#c93a3a', '#d9d9d9', '#1757ac'],
                          'Probabilidad de recomendar el programa', f'{len(recomendacion)} respuestas', 'nps', ordenar=False)

    for nombre, df in grupos_2025.items():
        st.subheader(f"Detalle · {nombre}")
        bloques = dict.fromkeys(c.split(' [')[0] for c in df.columns if c.startswith(PREFIJO_SATISFACCION))
        for i, bloque in enumerate(bloques):
            barras_escala(tabla_por_area(df, bloque), 'Área', AGREEMENT, ACUERDO_COLORES,
                          bloque.removeprefix(PREFIJO_SATISFACCION), 'Ordenado de mayor a menor acuerdo',
                          f'satisfaccion_{nombre}_{i}', ancho=60)


def selector_anio(clave):
    return st.radio("Año", list(anios), horizontal=True, key=f'anio_{clave}') if len(anios) > 1 else '2026'


# ==========================================
# APLICACIÓN PRINCIPAL
# ==========================================
centrar_texto("Encuesta de cierre", "h1")
header("#282255")

try:
    grupos = {'Coding Hub Masters': cargar(MASTERS_URL), 'Docentes acompañados': cargar(DOCENTES_URL)}
except (URLError, pd.errors.EmptyDataError, pd.errors.ParserError):
    st.error("No se pudieron leer las respuestas de la encuesta de cierre desde Google Sheets.")
    st.stop()

try:
    grupos_2025 = cargar_2025()
except (URLError, pd.errors.EmptyDataError, pd.errors.ParserError, KeyError):
    st.warning("No se pudo leer la encuesta de satisfacción 2025; los análisis históricos no están disponibles.")
    grupos_2025 = {}
anios = {'2026': grupos, '2025': grupos_2025} if grupos_2025 else {'2026': grupos}

st.markdown(
    "Cuánto aumentaron los conocimientos, habilidades y confianza de los docentes y en qué medida llevaron "
    "lo aprendido al aula, según las encuestas de cierre de **Coding Hub Masters** y **docentes acompañados**."
)
st.caption("Fuente: encuestas de cierre 2026 y encuesta de satisfacción 2025 (Google Sheets, actualización cada 10 min). "
           "Solo se incluyen respuestas con autorización de tratamiento de datos.")

pestanas = ["Resumen", "Coding Hub Masters", "Docentes acompañados", "Voces de los docentes"]
if grupos_2025:
    pestanas[1:1] = ["Evolución 2025 → 2026", "Satisfacción 2025"]
tabs = dict(zip(pestanas, st.tabs(pestanas)))

with tabs["Resumen"]:
    valores = {n: (porcentaje(df, PREFIJO_CONOCIMIENTO, CONOCIMIENTO[2:]), porcentaje(df, PREFIJO_APLICACION, APLICACION[3:]))
               for n, df in grupos.items()}
    with st.container(border=True):
        st.markdown("**Más docentes reportan aprender que aplicar con éxito.** " + " · ".join(
            f"{n}: {c:.0f}% aumentó sus conocimientos y {a:.0f}% aplicó con éxito" for n, (c, a) in valores.items()) + ".")
    for nombre, df in grupos.items():
        nombre_grupo(nombre)
        tarjetas(df)
    st.subheader("Comparación entre grupos · 2026")
    comparacion(grupos, '% de respuestas · todas las áreas', 'resumen')
    st.caption("Las áreas evaluadas no son idénticas entre ambas encuestas; la comparación agrupa todas las áreas de cada una.")
    brecha(grupos, GRUPO, 'comparacion')

if grupos_2025:
    with tabs["Evolución 2025 → 2026"]:
        evolucion()
    with tabs["Satisfacción 2025"]:
        satisfaccion_2025()

for nombre, clave in (('Coding Hub Masters', 'masters'), ('Docentes acompañados', 'docentes')):
    with tabs[nombre]:
        anio = selector_anio(clave)
        detalle(nombre, anios[anio][nombre], anio, f'{clave}_{anio}')

with tabs["Voces de los docentes"]:
    c1, c2, c3 = st.columns([1, 2, 2])
    with c1:
        anio = selector_anio('voces')
    with c2:
        grupo = st.radio("Grupo", list(grupos), horizontal=True, key='voces_grupo')
    df = anios[anio][grupo]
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

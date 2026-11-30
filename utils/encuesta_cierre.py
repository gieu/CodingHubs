"""Agregaciones de las encuestas de cierre 2026 (Masters y docentes acompañados), sin datos personales."""
import pandas as pd

from utils.biobots_bucaramanga import clean, response_label

MASTERS_URL = 'https://docs.google.com/spreadsheets/d/1sR0sdDkOqKf6p58ej50IYJvi9bXkgsmYoD08DuVjeIQ/export?format=csv&gid=1486025460'
DOCENTES_URL = 'https://docs.google.com/spreadsheets/d/152mrnOptdYFnKQ6q0wHKBujnuktUkGZqZfYEBCO-fH8/export?format=csv&gid=1267635715'

CONOCIMIENTO = ['Sin aumento', 'Aumento ligero', 'Aumento', 'Aumento sustancial']
APLICACION = ['Sin conocimiento adquirido', 'Sin aplicación', 'Resultados mixtos', 'Aplicación exitosa']
# Misma escala 1-4 que la columna "Puntaje numerico" de la hoja de docentes.
PUNTAJE = {**{v: i for i, v in enumerate(CONOCIMIENTO, 1)}, **{v: i for i, v in enumerate(APLICACION, 1)}}
PREFIJO_CONOCIMIENTO = ('Desarrollo de conocimientos', 'Incremento de conocimientos')
PREFIJO_APLICACION = ('Aplicación',)
SIN_IMPLEMENTACION = 'No realicé implementación'
GRADOS = [f'{n}°' for n in range(1, 12)]


def preparar(df):
    """Quita filas de totales y a quienes no autorizaron el tratamiento de datos."""
    df = df.copy()
    df.columns = df.columns.str.strip()
    df = df[df['Marca temporal'].notna()]
    autorizacion = next((c for c in df.columns if c.startswith('Autorización')), None)
    if autorizacion:
        df = df[df[autorizacion].astype(str).str.strip() == 'Sí']
    return df.reset_index(drop=True)


def columnas(df, prefijos):
    return [c for c in df.columns if c.startswith(prefijos) and '[' in c]


def indicador(columna):
    return columna.rsplit('[', 1)[-1].rstrip('] ').strip()


def puntajes(df, prefijos):
    """Puntaje 1-4 por persona e indicador (NaN si no respondió)."""
    cols = columnas(df, prefijos)
    tabla = df[cols].apply(lambda s: s.astype('string').str.strip().map(
        lambda v: PUNTAJE.get(response_label(v)) if isinstance(v, str) else None)).astype(float)
    tabla.columns = [indicador(c) for c in cols]
    return tabla


def porcentaje(df, prefijos, positivas):
    """% de respuestas (persona x indicador) en las categorías positivas."""
    valores = pd.concat([clean(df[c]).map(response_label) for c in columnas(df, prefijos)])
    return (valores.isin(positivas).mean() * 100) if len(valores) else 0.0


def distribucion_global(df, prefijos, orden):
    valores = pd.concat([clean(df[c]).map(response_label) for c in columnas(df, prefijos)])
    conteo = valores.value_counts().reindex(orden, fill_value=0)
    return pd.DataFrame({'Respuesta': orden, 'n': conteo.values, 'Base': len(valores),
                         'Porcentaje': conteo.values / max(len(valores), 1) * 100})


def conteo_grados(series):
    """Docentes que implementaron en cada grado (respuesta múltiple separada por comas)."""
    valores = clean(series)
    valores = valores[~valores.str.startswith(SIN_IMPLEMENTACION)]
    grados = valores.str.split(',').explode().str.strip()
    return grados.value_counts().reindex(GRADOS, fill_value=0).rename_axis('Grado').reset_index(name='Docentes')


HISTORICO_2025_URL = 'https://docs.google.com/spreadsheets/d/1stFG_A_V0br-GNhrE2atdebgPzK0xtoykUq831OX0vs/export?format=csv'
PREFIJO_SATISFACCION = 'Satisfacción · '
# Bloques de la exportación de Qualtrics 2025 (código de pregunta -> bloque con el formato de 2026).
BLOQUES_2025 = {
    'Q13_': PREFIJO_SATISFACCION + 'Acompañamiento institucional, talleres y mentoría',
    'Q15_': PREFIJO_SATISFACCION + 'Formación en mentoría y colaboración',
    'Q16_': PREFIJO_SATISFACCION + 'British Council y Reino Unido',
    'Q19_': PREFIJO_SATISFACCION + 'Formación entre pares',
    'Q20_': PREFIJO_SATISFACCION + 'Acompañamiento de los Coding Hub Masters',
    'Q21_': PREFIJO_SATISFACCION + 'Modelo de experticia colaborativa',
    **dict.fromkeys(['Q44_', 'Q45_', 'Q46_', 'Q55_', 'Q56_'], 'Desarrollo de conocimientos'),
    **dict.fromkeys(['Q47_', 'Q49_', 'Q50_', 'Q58_', 'Q59_'], 'Aplicación en la práctica'),
}
CAMPOS_2025 = {'Q3': 'Rol', 'Q40': 'Cohorte', 'QID32': 'Tipo de docente', 'Q40_16': 'Recomendación'}
ABIERTAS_2025 = ['Q54', 'Q27', 'Q28']
MIN_RESPUESTAS = 5
ROLES_2025 = {'Coding Hub Master': 'Coding Hub Masters', 'Docente acompañado': 'Docentes acompañados'}


def acuerdo(valor):
    """'4. De acuerdo' -> 'De acuerdo'; la opción central se llama 'Neutro' como en el resto del proyecto."""
    if not isinstance(valor, str):
        return valor
    texto = valor.split('. ', 1)[-1].strip() if valor[:1].isdigit() else valor.strip()
    return 'Neutro' if texto.startswith('Ni de acuerdo') else texto


def preparar_2025(crudo):
    """Convierte la exportación de Qualtrics al formato de 2026 y la separa por rol."""
    textos = crudo.iloc[0]  # fila 0: texto de la pregunta; fila 1: ImportId
    df = crudo.iloc[2:]
    df = df[(df['Q2'] == 'Sí') & df['Q3'].isin(ROLES_2025)]
    datos = {nuevo: df[codigo] for codigo, nuevo in CAMPOS_2025.items()}
    datos['Por favor seleccione su Institución Educativa'] = df['Q4'].fillna(df['Q44'])
    datos.update({str(textos[c]).split('\n')[0].strip(): df[c] for c in ABIERTAS_2025})
    bloques = {}
    for codigo in df.columns:
        bloque = next((b for p, b in BLOQUES_2025.items() if codigo.startswith(p)), None)
        if bloque:
            area = str(textos[codigo]).rsplit(' - ', 1)[-1].strip().rstrip('.').strip()
            bloques.setdefault(f'{bloque} [{area}]', []).append(df[codigo])
    for nombre, series in bloques.items():
        # La misma área aparece en varias preguntas según la cohorte; cada persona responde solo una.
        valor = pd.concat(series, axis=1).bfill(axis=1).iloc[:, 0]
        datos[nombre] = valor.map(acuerdo) if nombre.startswith(PREFIJO_SATISFACCION) else valor
    df = pd.DataFrame(datos).reset_index(drop=True)
    grupos = {}
    for rol, nombre in ROLES_2025.items():
        parte = df[df['Rol'] == rol].dropna(axis=1, how='all')
        # Respuestas sueltas de otro rol (1-3 personas) no sostienen una gráfica.
        escasas = [c for c in parte.columns if c in bloques and parte[c].notna().sum() < MIN_RESPUESTAS]
        grupos[nombre] = parte.drop(columns=escasas).reset_index(drop=True)
    return grupos


def nps(series):
    """Net Promoter Score: % promotores (9-10) menos % detractores (0-6)."""
    valores = pd.to_numeric(series, errors='coerce').dropna()
    if valores.empty:
        return None
    return ((valores >= 9).mean() - (valores <= 6).mean()) * 100


def columna(df, inicio):
    return next(c for c in df.columns if c.startswith(inicio))


def estudiantes(df):
    """Estudiantes reportados por institución y sexo."""
    inst = columna(df, 'Por favor seleccione su Institución')
    datos = pd.DataFrame({
        'Institución': df[inst].astype(str).str.replace('Institución Educativa ', '', regex=False),
        'Niñas': pd.to_numeric(df[columna(df, 'Número de estudiantes mujeres')], errors='coerce'),
        'Niños': pd.to_numeric(df[columna(df, 'Número de estudiantes hombres')], errors='coerce'),
    })
    return datos.groupby('Institución')[['Niñas', 'Niños']].sum()

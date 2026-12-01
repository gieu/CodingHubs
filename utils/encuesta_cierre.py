"""Agregaciones de las encuestas de satisfacción 2026 (Masters y docentes acompañados), sin datos personales."""
import pandas as pd

from utils.biobots_bucaramanga import clean, response_label

MASTERS_URL = 'https://docs.google.com/spreadsheets/d/1sR0sdDkOqKf6p58ej50IYJvi9bXkgsmYoD08DuVjeIQ/export?format=csv&gid=1486025460'
DOCENTES_URL = 'https://docs.google.com/spreadsheets/d/152mrnOptdYFnKQ6q0wHKBujnuktUkGZqZfYEBCO-fH8/export?format=csv&gid=1267635715'

CONOCIMIENTO = ['Sin aumento', 'Aumento ligero', 'Aumento', 'Aumento sustancial']
APLICACION = ['Sin conocimiento adquirido', 'Sin aplicación', 'Resultados mixtos', 'Aplicación exitosa']
PREFIJO_CONOCIMIENTO = ('Desarrollo de conocimientos', 'Incremento de conocimientos')
PREFIJO_APLICACION = ('Aplicación',)
SIN_IMPLEMENTACION = 'No realicé implementación'
GRADOS = ['Transición', *(f'{n}°' for n in range(1, 12))]


def preparar(df):
    """Quita filas de totales y a quienes no autorizaron el tratamiento de datos."""
    df = df.copy()
    df.columns = df.columns.str.strip()
    autorizacion = next((c for c in df.columns if c.startswith('Autorización')), None)
    if autorizacion is None:
        raise KeyError('Autorización de tratamiento de datos')
    fecha = df['Marca temporal'].astype('string').str.strip().replace('', pd.NA)
    df = df[fecha.notna() & df[autorizacion].astype('string').str.strip().eq('Sí')]
    return df.reset_index(drop=True)


def columnas(df, prefijos):
    return [c for c in df.columns if c.startswith(prefijos) and '[' in c]


def indicador(columna):
    return columna.rsplit('[', 1)[-1].rstrip('] ').strip()


def puntajes(df, prefijos):
    """Puntaje 1-4 por persona e indicador (NaN si no respondió)."""
    cols = columnas(df, prefijos)
    orden = CONOCIMIENTO if prefijos == PREFIJO_CONOCIMIENTO else APLICACION
    escala = {respuesta: puntos for puntos, respuesta in enumerate(orden, 1)}
    tabla = df[cols].apply(lambda s: clean(s).map(response_label).map(escala)).reindex(df.index).astype(float)
    tabla.columns = [indicador(c) for c in cols]
    return tabla


def distribucion_por_area(df, prefijos, orden):
    filas = []
    for c in columnas(df, prefijos):
        valores = clean(df[c]).map(response_label)
        conteo = valores[valores.isin(orden)].value_counts()
        base = conteo.sum()
        for respuesta, cantidad in conteo.items():
            filas.append((indicador(c), respuesta, cantidad, base, cantidad / base * 100))
    return pd.DataFrame(filas, columns=['Área', 'Respuesta', 'n', 'Base', 'Porcentaje'])


def distribucion_global(df, prefijos, orden):
    areas = distribucion_por_area(df, prefijos, orden)
    conteo = areas.groupby('Respuesta')['n'].sum().reindex(orden, fill_value=0)
    base = int(conteo.sum())
    return pd.DataFrame({'Respuesta': orden, 'n': conteo.to_list(), 'Base': base,
                         'Porcentaje': (conteo / base * 100).to_list() if base else 0.0})


def resumen_escala(df, prefijos, orden, positivas):
    datos = distribucion_global(df, prefijos, orden)
    base = int(datos['Base'].iloc[0])
    positivas = int(datos.loc[datos['Respuesta'].isin(positivas), 'n'].sum())
    return (positivas / base * 100 if base else None), base


def conteo_grados(series):
    """Docentes que implementaron en cada grado (respuesta múltiple separada por comas)."""
    valores = clean(series)
    valores = valores[~valores.str.startswith(SIN_IMPLEMENTACION)]
    grados = (valores.reset_index(drop=True).str.split(',').explode().str.strip()
              .rename('Grado').reset_index())
    conteo = grados.drop_duplicates().loc[lambda d: d['Grado'].ne(''), 'Grado'].value_counts()
    orden = GRADOS + sorted(set(conteo.index).difference(GRADOS))
    return conteo.reindex(orden, fill_value=0).rename_axis('Grado').reset_index(name='Docentes')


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
CAMPOS_2025 = {'Q3': 'Rol', 'Q40': 'Cohorte', 'QID32': 'Tipo de docente', 'Q40_16': 'Recomendación', 'Q23': 'Implementó'}
ABIERTAS_2025 = ['Q54', 'Q27', 'Q28']
ROLES_2025 = {'Coding Hub Master': 'Coding Hub Masters', 'Docente acompañado': 'Docentes acompañados'}
# Qualtrics separó las preguntas de satisfacción en dos bloques según el rol declarado.
ROLES_SATISFACCION_2025 = {
    **dict.fromkeys(('Q13_', 'Q15_', 'Q16_'), 'Coding Hub Master'),
    **dict.fromkeys(('Q19_', 'Q20_', 'Q21_'), 'Docente acompañado'),
}


def acuerdo(valor):
    """'4. De acuerdo' -> 'De acuerdo'; la opción central se llama 'Neutro' como en el resto del proyecto."""
    if not isinstance(valor, str):
        return valor
    texto = valor.split('. ', 1)[-1].strip() if valor[:1].isdigit() else valor.strip()
    texto = texto[:1].upper() + texto[1:].lower()  # 2024 usa 'De Acuerdo'
    return 'Neutro' if texto.startswith('Ni de acuerdo') else texto


def preparar_2025(crudo):
    """Convierte la exportación de Qualtrics al formato de 2026 y la separa por rol."""
    textos = crudo.iloc[0]  # fila 0: texto de la pregunta; fila 1: ImportId
    df = crudo.iloc[2:].copy()
    df['Q3'] = df['Q3'].astype('string').str.strip()
    df = df[df['Q2'].astype('string').str.strip().eq('Sí') & df['Q3'].isin(ROLES_2025)]
    datos = {nuevo: df[codigo] for codigo, nuevo in CAMPOS_2025.items()}
    datos['Por favor seleccione su Institución Educativa'] = df['Q4'].fillna(df['Q44'])
    datos.update({str(textos[c]).split('\n')[0].strip(): df[c] for c in ABIERTAS_2025})
    bloques = {}
    for codigo in df.columns:
        prefijo = next((p for p in BLOQUES_2025 if codigo.startswith(p)), None)
        if prefijo:
            bloque = BLOQUES_2025[prefijo]
            area = str(textos[codigo]).rsplit(' - ', 1)[-1].strip().rstrip('.').strip()
            rol = ROLES_SATISFACCION_2025.get(prefijo)
            valores = df[codigo].where(df['Q3'].eq(rol)) if rol else df[codigo]
            bloques.setdefault(f'{bloque} [{area}]', []).append(valores)
    for nombre, series in bloques.items():
        # La misma área aparece en varias preguntas según la cohorte; cada persona responde solo una.
        valor = pd.concat(series, axis=1).bfill(axis=1).iloc[:, 0]
        datos[nombre] = valor.map(acuerdo) if nombre.startswith(PREFIJO_SATISFACCION) else valor
    df = pd.DataFrame(datos).reset_index(drop=True)
    grupos = {}
    for rol, nombre in ROLES_2025.items():
        grupos[nombre] = df[df['Rol'] == rol].dropna(axis=1, how='all').reset_index(drop=True)
    return grupos


HISTORICO_2024_URL = 'https://docs.google.com/spreadsheets/d/1vfVHMSVxHU4erGdTlGPZ2hjn2CN2xXHc7UqxKD1X6Xs/export?format=csv'
# Bloques de 2024 -> nombre del bloque equivalente en 2025.
BLOQUES_2024 = {
    'Plan de Acompañamiento Institucional': 'Acompañamiento institucional, talleres y mentoría',
    'Habilidades de mentoría y para la colaboración': 'Formación en mentoría y colaboración',
    'Percepción British Council': 'British Council y Reino Unido',
    'Formación entre pares': 'Formación entre pares',
    'Habilidades de Acompañamiento de los Coding Hub Masters': 'Acompañamiento de los Coding Hub Masters',
    'Modelo de experticia colaborativa': 'Modelo de experticia colaborativa',
}
CONTROL_ATENCION = 'Seleccione la opción'


def preparar_2024(crudo):
    """Encuesta de satisfacción 2024 con los bloques de 2025, sin datos personales, separada por rol."""
    nombres = list(crudo.columns.str.strip())  # al quitar espacios quedan nombres repetidos: se accede por posición

    def campo(inicio):
        return crudo.iloc[:, next(i for i, c in enumerate(nombres) if c.startswith(inicio))]

    rol = campo('Rol en el programa').astype('string').str.strip()
    autorizados = campo('Acepto la política').astype('string').str.strip().eq('Sí') & rol.isin(ROLES_2025)
    datos = {'Rol': rol, 'Recomendación': campo('En una escala del 1 al 10'),
             'Implementó': campo('Pude implementar actividades')}
    for i, nombre in enumerate(nombres):
        bloque = nombre.split(' [')[0]
        if nombre.startswith('¿'):
            datos[nombre] = crudo.iloc[:, i]
        elif bloque in BLOQUES_2024 and CONTROL_ATENCION not in nombre:
            datos.setdefault(f'{PREFIJO_SATISFACCION}{BLOQUES_2024[bloque]} [{indicador(nombre)}]',
                             crudo.iloc[:, i].map(acuerdo))
    df = pd.DataFrame(datos)[autorizados]
    return {nombre: df[df['Rol'] == r].dropna(axis=1, how='all').reset_index(drop=True)
            for r, nombre in ROLES_2025.items()}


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

"""Resultados de estudiantes de Bucaramanga por nodo, calculados desde el consolidado longitudinal en Drive."""
import numpy as np
import pandas as pd

DRIVE_ID = "1GGD2sVEg2iojZmY5uyvJaxEkwDgBI837"
CONSOLIDADO_URL = f"https://drive.google.com/uc?export=download&id={DRIVE_ID}"
SOURCE_URL = f"https://drive.google.com/file/d/{DRIVE_ID}/view"
CORTES = ["post_2024", "post_2025", "final_2026"]
NIVELES = ["basico", "intermedio", "avanzado"]
PREFIJO_HABILIDAD = "% Correctas - "
HABILIDADES_EXCLUIDAS = {f"{PREFIJO_HABILIDAD}Ciclos"}  # decisión del equipo: no se reporta
# Nombre visible y mini descripción de cada habilidad; una columna nueva sin entrada conserva su nombre original.
HABILIDADES = {
    "Operadores lógicos": ("Pensamiento lógico", "Combina condiciones con Y, O y NO para tomar decisiones."),
    "Variables": ("Uso de variables", "Guarda y actualiza datos para usarlos durante un programa."),
    "Condicionales": ("Toma de decisiones", "Usa «si… entonces…» para elegir qué hacer según la situación."),
    "Algoritmos": ("Diseño de algoritmos", "Organiza pasos ordenados para resolver un problema."),
    "Patrones": ("Reconocimiento de patrones", "Identifica regularidades y elementos que se repiten."),
    "Depuración": ("Depuración de errores", "Encuentra y corrige errores en una secuencia o programa."),
    "Programación": ("Programación", "Escribe instrucciones que un computador puede ejecutar."),
    "Datos": ("Análisis de datos", "Lee, organiza e interpreta información."),
}
DESCRIPCIONES = dict(HABILIDADES.values())
# Etiquetas abreviadas de las tres dimensiones tal como las nombra el informe por nodo.
MOTIVACION = {"sentir": "Amor por la materia", "hacer": "Deseo de participar en las clases",
              "capacidad_decidir": "Capacidad para decidir su futuro en STEM"}


def leer_consolidado(url=CONSOLIDADO_URL):
    datos = pd.read_csv(url, encoding="utf-8-sig", low_memory=False)
    faltantes = {"codigo_ie", "anio", "momento", "sexo", "puntaje_PC_estudiante", *MOTIVACION} - set(datos.columns)
    if faltantes or not any(c.startswith(PREFIJO_HABILIDAD) for c in datos.columns):
        raise ValueError(f"El consolidado no tiene las columnas esperadas: {sorted(faltantes)}")
    datos = datos.drop(columns=HABILIDADES_EXCLUIDAS, errors="ignore")
    return datos[datos["momento"].isin(CORTES)].copy()


def por_grupo(datos):
    """Devuelve (grupo, filas) para total, mujeres y hombres.

    Regla del proyecto: mujeres = total - hombres, así que incluye "Prefiero no decir" y sexo vacío.
    """
    hombre = datos["sexo"].eq("Hombre")
    yield "total", datos
    yield "mujeres", datos[~hombre]
    yield "hombres", datos[hombre]


def agregar(datos):
    """Reproduce los agregados del informe por nodo: nombres, niveles por año, habilidades y motivación 2026."""
    nombres = datos.dropna(subset=["sede"]).groupby("codigo_ie")["sede"].agg(lambda s: s.mode().iat[0]) if "sede" in datos else pd.Series(dtype=str)
    padron = pd.DataFrame({"nodo": sorted(datos["codigo_ie"].dropna().unique())})
    padron["nombre"] = padron["nodo"].map(nombres).fillna("")

    puntaje = pd.to_numeric(datos["puntaje_PC_estudiante"], errors="coerce")
    datos = datos.assign(nivel_pc=pd.cut(puntaje, [-np.inf, 39, 69, np.inf], labels=NIVELES))
    habilidades_cols = [c for c in datos.columns if c.startswith(PREFIJO_HABILIDAD)]
    final = datos[datos["momento"] == "final_2026"]

    niveles, habilidades = [], []
    for grupo, filas in por_grupo(datos):
        conteo = pd.crosstab([filas["codigo_ie"], filas["anio"]], filas["nivel_pc"]).reindex(columns=NIVELES, fill_value=0)
        conteo.insert(0, "encuestados", filas.groupby(["codigo_ie", "anio"]).size())
        niveles.append(conteo.rename_axis(["nodo", "anio"]).reset_index().assign(grupo=grupo))
    for grupo, filas in por_grupo(final):
        valores = filas[habilidades_cols].apply(pd.to_numeric, errors="coerce").assign(codigo_ie=filas["codigo_ie"])
        largo = valores.melt(id_vars="codigo_ie", var_name="habilidad", value_name="valor").dropna()
        tabla = largo.groupby(["codigo_ie", "habilidad"])["valor"].agg(promedio="mean", n="size").reset_index()
        habilidades.append(tabla.rename(columns={"codigo_ie": "nodo"}).assign(grupo=grupo))
    habilidades = pd.concat(habilidades, ignore_index=True)
    original = habilidades["habilidad"].str.removeprefix(PREFIJO_HABILIDAD)
    habilidades["habilidad"] = original.map(lambda h: HABILIDADES.get(h, (h,))[0])
    if not habilidades["promedio"].between(0, 100).all():
        raise ValueError("Los promedios por habilidad deben estar entre 0 y 100.")
    motivacion = final.groupby("codigo_ie")[list(MOTIVACION)].mean().rename_axis("nodo").reset_index()
    return padron, pd.concat(niveles, ignore_index=True), habilidades, motivacion


def porcentajes_niveles(niveles):
    """% por nivel sobre puntajes válidos (no sobre encuestados)."""
    validos = niveles[NIVELES].sum(axis=1)
    return niveles[NIVELES].div(validos.where(validos > 0), axis=0).mul(100)


# Regla del proyecto: el agregado de Bucaramanga siempre incluye el nodo seleccionado (no se excluye).
def niveles_nodo_vs_ciudad(niveles, nodo, grupo):
    datos = niveles[niveles["grupo"] == grupo]
    nodo_df = datos[datos["nodo"] == nodo].set_index("anio")[["encuestados", *NIVELES]]
    ciudad = datos.groupby("anio")[["encuestados", *NIVELES]].sum()
    return pd.concat({"Nodo": nodo_df, "Bucaramanga": ciudad}, names=["ambito", "anio"]).reset_index()


def habilidades_nodo_vs_ciudad(habilidades, nodo, grupo):
    datos = habilidades[(habilidades["grupo"] == grupo) & habilidades["n"].gt(0)].dropna(subset=["promedio"])
    del_nodo = datos[datos["nodo"] == nodo].set_index("habilidad")[["promedio", "n"]]
    ponderado = datos.assign(suma=datos["promedio"] * datos["n"]).groupby("habilidad")[["suma", "n"]].sum()
    del_nodo["ciudad"] = ponderado["suma"] / ponderado["n"]
    del_nodo["diferencia"] = del_nodo["promedio"] - del_nodo["ciudad"]
    return del_nodo.sort_values("promedio", ascending=False)


def ranking_nodos(niveles, habilidades, grupo, anio=2026):
    """Posición de cada nodo por % avanzado del año y por promedio general de habilidades 2026."""
    datos = niveles[(niveles["grupo"] == grupo) & (niveles["anio"] == anio)].set_index("nodo")
    avanzado = porcentajes_niveles(datos)["avanzado"]
    hab = habilidades[(habilidades["grupo"] == grupo) & habilidades["n"].gt(0)]
    promedio = hab.groupby("nodo")["promedio"].mean()
    tabla = pd.DataFrame({"pct_avanzado": avanzado, "promedio_habilidades": promedio})
    tabla["puesto_avanzado"] = tabla["pct_avanzado"].rank(ascending=False, method="min").astype("Int64")
    tabla["puesto_habilidades"] = tabla["promedio_habilidades"].rank(ascending=False, method="min").astype("Int64")
    return tabla

import os
import actions.utils as utils
import streamlit as st

# Ruta del logo del navbar
RUTA_LOGO_NAVBAR = "./assets/recursos-01.png"
LOGO_NAVBAR_BASE64 = utils.imagen_a_base64(RUTA_LOGO_NAVBAR)

# Define una variable para el color de fondo
DEFAULT_COLOR_FONDO_NAVBAR = "#004884"  # Color por defecto

# CSS para ocultar elementos predeterminados de Streamlit
HIDE_STREAMLIT_STYLE = """
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}
</style>
"""

deploy_env = os.getenv("DEPLOY_ENV", "local")
print(f"Deploy environment: {deploy_env}")
BASE_URL = "/"
if deploy_env == 'prod':
    BASE_URL = "/codinghubs/"
else:
    BASE_URL = "/"

NAVBAR_TEMPLATE = """
<div class="navbar">
    <div class="logo">
        <a href="{BASE_URL}" target="_self" class="logo-link">
            <img src="data:image/png;base64,{LOGO_NAVBAR_BASE64}" alt="Logo" class="logo-img">
            <span class="logo-text"></span>
        </a>
    </div>
    <div class="nav-links">
        <a href="{BASE_URL}" target="_self">Inicio</a>
        <div class="dropdown">
            <a href="#" class="dropbtn">Manizales <span class="arrow-down">▼</span></a>
            <div class="dropdown-content">
                <span class="dropdown-label">2026</span>
                <a href="{BASE_URL}encuentros_colaborativos_2026" target="_self">Encuentros Colaborativos</a>
                <a href="{BASE_URL}observaciones_2026" target="_self">Observaciones</a>
                <a href="{BASE_URL}biobots" target="_self">Biobots</a>
                <a href="{BASE_URL}encuesta_cierre_2026" target="_self">Satisfacción</a>
                <span class="dropdown-label">2025</span>
                <a href="{BASE_URL}encuentros_colaborativos_2025" target="_self">Encuentros Colaborativos</a>
                <a href="{BASE_URL}observaciones" target="_self">Observaciones</a>
                <a href="{BASE_URL}pares2024_2025" target="_self">Masters 2024-2025</a>
                <a href="{BASE_URL}estudiantes2024_2025" target="_self">Estudiantes 2024-2025</a>
                <span class="dropdown-label">General</span>
                <a href="{BASE_URL}pares" target="_self">Pares Expertos</a>
                <a href="{BASE_URL}marco" target="_self">Marco de Calidad</a>
                <a href="{BASE_URL}planes_estudio_manizales" target="_self">Planes de estudio</a>
                <a href="{BASE_URL}estudiantes_analisis" target="_self">Evaluación a Estudiantes</a>
                <a href="{BASE_URL}pares_analisis" target="_self">Análisis de Masters</a>
                <a href="{BASE_URL}seguimiento_rural" target="_self">Seguimiento Rural</a>
            </div>
        </div>
        <div class="dropdown">
            <a href="#" class="dropbtn">Bucaramanga <span class="arrow-down">▼</span></a>
            <div class="dropdown-content">
                <a href="{BASE_URL}marco_bucaramanga" target="_self">Marco de Calidad</a>
                <a href="{BASE_URL}biobots2026_bucaramanga" target="_self">Biobots 2026</a>
                <a href="{BASE_URL}estudiantes_bucaramanga_2026" target="_self">Estudiantes 2026</a>
            </div>
        </div>
    </div>
</div>
"""

def generar_css_personalizado(color_fondo_navbar=DEFAULT_COLOR_FONDO_NAVBAR):
    return f"""
    <style>
    /* Fondo de la aplicación y tipografía global */
    body, .stApp, .main, .block-container, .stMarkdown, .stHeader, .stSubheader, .stTitle, .stWrite {{
        background-color: white !important;
        color: black !important; /* Asegurar que el texto sea negro */
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; /* Fuente más moderna */
    }}

    /* Navbar personalizado */
    .navbar {{
        position: fixed; /* Hace que el navbar sea fijo */
        top: 0; /* Lo coloca en la parte superior */
        left: 0;
        width: 100%; /* Ocupa todo el ancho de la pantalla */
        display: flex;
        justify-content: space-between;
        align-items: center;
        background-color: {color_fondo_navbar}; /* Color de fondo más moderno */
        padding: 10px 20px; /* Ajuste de padding para mayor consistencia */
        color: white;
        box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1); /* Sombra más pronunciada */
        z-index: 1000; /* Asegura que el navbar esté por encima de otros elementos */
    }}

    .navbar .nav-links {{
        display: flex;
        align-items: center;
    }}

    .navbar a {{
        color: white !important;
        text-decoration: none;
        margin: 0 15px;
        font-size: 16px; /* Tamaño de fuente más pequeño para mayor elegancia */
        transition: color 0.3s ease; /* Transición suave para el hover */
    }}

    .navbar a:hover {{
        color: #FFD700; /* Color dorado en hover */
        text-decoration: underline;
    }}

    .navbar .logo-link {{
        display: flex;
        align-items: center;
        text-decoration: none;
    }}

    .navbar .logo-img {{
        height: 40px; /* Altura ajustada para mayor consistencia */
        margin-right: 10px; /* Espacio entre la imagen y el texto */
    }}

    .navbar .logo-text {{
        color: white !important;
        font-size: 24px; /* Tamaño de fuente ajustado */
        font-weight: bold; /* Texto en negrita */
    }}

    /* Menú desplegable */
    .dropdown {{
        position: relative;
        display: inline-block;
    }}

    .dropdown .dropbtn {{
        display: flex;
        align-items: center;
        cursor: pointer;
        font-size: 16px;
        border: none;
        background: none;
        color: white;
        padding: 10px;
        transition: color 0.3s ease;
    }}

    .dropdown .arrow-down {{
        margin-left: 5px;
        font-size: 12px;
    }}

    .dropdown-content {{
        display: none;
        position: absolute;
        right: 0; /* Alinea el menú desplegable a la derecha */
        background-color: {color_fondo_navbar};
        min-width: 200px;
        box-shadow: 0 8px 16px rgba(0, 0, 0, 0.2);
        z-index: 1;
        border-radius: 8px;
        max-height: calc(100vh - 90px); /* no pasar del borde inferior de la pantalla */
        overflow-y: auto;
        border: 1px solid #ccc; /* Borde minimalista */
    }}

    .dropdown-content a {{
        color: white !important;
        padding: 7px 16px;
        text-decoration: none;
        display: block;
        white-space: nowrap;
        font-size: 15px;
        transition: background-color 0.3s ease;
        margin: 0; /* Elimina el margen */
    }}

    /* Barra de scroll siempre visible y con contraste, para que se note que hay más opciones */
    .dropdown-content {{
        scrollbar-width: auto;
        scrollbar-color: #FFD700 rgba(255, 255, 255, 0.15);
    }}

    .dropdown-content::-webkit-scrollbar {{
        width: 10px;
    }}

    .dropdown-content::-webkit-scrollbar-track {{
        background: rgba(255, 255, 255, 0.15);
    }}

    .dropdown-content::-webkit-scrollbar-thumb {{
        background: #FFD700;
        border-radius: 5px;
    }}

    .dropdown-content .dropdown-label {{
        display: block;
        padding: 8px 16px 4px;
        font-size: 12px;
        font-weight: bold;
        text-transform: uppercase;
        color: #FFD700;
        border-top: 1px solid rgba(255, 255, 255, 0.2);
    }}

    .dropdown-content a:hover {{
        background-color: #d3d3d3; /* Color gris claro en hover */
        color: black !important;
    }}

    .dropdown:hover .dropdown-content {{
        display: block;
    }}

    .dropdown:hover .dropbtn {{
        color: #d3d3d3; /* Color gris claro en hover */
    }}

    /* Ajustar el contenido principal para que no se solape con el navbar */
    .main .block-container {{
        padding-top: 70px; /* Espacio para evitar que el contenido se solape con el navbar */
    }}

    /* Footer personalizado */
    .footer {{
        position: fixed;
        left: 0;
        bottom: 0;
        width: 100%;
        height: 9%;
        background-color: #ffffff;
        padding: 5px;
        text-align: center;
    }}

    .logo-container {{
        display: flex;
        justify-content: space-evenly; /* Distribuye los íconos uniformemente */
        align-items: center;
        flex-wrap: wrap; /* Permite que los íconos se ajusten en varias filas si es necesario */
        width: 100%; /* Asegura que ocupe todo el ancho */
        margin: 0 auto; /* Centra el contenido */
    }}

    .logo-container img {{
        max-width: 100%; /* Ajusta el ancho máximo al 100% del contenedor */
        height: auto; /* Mantiene la proporción de la imagen */
        max-height: 50px; /* Ajusta la altura máxima de los íconos */
        transition: transform 0.3s ease;
    }}

    .logo-container img:hover {{
        transform: scale(1.2); /* Efecto de zoom al pasar el cursor */
    }}

    @media (max-width: 768px) {{
        .logo-container {{
            justify-content: center; /* Centra los íconos en pantallas pequeñas */
        }}

        .logo-container img {{
            max-height: 50px; /* Reduce el tamaño de los íconos en pantallas pequeñas */
        }}
    }}
    </style>
    """

def header(color_fondo_navbar=DEFAULT_COLOR_FONDO_NAVBAR):
    """Genera el header personalizado con el color de fondo especificado."""
    # Ocultar elementos de Streamlit
    st.markdown(HIDE_STREAMLIT_STYLE, unsafe_allow_html=True)

    # Generar el CSS personalizado con el color deseado
    custom_css = generar_css_personalizado(color_fondo_navbar)

    # Aplicar el CSS en Streamlit
    st.markdown(custom_css, unsafe_allow_html=True)

    # Navbar personalizado con logo
    navbar = NAVBAR_TEMPLATE.format(
        LOGO_NAVBAR_BASE64=LOGO_NAVBAR_BASE64,
        BASE_URL=BASE_URL
    )
    st.markdown(navbar, unsafe_allow_html=True)

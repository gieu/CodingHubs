
import streamlit as st

# Configuración de la página - debe ser lo primero
st.set_page_config(
    page_title="Colombia Programa - Análisis de Datos",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="collapsed"
)

def main(): 
    pages = {
        "": [
            st.Page(
                page = "app_pages/home.py",
                title = "Inicio",
                icon = "🏠",
                url_path="/home"
            )
            
        ],
        "Análisis de Datos": [
            st.Page(
                page="app_pages/pares.py",
                title="Codinghub Masters",
                icon="👥",
                url_path="/pares"
            ),
            st.Page(
                page="app_pages/encuentros_colaborativos_2025.py",
                title="Encuentros Colaborativos 2025",
                icon="🤝",
                url_path="/encuentros_colaborativos_2025"
            ),
            st.Page(
                page="app_pages/encuentros_colaborativos_2026.py",
                title="Encuentros Colaborativos 2026",
                icon="🤝",
                url_path="/encuentros_colaborativos_2026"
            )
        ],
        "Observaciones de Aula": [
            st.Page(
                page="app_pages/observaciones.py",
                title="Observaciones 2025",
                icon="📊",
                url_path="/observaciones"
            ),
            st.Page(
                page="app_pages/observaciones_2026.py",
                title="Observaciones 2026",
                icon="📊",
                url_path="/observaciones_2026"
            )
        ],
        "Marco de calidad": [
            st.Page(
                page="app_pages/marco.py",
                title="Marco de calidad",
                icon="📊",
                url_path="/marco"
            ),
            st.Page(
                page="app_pages/planes_estudio_manizales.py",
                title="Planes de estudio de Manizales",
                icon="📚",
                url_path="planes_estudio_manizales"
            ),
            st.Page(
                page="app_pages/marco_bucaramanga.py",
                title="Marco Bucaramanga",
                icon="📊",
                url_path="marco_bucaramanga"
            )
        ],
        "Satisfacción": [
            st.Page(
                page="app_pages/encuesta_cierre_2026.py",
                title="Satisfacción",
                icon="⭐",
                url_path="/encuesta_cierre_2026"
            )
        ],
        "Análisis de Masters": [
            st.Page(
                page="app_pages/pares_analisis.py",
                title="Análisis de Masters",
                icon="📝",
                url_path="/pares_analisis"
            )
        ],
        "Masters 2024-2025": [
            st.Page(
                page="app_pages/pares2024_2025.py",
                title="Masters 2024-2025",
                icon="📝",
                url_path="/pares2024_2025"
            )
        ],
        "Estudiantes 2024-2025": [
            st.Page(
                page="app_pages/estudiantes2024_2025.py",
                title="Estudiantes 2024-2025",
                icon="🎓",
                url_path="/estudiantes2024_2025"
            )
        ],
        "Seguimiento Rural": [
            st.Page(
                page="app_pages/seguimiento_rural.py",
                title="Seguimiento Rural",
                icon="📊",
                url_path="/seguimiento_rural"
            )
        ],
        "Biobots": [
            st.Page(
                page="app_pages/biobots.py",
                title="Biobots 2026 Manizales",
                icon="📊",
                url_path="/biobots"
            ),
            st.Page(
                page="app_pages/biobots2026_bucaramanga.py",
                title="Biobots 2026 Bucaramanga",
                icon="📊",
                url_path="/biobots2026_bucaramanga"
            )
        ],
        "Análisis de Estudiantes": [
            st.Page(
                page="app_pages/estudiantes_analisis.py",
                title="Análisis de Estudiantes",
                icon="📝",
                url_path="/estudiantes_analisis"
            ),
            st.Page(
                page="app_pages/estudiantes_bucaramanga_2026.py",
                title="Estudiantes 2026 Bucaramanga",
                icon="🎓",
                url_path="/estudiantes_bucaramanga_2026"
            )
        ]
    }

    app = st.navigation(pages)
    
    # st.set_page_config(page_title="Data manager", page_icon=":material/edit:")
    app.run()
    

if __name__ == '__main__': 
    main()

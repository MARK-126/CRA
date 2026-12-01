"""Clasificación pública/privada de los establecimientos y sus colores.

Fuente única para el mapa, los gráficos y el diagnóstico, así los tres
usan la misma regla y el mismo color para cada tipo de gestión.
"""

PUBLIC_SECTORS = {
    "Provincial", "Municipal", "FFAA/Seguridad",
    "Servicio Penitenciario Provincial", "Servicio Penitenciario Federal",
    "Universitario público",
}

PUBLIC = "Pública"
PRIVATE = "Privada"
GESTIONES = [PUBLIC, PRIVATE]

SECTOR_COLORS = {PUBLIC: "#6366f1", PRIVATE: "#f59e0b"}
# Texto legible sobre cada color de relleno (contraste ≥ 4,5:1).
SECTOR_TEXT_COLORS = {PUBLIC: "#ffffff", PRIVATE: "#18181b"}


def gestion(origen_financiamiento):
    """Devuelve "Pública" o "Privada" según el origen de financiamiento REFES."""
    return PUBLIC if origen_financiamiento in PUBLIC_SECTORS else PRIVATE

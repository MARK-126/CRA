"""Formato de números como se escriben en español."""


def fmt(numero):
    """Un decimal con coma: 22.14 -> "22,1"."""
    return f"{numero:.1f}".replace(".", ",")


def fmt_int(numero):
    """Entero con punto de miles: 2385 -> "2.385"."""
    return f"{round(numero):,}".replace(",", ".")

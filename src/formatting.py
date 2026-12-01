"""Formato de números como se escriben en español (coma decimal, punto de miles)."""


def fmt(value, decimals=1):
    """12.34 -> "12,3"."""
    return f"{value:.{decimals}f}".replace(".", ",")


def fmt_int(value):
    """2385 -> "2.385"."""
    return f"{round(value):,}".replace(",", ".")


def enumerar(items):
    """["a", "b", "c"] -> "a, b y c"."""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " y " + items[-1]

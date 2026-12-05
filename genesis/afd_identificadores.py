"""AFD que valida los identificadores de GENESIS.

Un identificador comienza con una letra y después puede tener letras,
dígitos o guiones bajos. Solo aceptamos letras sin acentos ni ñ.

    Estados: q0 (inicial), q1 (final) y qE (rechazo).

            L    D    _    OTRO
    q0     q1   qE   qE   qE
    q1     q1   q1   q1   qE
    qE     qE   qE   qE   qE
"""

Q0 = "q0"
Q1 = "q1"
QE = "qE"

ESTADOS = (Q0, Q1, QE)
CATEGORIAS = ("L", "D", "_", "OTRO")
ESTADO_INICIAL = Q0
ESTADOS_FINALES = (Q1,)
ESTADO_RECHAZO = QE

# Cada fila corresponde a un estado y cada columna a una categoría.
TRANSICIONES = {
    Q0: (Q1, QE, QE, QE),
    Q1: (Q1, Q1, Q1, QE),
    QE: (QE, QE, QE, QE),
}


def _categoria(caracter: str) -> int:
    """Convertimos el carácter en la columna que le toca en la tabla."""
    if "A" <= caracter <= "Z" or "a" <= caracter <= "z":
        return 0
    if "0" <= caracter <= "9":
        return 1
    if caracter == "_":
        return 2
    return 3


def estado_final(cadena: str) -> str:
    """Recorremos la cadena completa y devolvemos el estado donde terminamos."""
    estado = ESTADO_INICIAL
    for caracter in cadena:
        estado = TRANSICIONES[estado][_categoria(caracter)]
    return estado


def acepta_identificador(cadena: str) -> bool:
    """Aceptamos solo si al consumir toda la cadena quedamos en q1."""
    return estado_final(cadena) in ESTADOS_FINALES


def motivo_identificador_invalido(cadena: str) -> str:
    """Explicamos con palabras sencillas por qué el AFD rechazó la cadena."""
    if not cadena:
        return "El identificador está vacío."
    if _categoria(cadena[0]) != 0:
        return "Debe comenzar con una letra."
    return "Contiene caracteres no permitidos (solo letras sin acento, dígitos y _)."

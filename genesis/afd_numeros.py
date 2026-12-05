"""AFD que reconoce los números enteros y decimales de GENESIS.

Un entero es una secuencia de dígitos. Un decimal tiene dígitos, un punto y
al menos un dígito después del punto. No aceptamos ".5" ni "5.".

    Estados: q0 (inicial), q1 (final, entero), q2 (leímos el punto),
             q3 (final, decimal) y qE (rechazo).

            D    P    OTRO
    q0     q1   qE   qE
    q1     q1   q2   qE
    q2     q3   qE   qE
    q3     q3   qE   qE
    qE     qE   qE   qE
"""

from genesis.lenguaje import DECIMAL, ENTERO, NUMERO_INVALIDO

Q0 = "q0"
Q1 = "q1"
Q2 = "q2"
Q3 = "q3"
QE = "qE"

ESTADOS = (Q0, Q1, Q2, Q3, QE)
CATEGORIAS = ("D", "P", "OTRO")
ESTADO_INICIAL = Q0
ESTADOS_FINALES = (Q1, Q3)
ESTADO_RECHAZO = QE

TRANSICIONES = {
    Q0: (Q1, QE, QE),
    Q1: (Q1, Q2, QE),
    Q2: (Q3, QE, QE),
    Q3: (Q3, QE, QE),
    QE: (QE, QE, QE),
}


def _categoria(caracter: str) -> int:
    """Convertimos el carácter en la columna D, P u OTRO de la tabla."""
    if "0" <= caracter <= "9":
        return 0
    if caracter == ".":
        return 1
    return 2


def estado_final(cadena: str) -> str:
    """Recorremos la cadena completa y devolvemos el estado donde terminamos."""
    estado = ESTADO_INICIAL
    for caracter in cadena:
        estado = TRANSICIONES[estado][_categoria(caracter)]
    return estado


def clasificar_numero(cadena: str) -> str:
    """Según el estado final decidimos si es ENTERO, DECIMAL o inválido."""
    estado = estado_final(cadena)
    if estado == Q1:
        return ENTERO
    if estado == Q3:
        return DECIMAL
    return NUMERO_INVALIDO


def motivo_numero_invalido(cadena: str) -> str:
    """Explicamos el rechazo del AFD sin convertir la cadena a número."""
    if not cadena:
        return "El número está vacío."
    if cadena[0] == ".":
        return "Falta un dígito antes del punto decimal."

    cantidad_puntos = 0
    for caracter in cadena:
        if caracter == ".":
            cantidad_puntos += 1
        elif not "0" <= caracter <= "9":
            return "Contiene caracteres no permitidos."

    if cantidad_puntos > 1:
        return "Contiene más de un punto decimal."
    if cadena[-1] == ".":
        return "Falta un dígito después del punto decimal."
    return "Formato numérico inválido."

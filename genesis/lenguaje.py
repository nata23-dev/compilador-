"""Especificación léxica de GENESIS.

Aquí reunimos en un solo lugar las palabras reservadas, los operadores, los
separadores y los nombres de las clasificaciones de tokens. El analizador
léxico, el analizador sintáctico, la tabla de símbolos y la interfaz leen
estos datos, así evitamos que cada módulo tenga su propia versión del lenguaje.
"""


# Cada palabra reservada lleva una categoría que solo usamos para elegir su
# color en el editor. El orden también es el orden de precarga en la tabla.
PALABRAS_RESERVADAS = (
    ("ecosistema", "estructura"),
    ("habitat", "estructura"),
    ("especie", "estructura"),
    ("evolucionar", "evolucion"),
    ("ciclos", "evolucion"),
    ("mutar", "evolucion"),
    ("tasa", "evolucion"),
    ("seleccionar", "operaciones"),
    ("por", "operaciones"),
    ("reproducir", "operaciones"),
    ("observar", "operaciones"),
    ("entero", "tipos"),
    ("decimal", "tipos"),
    ("si", "control"),
    ("sino", "control"),
    ("mientras", "control"),
)

# Diccionario para saber en un solo paso si un lexema es palabra reservada.
CATEGORIA_RESERVADA = dict(PALABRAS_RESERVADAS)

OPERADOR_ASIGNACION = ":="
OPERADORES_ARITMETICOS = ("+", "-", "*", "/")
OPERADORES_RELACIONALES = ("==", "!=", "<=", ">=", "<", ">")
SEPARADORES = ("{", "}", "(", ")", ";")

# Operadores de dos caracteres. El analizador léxico los revisa antes que los
# de un carácter para que ">=" no se lea como ">" seguido de "=".
OPERADORES_DOBLES = (":=", "==", "!=", "<=", ">=")

# Clasificaciones de tokens válidos.
PALABRA_RESERVADA = "PALABRA_RESERVADA"
IDENTIFICADOR = "IDENTIFICADOR"
ENTERO = "ENTERO"
DECIMAL = "DECIMAL"
ASIGNACION = "OPERADOR_ASIGNACION"
ARITMETICO = "OPERADOR_ARITMETICO"
RELACIONAL = "OPERADOR_RELACIONAL"
SEPARADOR = "SEPARADOR"

# Clasificaciones de tokens con error léxico.
IDENTIFICADOR_INVALIDO = "IDENTIFICADOR_INVALIDO"
NUMERO_INVALIDO = "NUMERO_INVALIDO"
TOKEN_DESCONOCIDO = "TOKEN_DESCONOCIDO"

CLASIFICACIONES_INVALIDAS = (
    IDENTIFICADOR_INVALIDO,
    NUMERO_INVALIDO,
    TOKEN_DESCONOCIDO,
)


def clasificar_simbolo(lexema: str) -> str | None:
    """Devolvemos la clasificación de un operador o separador, o None."""
    if lexema == OPERADOR_ASIGNACION:
        return ASIGNACION
    if lexema in OPERADORES_ARITMETICOS:
        return ARITMETICO
    if lexema in OPERADORES_RELACIONALES:
        return RELACIONAL
    if lexema in SEPARADORES:
        return SEPARADOR
    return None


def es_letra(caracter: str) -> bool:
    """Revisamos si el carácter es una letra del alfabeto inglés."""
    return "a" <= caracter <= "z" or "A" <= caracter <= "Z"


def es_digito(caracter: str) -> bool:
    return "0" <= caracter <= "9"


def es_caracter_identificador(caracter: str) -> bool:
    """Letras, dígitos y guion bajo: el alfabeto que acepta el AFD."""
    return es_letra(caracter) or es_digito(caracter) or caracter == "_"

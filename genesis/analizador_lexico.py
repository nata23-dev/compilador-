"""Analizador léxico de GENESIS.

Trabajamos en dos pasos:

1. tokenizar() recorre el código carácter por carácter y separa los lexemas.
   Las palabras que podrían ser identificadores y los números quedan como
   "candidatos", porque todavía no los validamos.
2. analizar_codigo() pasa cada candidato por su AFD (identificadores o
   números) y le asigna su clasificación definitiva.

Al final obtenemos una lista ordenada de tokens, con su línea y columna, que
recibe directamente el analizador sintáctico.
"""

from dataclasses import dataclass

from genesis.afd_identificadores import (
    acepta_identificador,
    motivo_identificador_invalido,
)
from genesis.afd_numeros import clasificar_numero, motivo_numero_invalido
from genesis.lenguaje import (
    CATEGORIA_RESERVADA,
    IDENTIFICADOR,
    IDENTIFICADOR_INVALIDO,
    NUMERO_INVALIDO,
    OPERADORES_DOBLES,
    PALABRA_RESERVADA,
    TOKEN_DESCONOCIDO,
    clasificar_simbolo,
    es_caracter_identificador,
    es_digito,
    es_letra,
)

# Clasificaciones temporales que solo existen entre los dos pasos.
IDENTIFICADOR_CANDIDATO = "IDENTIFICADOR_CANDIDATO"
NUMERO_CANDIDATO = "NUMERO_CANDIDATO"


@dataclass(frozen=True, slots=True)
class Token:
    lexema: str
    clasificacion: str
    linea: int
    columna: int


@dataclass(frozen=True, slots=True)
class ErrorLexico:
    token: Token
    descripcion: str

    def __str__(self) -> str:
        return (
            f"Error léxico en la línea {self.token.linea}, columna "
            f"{self.token.columna}: '{self.token.lexema}'. {self.descripcion}"
        )


def _es_parte_de_palabra(caracter: str) -> bool:
    """Aceptamos también letras con acento o ñ dentro de la palabra.

    Así el AFD recibe la palabra completa (por ejemplo "población") y la
    rechaza como un solo identificador inválido, en lugar de partirla en
    varios tokens sueltos.
    """
    return es_caracter_identificador(caracter) or caracter.isalpha()


def tokenizar(codigo: str) -> list[Token]:
    """Separamos el código en lexemas, sin validar todavía con los AFD."""
    tokens: list[Token] = []
    posicion = 0
    linea = 1
    columna = 1

    while posicion < len(codigo):
        caracter = codigo[posicion]

        # Los saltos de línea pueden venir como \n, \r o \r\n.
        if caracter == "\r" or caracter == "\n":
            if caracter == "\r" and codigo[posicion + 1:posicion + 2] == "\n":
                posicion += 2
            else:
                posicion += 1
            linea += 1
            columna = 1
            continue

        # Los espacios y tabulaciones solo separan tokens.
        if caracter == " " or caracter == "\t":
            posicion += 1
            columna += 1
            continue

        inicio = posicion
        siguiente = codigo[posicion + 1:posicion + 2]

        if es_letra(caracter) or caracter == "_" or caracter.isalpha():
            # Leemos la palabra completa y después vemos si es reservada.
            posicion += 1
            while posicion < len(codigo) and _es_parte_de_palabra(codigo[posicion]):
                posicion += 1
            lexema = codigo[inicio:posicion]
            if lexema in CATEGORIA_RESERVADA:
                clasificacion = PALABRA_RESERVADA
            else:
                clasificacion = IDENTIFICADOR_CANDIDATO

        elif es_digito(caracter) or (caracter == "." and es_digito(siguiente)):
            # Juntamos dígitos, puntos y letras pegadas para que el AFD de
            # números decida si el candidato es válido (por ejemplo "8ciclos"
            # o "1.2.3" se rechazan completos).
            posicion += 1
            while posicion < len(codigo) and (
                _es_parte_de_palabra(codigo[posicion]) or codigo[posicion] == "."
            ):
                posicion += 1
            lexema = codigo[inicio:posicion]
            clasificacion = NUMERO_CANDIDATO

        elif caracter + siguiente in OPERADORES_DOBLES:
            # Primero probamos los operadores de dos caracteres.
            posicion += 2
            lexema = caracter + siguiente
            clasificacion = clasificar_simbolo(lexema)

        elif clasificar_simbolo(caracter) is not None:
            posicion += 1
            lexema = caracter
            clasificacion = clasificar_simbolo(caracter)

        else:
            # Cualquier otro carácter no pertenece al alfabeto de GENESIS.
            posicion += 1
            lexema = caracter
            clasificacion = TOKEN_DESCONOCIDO

        tokens.append(Token(lexema, clasificacion, linea, columna))
        columna += posicion - inicio

    return tokens


def analizar_codigo(codigo: str) -> list[Token]:
    """Validamos cada candidato con su AFD y conservamos el orden original."""
    resultado: list[Token] = []
    for token in tokenizar(codigo):
        if token.clasificacion == IDENTIFICADOR_CANDIDATO:
            if acepta_identificador(token.lexema):
                clasificacion = IDENTIFICADOR
            else:
                clasificacion = IDENTIFICADOR_INVALIDO
            token = Token(token.lexema, clasificacion, token.linea, token.columna)
        elif token.clasificacion == NUMERO_CANDIDATO:
            token = Token(
                token.lexema,
                clasificar_numero(token.lexema),
                token.linea,
                token.columna,
            )
        resultado.append(token)
    return resultado


def errores_lexicos(tokens: list[Token]) -> list[ErrorLexico]:
    """Reunimos los tokens rechazados junto con una explicación del error."""
    errores: list[ErrorLexico] = []
    for token in tokens:
        if token.clasificacion == IDENTIFICADOR_INVALIDO:
            descripcion = (
                "Identificador inválido. "
                + motivo_identificador_invalido(token.lexema)
            )
        elif token.clasificacion == NUMERO_INVALIDO:
            descripcion = "Número inválido. " + motivo_numero_invalido(token.lexema)
        elif token.clasificacion == TOKEN_DESCONOCIDO:
            descripcion = "Símbolo desconocido; no pertenece al lenguaje."
        else:
            continue
        errores.append(ErrorLexico(token, descripcion))
    return errores

"""Gramática libre de contexto de GENESIS: GLC = (V, Σ, R, S).

Escribimos aquí las mismas producciones de docs/gramatica.md, numeradas y en
el mismo orden. El analizador sintáctico registra el número de cada
producción que aplica, y la interfaz muestra el texto que guardamos aquí.
Las pruebas también usan estos datos para calcular PRIMERO y SIGUIENTE y
comprobar que la gramática es LL(1).

Cada producción es una tupla (variable, lado derecho). Un lado derecho vacío
representa λ.
"""

LAMBDA = "λ"
FIN = "$"
SIMBOLO_INICIAL = "S"

# Las producciones de R. La posición en la tupla (contando desde 1) es el
# número de la producción.
PRODUCCIONES = (
    # Programa y cuerpo del ecosistema
    ("S", ("ecosistema", "id", "{", "CUERPO", "}")),                   # 1
    ("CUERPO", ("ELEMENTO", "CUERPO")),                                # 2
    ("CUERPO", ()),                                                    # 3
    ("ELEMENTO", ("HABITAT",)),                                        # 4
    ("ELEMENTO", ("ESPECIE",)),                                        # 5
    ("ELEMENTO", ("DECLARACION",)),                                    # 6
    ("ELEMENTO", ("INSTRUCCION",)),                                    # 7
    # Hábitats, especies y sus propiedades
    ("HABITAT", ("habitat", "id", "{", "PROPIEDADES", "}")),           # 8
    ("ESPECIE", ("especie", "id", "{", "PROPIEDADES", "}")),           # 9
    ("PROPIEDADES", ("ASIGNACION", "PROPIEDADES")),                    # 10
    ("PROPIEDADES", ()),                                               # 11
    # Declaraciones
    ("DECLARACION", ("TIPO", "id", ";")),                              # 12
    ("TIPO", ("entero",)),                                             # 13
    ("TIPO", ("decimal",)),                                            # 14
    # Bloques e instrucciones
    ("BLOQUE", ("INSTRUCCION", "BLOQUE")),                             # 15
    ("BLOQUE", ()),                                                    # 16
    ("INSTRUCCION", ("ASIGNACION",)),                                  # 17
    ("INSTRUCCION", ("DECISION",)),                                    # 18
    ("INSTRUCCION", ("REPETICION",)),                                  # 19
    ("INSTRUCCION", ("EVOLUCION",)),                                   # 20
    ("INSTRUCCION", ("OPERACION",)),                                   # 21
    ("ASIGNACION", ("id", ":=", "EXPRESION", ";")),                    # 22
    ("DECISION", ("si", "(", "CONDICION", ")", "{", "BLOQUE", "}",
                  "ALTERNATIVA")),                                     # 23
    ("ALTERNATIVA", ("sino", "{", "BLOQUE", "}")),                     # 24
    ("ALTERNATIVA", ()),                                               # 25
    ("REPETICION", ("mientras", "(", "CONDICION", ")", "{", "BLOQUE",
                    "}")),                                             # 26
    ("EVOLUCION", ("evolucionar", "num_entero", "ciclos", "{", "BLOQUE",
                   "}")),                                              # 27
    ("OPERACION", ("mutar", "id", "id", "tasa", "NUMERO", ";")),       # 28
    ("OPERACION", ("seleccionar", "id", "por", "id", ";")),            # 29
    ("OPERACION", ("reproducir", "id", ";")),                          # 30
    ("OPERACION", ("observar", "id", ";")),                            # 31
    # Condiciones
    ("CONDICION", ("EXPRESION", "RELACIONAL", "EXPRESION")),           # 32
    ("RELACIONAL", ("==",)),                                           # 33
    ("RELACIONAL", ("!=",)),                                           # 34
    ("RELACIONAL", ("<",)),                                            # 35
    ("RELACIONAL", (">",)),                                            # 36
    ("RELACIONAL", ("<=",)),                                           # 37
    ("RELACIONAL", (">=",)),                                           # 38
    # Expresiones aritméticas (sin recursividad izquierda)
    ("EXPRESION", ("TERMINO", "RESTO_EXPRESION")),                     # 39
    ("RESTO_EXPRESION", ("+", "TERMINO", "RESTO_EXPRESION")),          # 40
    ("RESTO_EXPRESION", ("-", "TERMINO", "RESTO_EXPRESION")),          # 41
    ("RESTO_EXPRESION", ()),                                           # 42
    ("TERMINO", ("FACTOR", "RESTO_TERMINO")),                          # 43
    ("RESTO_TERMINO", ("*", "FACTOR", "RESTO_TERMINO")),               # 44
    ("RESTO_TERMINO", ("/", "FACTOR", "RESTO_TERMINO")),               # 45
    ("RESTO_TERMINO", ()),                                             # 46
    ("FACTOR", ("(", "EXPRESION", ")")),                               # 47
    ("FACTOR", ("id",)),                                               # 48
    ("FACTOR", ("NUMERO",)),                                           # 49
    ("NUMERO", ("num_entero",)),                                       # 50
    ("NUMERO", ("num_decimal",)),                                      # 51
)

# V: las variables aparecen en el orden en que las definimos.
VARIABLES = tuple(dict.fromkeys(variable for variable, _ in PRODUCCIONES))


def es_variable(simbolo: str) -> bool:
    return simbolo in VARIABLES


# Σ: todo símbolo del lado derecho que no sea variable es terminal.
TERMINALES = tuple(
    dict.fromkeys(
        simbolo
        for _, derecha in PRODUCCIONES
        for simbolo in derecha
        if not es_variable(simbolo)
    )
)


def texto_produccion(numero: int) -> str:
    """Escribimos la producción como en clase: VARIABLE → símbolos."""
    variable, derecha = PRODUCCIONES[numero - 1]
    return f"{variable} → {' '.join(derecha) if derecha else LAMBDA}"

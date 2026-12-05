"""Cálculos sobre la gramática que usamos en las pruebas y en la documentación.

Calculamos PRIMERO, SIGUIENTE y la tabla predictiva LL(1) directamente de
genesis/gramatica.py, para comprobar que la gramática no tiene conflictos.
"""

from genesis.gramatica import (
    FIN,
    LAMBDA,
    PRODUCCIONES,
    SIMBOLO_INICIAL,
    VARIABLES,
    es_variable,
)


def primero_de_cadena(simbolos, primeros) -> set[str]:
    """PRIMERO de una secuencia de símbolos; incluye λ si todos pueden ser λ."""
    resultado: set[str] = set()
    for simbolo in simbolos:
        if not es_variable(simbolo):
            resultado.add(simbolo)
            return resultado
        resultado |= primeros[simbolo] - {LAMBDA}
        if LAMBDA not in primeros[simbolo]:
            return resultado
    resultado.add(LAMBDA)
    return resultado


def calcular_primeros() -> dict[str, set[str]]:
    # Repetimos hasta que ningún conjunto cambie (punto fijo).
    primeros = {variable: set() for variable in VARIABLES}
    cambio = True
    while cambio:
        cambio = False
        for variable, derecha in PRODUCCIONES:
            nuevos = primero_de_cadena(derecha, primeros)
            if not nuevos <= primeros[variable]:
                primeros[variable] |= nuevos
                cambio = True
    return primeros


def calcular_siguientes(primeros) -> dict[str, set[str]]:
    siguientes = {variable: set() for variable in VARIABLES}
    siguientes[SIMBOLO_INICIAL].add(FIN)
    cambio = True
    while cambio:
        cambio = False
        for variable, derecha in PRODUCCIONES:
            for posicion, simbolo in enumerate(derecha):
                if not es_variable(simbolo):
                    continue
                resto = primero_de_cadena(derecha[posicion + 1:], primeros)
                nuevos = resto - {LAMBDA}
                if LAMBDA in resto:
                    nuevos |= siguientes[variable]
                if not nuevos <= siguientes[simbolo]:
                    siguientes[simbolo] |= nuevos
                    cambio = True
    return siguientes


def tabla_predictiva():
    """Construimos M[variable, terminal] y devolvemos también los conflictos."""
    primeros = calcular_primeros()
    siguientes = calcular_siguientes(primeros)
    tabla: dict[tuple[str, str], int] = {}
    conflictos: list[tuple[str, str, int, int]] = []
    for numero, (variable, derecha) in enumerate(PRODUCCIONES, start=1):
        prediccion = primero_de_cadena(derecha, primeros)
        if LAMBDA in prediccion:
            prediccion = (prediccion - {LAMBDA}) | siguientes[variable]
        for terminal in prediccion:
            clave = (variable, terminal)
            if clave in tabla:
                conflictos.append((variable, terminal, tabla[clave], numero))
            else:
                tabla[clave] = numero
    return tabla, conflictos


def variables_alcanzables() -> set[str]:
    alcanzables = {SIMBOLO_INICIAL}
    pendientes = [SIMBOLO_INICIAL]
    while pendientes:
        actual = pendientes.pop()
        for variable, derecha in PRODUCCIONES:
            if variable == actual:
                for simbolo in derecha:
                    if es_variable(simbolo) and simbolo not in alcanzables:
                        alcanzables.add(simbolo)
                        pendientes.append(simbolo)
    return alcanzables


def variables_productivas() -> set[str]:
    """Variables que pueden derivar una cadena formada solo por terminales."""
    productivas: set[str] = set()
    cambio = True
    while cambio:
        cambio = False
        for variable, derecha in PRODUCCIONES:
            if variable not in productivas and all(
                not es_variable(simbolo) or simbolo in productivas
                for simbolo in derecha
            ):
                productivas.add(variable)
                cambio = True
    return productivas


if __name__ == "__main__":
    # Imprimimos los conjuntos para copiarlos a docs/gramatica.md.
    primeros = calcular_primeros()
    siguientes = calcular_siguientes(primeros)
    for variable in VARIABLES:
        print(
            f"| {variable} | {', '.join(sorted(primeros[variable]))} | "
            f"{', '.join(sorted(siguientes[variable]))} |"
        )
    print("conflictos:", tabla_predictiva()[1])

"""Analizador sintáctico descendente recursivo de GENESIS.

Escribimos una función por cada variable de la gramática (docs/gramatica.md).
Cada función revisa el token actual, elige la producción que corresponde
(la gramática es LL(1), así que basta con ver un token) y la registra antes
de reconocer sus símbolos, de izquierda a derecha:

- Si el símbolo es terminal, lo comparamos con el token actual y lo consumimos.
- Si es variable, llamamos a la función de esa variable.

Las producciones recursivas por la derecha que forman listas (CUERPO,
PROPIEDADES, BLOQUE, RESTO_EXPRESION y RESTO_TERMINO) las implementamos con
un ciclo while: cada vuelta aplica la producción recursiva y, cuando el token
ya no permite seguir, aplicamos la producción λ. El resultado es el mismo que
con recursión, pero un programa largo no agota la pila de Python.

Nos detenemos en el primer error sintáctico. Intentar recuperarnos suele
provocar errores en cascada que confunden más de lo que ayudan, así que
preferimos reportar un solo error con su posición exacta.
"""

from dataclasses import dataclass, field
from typing import NoReturn

from genesis.analizador_lexico import Token
from genesis.gramatica import FIN, PRODUCCIONES
from genesis.lenguaje import (
    CLASIFICACIONES_INVALIDAS,
    DECIMAL,
    ENTERO,
    IDENTIFICADOR,
    OPERADORES_RELACIONALES,
    PALABRA_RESERVADA,
)

# Máximo de bloques y paréntesis anidados que aceptamos. Con este límite
# protegemos al analizador de programas que agotarían la pila de Python.
LIMITE_ANIDAMIENTO = 100

# Conjuntos PRIMERO que usamos para elegir producciones. Las pruebas
# comprueban que coinciden con los calculados a partir de la gramática.
PRIMERO_OPERACION = frozenset({"mutar", "seleccionar", "reproducir", "observar"})
PRIMERO_INSTRUCCION = frozenset(
    {"id", "si", "mientras", "evolucionar"} | PRIMERO_OPERACION
)
PRIMERO_ELEMENTO = frozenset(
    {"habitat", "especie", "entero", "decimal"} | PRIMERO_INSTRUCCION
)


def terminal_de(token: Token | None) -> str:
    """Traducimos un token al terminal de la gramática que representa."""
    if token is None:
        return FIN
    if token.clasificacion == IDENTIFICADOR:
        return "id"
    if token.clasificacion == ENTERO:
        return "num_entero"
    if token.clasificacion == DECIMAL:
        return "num_decimal"
    # Palabras reservadas, operadores y separadores se representan a sí mismos.
    return token.lexema


def describir_terminal(terminal: str) -> str:
    if terminal == "id":
        return "un identificador"
    if terminal == "num_entero":
        return "un número entero"
    if terminal == "num_decimal":
        return "un número decimal"
    return f"'{terminal}'"


def describir_token(token: Token | None) -> str:
    if token is None:
        return "el final del archivo"
    if token.clasificacion == PALABRA_RESERVADA:
        return f"la palabra reservada '{token.lexema}'"
    return f"'{token.lexema}'"


@dataclass(frozen=True, slots=True)
class Paso:
    """Un renglón del recorrido: una producción aplicada o un token consumido."""

    orden: int
    produccion: int  # 0 cuando el paso es un token consumido
    terminal: str  # terminal consumido; vacío en las producciones
    token: Token | None  # token actual en ese momento

    @property
    def variable(self) -> str:
        return PRODUCCIONES[self.produccion - 1][0] if self.produccion else ""


@dataclass(frozen=True, slots=True)
class ErrorSintactico:
    linea: int
    columna: int
    encontrado: str
    mensaje: str

    def __str__(self) -> str:
        return (
            f"Error sintáctico en la línea {self.linea}, columna "
            f"{self.columna}: {self.mensaje}"
        )


@dataclass(slots=True)
class ResultadoSintactico:
    aceptado: bool
    pasos: list[Paso] = field(default_factory=list)
    error: ErrorSintactico | None = None


class _AnalisisDetenido(Exception):
    """La lanzamos para salir de todas las funciones al primer error."""

    def __init__(self, error: ErrorSintactico) -> None:
        super().__init__(str(error))
        self.error = error


class AnalizadorSintactico:
    def __init__(self, tokens: list[Token]) -> None:
        for token in tokens:
            # Si hay errores léxicos no analizamos la sintaxis: un token
            # inválido produciría errores sintácticos engañosos.
            if token.clasificacion in CLASIFICACIONES_INVALIDAS:
                raise ValueError(
                    "El análisis sintáctico requiere tokens sin errores léxicos."
                )
        self.tokens = tokens
        self.posicion = 0
        self.pasos: list[Paso] = []
        self.anidamiento = 0

    # ------------------------------------------------------------------
    # Funciones auxiliares
    # ------------------------------------------------------------------

    def _actual(self) -> Token | None:
        """Devolvemos el token actual, o None si ya llegamos al final."""
        if self.posicion < len(self.tokens):
            return self.tokens[self.posicion]
        return None

    def _terminal(self) -> str:
        return terminal_de(self._actual())

    def _es(self, *terminales: str) -> bool:
        return self._terminal() in terminales

    def _aplicar(self, numero: int) -> None:
        """Registramos la producción que vamos a reconocer."""
        self.pasos.append(Paso(len(self.pasos) + 1, numero, "", self._actual()))

    def _consumir(self) -> Token:
        """Registramos el token actual como reconocido y avanzamos."""
        token = self.tokens[self.posicion]
        self.pasos.append(Paso(len(self.pasos) + 1, 0, terminal_de(token), token))
        self.posicion += 1
        return token

    def _esperar(self, terminal: str, contexto: str) -> Token:
        """Consumimos el terminal indicado o detenemos el análisis."""
        if self._terminal() == terminal:
            return self._consumir()
        self._error(
            f"Se esperaba {describir_terminal(terminal)} {contexto}, "
            f"pero se encontró {describir_token(self._actual())}.",
            falta_simbolo=True,
        )

    def _error(self, mensaje: str, falta_simbolo: bool = False) -> NoReturn:
        """Calculamos la posición del error y detenemos el análisis."""
        actual = self._actual()
        anterior = self.tokens[self.posicion - 1] if self.posicion > 0 else None
        if actual is None or (
            falta_simbolo and anterior is not None and actual.linea != anterior.linea
        ):
            # Si falta un símbolo y el siguiente token está en otra línea (o ya
            # no hay tokens), señalamos justo después del token anterior,
            # porque ahí es donde debía escribirse el símbolo.
            if anterior is None:
                linea, columna = 1, 1
            else:
                linea = anterior.linea
                columna = anterior.columna + len(anterior.lexema)
        else:
            linea, columna = actual.linea, actual.columna
        encontrado = actual.lexema if actual is not None else FIN
        raise _AnalisisDetenido(ErrorSintactico(linea, columna, encontrado, mensaje))

    def _entrar_anidamiento(self) -> None:
        self.anidamiento += 1
        if self.anidamiento > LIMITE_ANIDAMIENTO:
            self._error(
                f"El programa supera el límite de {LIMITE_ANIDAMIENTO} bloques "
                "o paréntesis anidados."
            )

    def _salir_anidamiento(self) -> None:
        self.anidamiento -= 1

    # ------------------------------------------------------------------
    # Punto de entrada
    # ------------------------------------------------------------------

    def analizar(self) -> ResultadoSintactico:
        try:
            self.programa()
            # El programa termina con la llave que cierra el ecosistema.
            # Cualquier token que sobre después es un error.
            if self._actual() is not None:
                self._error(
                    "Se encontraron símbolos después de la llave que cierra el "
                    f"ecosistema ({describir_token(self._actual())}). El "
                    "programa debe terminar con '}'."
                )
        except _AnalisisDetenido as detenido:
            return ResultadoSintactico(False, self.pasos, detenido.error)
        return ResultadoSintactico(True, self.pasos)

    # ------------------------------------------------------------------
    # Una función por variable de la gramática
    # ------------------------------------------------------------------

    def programa(self) -> None:
        # S → ecosistema id { CUERPO }
        self._aplicar(1)
        self._esperar("ecosistema", "al inicio del programa")
        self._esperar("id", "como nombre del ecosistema")
        self._esperar("{", "para abrir el ecosistema")
        self.cuerpo()
        self._esperar("}", "para cerrar el ecosistema")

    def cuerpo(self) -> None:
        # CUERPO → ELEMENTO CUERPO, mientras el token pueda iniciar un elemento.
        while self._terminal() in PRIMERO_ELEMENTO:
            self._aplicar(2)
            self.elemento()
        # CUERPO → λ solo es válida si sigue la llave que cierra el ecosistema.
        if self._es("}"):
            self._aplicar(3)
        elif self._es("sino"):
            self._error_sino()
        else:
            self._error(
                "Se esperaba un hábitat, una especie, una declaración, una "
                "instrucción o '}' para cerrar el ecosistema, pero se encontró "
                f"{describir_token(self._actual())}."
            )

    def elemento(self) -> None:
        if self._es("habitat"):
            self._aplicar(4)  # ELEMENTO → HABITAT
            self.habitat()
        elif self._es("especie"):
            self._aplicar(5)  # ELEMENTO → ESPECIE
            self.especie()
        elif self._es("entero", "decimal"):
            self._aplicar(6)  # ELEMENTO → DECLARACION
            self.declaracion()
        elif self._terminal() in PRIMERO_INSTRUCCION:
            self._aplicar(7)  # ELEMENTO → INSTRUCCION
            self.instruccion()
        else:
            self._error(
                "Se esperaba un hábitat, una especie, una declaración o una "
                f"instrucción, pero se encontró {describir_token(self._actual())}."
            )

    def habitat(self) -> None:
        # HABITAT → habitat id { PROPIEDADES }
        self._aplicar(8)
        self._esperar("habitat", "al inicio del hábitat")
        self._esperar("id", "como nombre del hábitat")
        self._esperar("{", "para abrir el hábitat")
        self.propiedades()
        self._esperar("}", "para cerrar el hábitat")

    def especie(self) -> None:
        # ESPECIE → especie id { PROPIEDADES }
        self._aplicar(9)
        self._esperar("especie", "al inicio de la especie")
        self._esperar("id", "como nombre de la especie")
        self._esperar("{", "para abrir la especie")
        self.propiedades()
        self._esperar("}", "para cerrar la especie")

    def propiedades(self) -> None:
        # PROPIEDADES → ASIGNACION PROPIEDADES, mientras haya un identificador.
        while self._es("id"):
            self._aplicar(10)
            self.asignacion()
        if self._es("}"):
            self._aplicar(11)  # PROPIEDADES → λ
        else:
            self._error(
                "Dentro de un hábitat o una especie solo se permiten propiedades "
                "con la forma nombre := expresión; o '}' para cerrar, pero se "
                f"encontró {describir_token(self._actual())}."
            )

    def declaracion(self) -> None:
        # DECLARACION → TIPO id ;
        self._aplicar(12)
        self.tipo()
        self._esperar("id", "después del tipo en la declaración")
        self._esperar(";", "al final de la declaración")

    def tipo(self) -> None:
        if self._es("entero"):
            self._aplicar(13)  # TIPO → entero
        elif self._es("decimal"):
            self._aplicar(14)  # TIPO → decimal
        else:
            self._error(
                "Se esperaba un tipo ('entero' o 'decimal'), pero se encontró "
                f"{describir_token(self._actual())}."
            )
        self._consumir()

    def bloque(self) -> None:
        self._entrar_anidamiento()
        # BLOQUE → INSTRUCCION BLOQUE, mientras el token pueda iniciar una
        # instrucción.
        while self._terminal() in PRIMERO_INSTRUCCION:
            self._aplicar(15)
            self.instruccion()
        if self._es("}"):
            self._aplicar(16)  # BLOQUE → λ
        elif self._es("entero", "decimal"):
            self._error(
                "Las declaraciones solo pueden escribirse en el cuerpo del "
                "ecosistema, no dentro de un bloque."
            )
        elif self._es("habitat", "especie"):
            self._error(
                "Los hábitats y las especies solo pueden definirse en el cuerpo "
                "del ecosistema, no dentro de un bloque."
            )
        elif self._es("sino"):
            self._error_sino()
        else:
            self._error(
                "Se esperaba una instrucción o '}' para cerrar el bloque, pero "
                f"se encontró {describir_token(self._actual())}."
            )
        self._salir_anidamiento()

    def instruccion(self) -> None:
        if self._es("id"):
            self._aplicar(17)  # INSTRUCCION → ASIGNACION
            self.asignacion()
        elif self._es("si"):
            self._aplicar(18)  # INSTRUCCION → DECISION
            self.decision()
        elif self._es("mientras"):
            self._aplicar(19)  # INSTRUCCION → REPETICION
            self.repeticion()
        elif self._es("evolucionar"):
            self._aplicar(20)  # INSTRUCCION → EVOLUCION
            self.evolucion()
        elif self._terminal() in PRIMERO_OPERACION:
            self._aplicar(21)  # INSTRUCCION → OPERACION
            self.operacion()
        else:
            self._error(
                "Se esperaba una instrucción, pero se encontró "
                f"{describir_token(self._actual())}."
            )

    def asignacion(self) -> None:
        # ASIGNACION → id := EXPRESION ;
        self._aplicar(22)
        self._esperar("id", "al inicio de la asignación")
        self._esperar(":=", "después del identificador en la asignación")
        self.expresion()
        self._esperar(";", "al final de la asignación")

    def decision(self) -> None:
        # DECISION → si ( CONDICION ) { BLOQUE } ALTERNATIVA
        self._aplicar(23)
        self._esperar("si", "al inicio de la decisión")
        self._esperar("(", "después de 'si'")
        self.condicion()
        self._esperar(")", "para cerrar la condición del 'si'")
        self._esperar("{", "para abrir el bloque del 'si'")
        self.bloque()
        self._esperar("}", "para cerrar el bloque del 'si'")
        self.alternativa()

    def alternativa(self) -> None:
        if self._es("sino"):
            # ALTERNATIVA → sino { BLOQUE }
            self._aplicar(24)
            self._consumir()
            self._esperar("{", "para abrir el bloque del 'sino'")
            self.bloque()
            self._esperar("}", "para cerrar el bloque del 'sino'")
        else:
            # ALTERNATIVA → λ. El token que sigue lo revisa quien nos llamó.
            self._aplicar(25)

    def repeticion(self) -> None:
        # REPETICION → mientras ( CONDICION ) { BLOQUE }
        self._aplicar(26)
        self._esperar("mientras", "al inicio de la repetición")
        self._esperar("(", "después de 'mientras'")
        self.condicion()
        self._esperar(")", "para cerrar la condición del 'mientras'")
        self._esperar("{", "para abrir el bloque del 'mientras'")
        self.bloque()
        self._esperar("}", "para cerrar el bloque del 'mientras'")

    def evolucion(self) -> None:
        # EVOLUCION → evolucionar num_entero ciclos { BLOQUE }
        self._aplicar(27)
        self._esperar("evolucionar", "al inicio de la evolución")
        self._esperar("num_entero", "con la cantidad de ciclos")
        self._esperar("ciclos", "después de la cantidad de ciclos")
        self._esperar("{", "para abrir el bloque de 'evolucionar'")
        self.bloque()
        self._esperar("}", "para cerrar el bloque de 'evolucionar'")

    def operacion(self) -> None:
        if self._es("mutar"):
            # OPERACION → mutar id id tasa NUMERO ;
            self._aplicar(28)
            self._consumir()
            self._esperar("id", "con la especie que muta")
            self._esperar("id", "con la propiedad que muta")
            self._esperar("tasa", "antes del valor de la mutación")
            self.numero()
            self._esperar(";", "al final de 'mutar'")
        elif self._es("seleccionar"):
            # OPERACION → seleccionar id por id ;
            self._aplicar(29)
            self._consumir()
            self._esperar("id", "con la especie que se selecciona")
            self._esperar("por", "después de la especie en 'seleccionar'")
            self._esperar("id", "con la propiedad usada para seleccionar")
            self._esperar(";", "al final de 'seleccionar'")
        elif self._es("reproducir"):
            # OPERACION → reproducir id ;
            self._aplicar(30)
            self._consumir()
            self._esperar("id", "con la especie que se reproduce")
            self._esperar(";", "al final de 'reproducir'")
        elif self._es("observar"):
            # OPERACION → observar id ;
            self._aplicar(31)
            self._consumir()
            self._esperar("id", "con lo que se va a observar")
            self._esperar(";", "al final de 'observar'")
        else:
            self._error(
                "Se esperaba 'mutar', 'seleccionar', 'reproducir' u 'observar', "
                f"pero se encontró {describir_token(self._actual())}."
            )

    def condicion(self) -> None:
        # CONDICION → EXPRESION RELACIONAL EXPRESION
        self._aplicar(32)
        self.expresion()
        self.relacional()
        self.expresion()

    def relacional(self) -> None:
        # RELACIONAL → == | != | < | > | <= | >=  (producciones 33 a 38)
        terminal = self._terminal()
        if terminal not in OPERADORES_RELACIONALES:
            self._error(
                "Se esperaba un operador relacional (==, !=, <, >, <=, >=) en la "
                f"condición, pero se encontró {describir_token(self._actual())}."
            )
        numeros = {"==": 33, "!=": 34, "<": 35, ">": 36, "<=": 37, ">=": 38}
        self._aplicar(numeros[terminal])
        self._consumir()

    def expresion(self) -> None:
        # EXPRESION → TERMINO RESTO_EXPRESION
        self._aplicar(39)
        self.termino()
        self.resto_expresion()

    def resto_expresion(self) -> None:
        # Cada + o - aplica una vez la producción recursiva. Así la suma y la
        # resta quedan con menor precedencia que * y /.
        while self._es("+", "-"):
            self._aplicar(40 if self._es("+") else 41)
            self._consumir()
            self.termino()
        self._aplicar(42)  # RESTO_EXPRESION → λ

    def termino(self) -> None:
        # TERMINO → FACTOR RESTO_TERMINO
        self._aplicar(43)
        self.factor()
        self.resto_termino()

    def resto_termino(self) -> None:
        while self._es("*", "/"):
            self._aplicar(44 if self._es("*") else 45)
            self._consumir()
            self.factor()
        self._aplicar(46)  # RESTO_TERMINO → λ

    def factor(self) -> None:
        if self._es("("):
            # FACTOR → ( EXPRESION ). Los paréntesis tienen la mayor precedencia.
            self._aplicar(47)
            self._entrar_anidamiento()
            self._consumir()
            self.expresion()
            self._esperar(")", "para cerrar el paréntesis de la expresión")
            self._salir_anidamiento()
        elif self._es("id"):
            self._aplicar(48)  # FACTOR → id
            self._consumir()
        elif self._es("num_entero", "num_decimal"):
            self._aplicar(49)  # FACTOR → NUMERO
            self.numero()
        else:
            self._error(
                "Se esperaba un número, un identificador o '(' en la expresión, "
                f"pero se encontró {describir_token(self._actual())}."
            )

    def numero(self) -> None:
        if self._es("num_entero"):
            self._aplicar(50)  # NUMERO → num_entero
        elif self._es("num_decimal"):
            self._aplicar(51)  # NUMERO → num_decimal
        else:
            self._error(
                "Se esperaba un número, pero se encontró "
                f"{describir_token(self._actual())}."
            )
        self._consumir()

    def _error_sino(self) -> NoReturn:
        self._error(
            "'sino' solo puede escribirse justo después de cerrar el bloque "
            "de un 'si'."
        )


def analizar_sintaxis(tokens: list[Token]) -> ResultadoSintactico:
    """Analizamos la lista de tokens y devolvemos el recorrido y el resultado."""
    return AnalizadorSintactico(tokens).analizar()

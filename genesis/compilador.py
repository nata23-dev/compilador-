"""Unimos las etapas del compilador en un solo proceso.

    código fuente → analizador léxico → tabla HASH → analizador sintáctico

La interfaz y las pruebas de integración usan esta función, así ambas
ejecutan exactamente el mismo proceso.
"""

from dataclasses import dataclass, field
from pathlib import Path

from genesis.analizador_lexico import (
    ErrorLexico,
    Token,
    analizar_codigo,
    errores_lexicos,
)
from genesis.analizador_sintactico import ResultadoSintactico, analizar_sintaxis
from genesis.tabla_simbolos import (
    RUTA_TABLA,
    ErrorTablaSimbolos,
    ReporteTabla,
    construir_tabla,
)


@dataclass(slots=True)
class ResultadoCompilacion:
    tokens: list[Token]
    errores_lexicos: list[ErrorLexico]
    reporte_tabla: ReporteTabla | None = None
    error_tabla: str | None = None  # error del sistema al guardar la tabla
    sintaxis: ResultadoSintactico | None = None  # None si no se pudo analizar
    avisos: list[str] = field(default_factory=list)

    @property
    def lexico_correcto(self) -> bool:
        return not self.errores_lexicos

    @property
    def tabla_correcta(self) -> bool:
        return (
            self.error_tabla is None
            and self.reporte_tabla is not None
            and not self.reporte_tabla.no_almacenados
        )

    @property
    def sintaxis_correcta(self) -> bool:
        return self.sintaxis is not None and self.sintaxis.aceptado

    @property
    def aceptado(self) -> bool:
        """Solo aceptamos el programa si todas las etapas terminaron bien."""
        return self.lexico_correcto and self.tabla_correcta and self.sintaxis_correcta


def compilar(codigo: str, ruta_tabla: Path = RUTA_TABLA) -> ResultadoCompilacion:
    # 1. Análisis léxico: obtenemos los tokens y los errores léxicos.
    tokens = analizar_codigo(codigo)
    resultado = ResultadoCompilacion(tokens, errores_lexicos(tokens))

    # 2. Tabla de símbolos: guardamos los tokens válidos aunque haya errores
    #    léxicos, para que se pueda consultar lo que sí se reconoció.
    try:
        resultado.reporte_tabla = construir_tabla(tokens, ruta_tabla)
    except (OSError, ErrorTablaSimbolos) as error:
        resultado.error_tabla = str(error)

    # 3. Análisis sintáctico: solo lo hacemos si no hubo errores léxicos,
    #    porque un token inválido provocaría errores sintácticos engañosos.
    if resultado.lexico_correcto:
        resultado.sintaxis = analizar_sintaxis(tokens)
    else:
        resultado.avisos.append(
            "No realizamos el análisis sintáctico porque hay errores léxicos."
        )
    return resultado

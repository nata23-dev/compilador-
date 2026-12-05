"""Pruebas formales de la gramática y de su correspondencia con el analizador."""

from pathlib import Path
import re
import unittest

from genesis.analizador_lexico import analizar_codigo
from genesis import analizador_sintactico as sintactico
from genesis.analizador_sintactico import analizar_sintaxis, terminal_de
from genesis.gramatica import (
    FIN,
    PRODUCCIONES,
    SIMBOLO_INICIAL,
    TERMINALES,
    VARIABLES,
    es_variable,
    texto_produccion,
)
from genesis.lenguaje import (
    OPERADOR_ASIGNACION,
    OPERADORES_ARITMETICOS,
    OPERADORES_RELACIONALES,
    PALABRAS_RESERVADAS,
    SEPARADORES,
)
from pruebas.analisis_gramatica import (
    calcular_primeros,
    tabla_predictiva,
    variables_alcanzables,
    variables_productivas,
)

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS_VALIDOS = sorted((RAIZ / "ejemplos" / "validos").glob("*.gen"))


def recorrido(codigo):
    resultado = analizar_sintaxis(analizar_codigo(codigo))
    assert resultado.aceptado, resultado.error
    return resultado.pasos


class PruebasGramaticaFormal(unittest.TestCase):
    def test_tamano_de_la_gramatica(self):
        self.assertEqual(len(VARIABLES), 24)
        self.assertEqual(len(PRODUCCIONES), 51)
        self.assertEqual(len(TERMINALES), 35)
        self.assertEqual(VARIABLES[0], SIMBOLO_INICIAL)

    def test_es_ll1_sin_conflictos(self):
        _, conflictos = tabla_predictiva()
        self.assertEqual(conflictos, [])

    def test_sin_recursividad_izquierda_directa(self):
        for variable, derecha in PRODUCCIONES:
            self.assertFalse(derecha and derecha[0] == variable, variable)

    def test_todas_las_variables_son_alcanzables(self):
        self.assertEqual(variables_alcanzables(), set(VARIABLES))

    def test_todas_las_variables_son_productivas(self):
        self.assertEqual(variables_productivas(), set(VARIABLES))

    def test_terminales_coinciden_con_los_tokens(self):
        esperados = (
            {palabra for palabra, _ in PALABRAS_RESERVADAS}
            | {OPERADOR_ASIGNACION}
            | set(OPERADORES_ARITMETICOS)
            | set(OPERADORES_RELACIONALES)
            | set(SEPARADORES)
            | {"id", "num_entero", "num_decimal"}
        )
        self.assertEqual(set(TERMINALES), esperados)

    def test_primeros_del_analizador_coinciden_con_los_calculados(self):
        primeros = calcular_primeros()
        self.assertEqual(sintactico.PRIMERO_ELEMENTO, primeros["ELEMENTO"])
        self.assertEqual(sintactico.PRIMERO_INSTRUCCION, primeros["INSTRUCCION"])
        self.assertEqual(sintactico.PRIMERO_OPERACION, primeros["OPERACION"])

    def test_documento_tiene_las_mismas_producciones(self):
        texto = (RAIZ / "docs" / "gramatica.md").read_text(encoding="utf-8")
        encontradas = {}
        for linea in texto.splitlines():
            coincidencia = re.match(r"^\s*(\d+)\.\s+(\S+ → .+?)\s*$", linea)
            if coincidencia:
                encontradas[int(coincidencia.group(1))] = coincidencia.group(2)
        esperadas = {n: texto_produccion(n) for n in range(1, len(PRODUCCIONES) + 1)}
        self.assertEqual(encontradas, esperadas)


class PruebasCorrespondenciaAnalizador(unittest.TestCase):
    def comprobar_recorrido(self, pasos, tokens):
        """Reproducimos el recorrido con una pila LL(1).

        Cada producción registrada debe reemplazar a la variable que está en
        el tope de la pila y debe ser la que indica la tabla predictiva para
        el token actual. Cada token consumido debe coincidir con el terminal
        del tope. Al final la pila y la entrada deben quedar vacías.
        """
        tabla, _ = tabla_predictiva()
        pila = [FIN, SIMBOLO_INICIAL]
        consumidos = 0
        for paso in pasos:
            tope = pila.pop()
            if paso.produccion:
                variable, derecha = PRODUCCIONES[paso.produccion - 1]
                self.assertEqual(tope, variable)
                self.assertEqual(
                    tabla[(variable, terminal_de(paso.token))], paso.produccion
                )
                pila.extend(reversed(derecha))
            else:
                self.assertEqual(tope, paso.terminal)
                self.assertIs(paso.token, tokens[consumidos])
                consumidos += 1
        self.assertEqual(pila, [FIN])
        self.assertEqual(consumidos, len(tokens))

    def test_recorrido_es_derivacion_por_la_izquierda(self):
        for ruta in EJEMPLOS_VALIDOS:
            with self.subTest(ejemplo=ruta.name):
                tokens = analizar_codigo(ruta.read_text(encoding="utf-8"))
                resultado = analizar_sintaxis(tokens)
                self.assertTrue(resultado.aceptado, resultado.error)
                self.comprobar_recorrido(resultado.pasos, tokens)

    def test_ejemplos_usan_todas_las_producciones(self):
        usadas = set()
        for ruta in EJEMPLOS_VALIDOS:
            for paso in recorrido(ruta.read_text(encoding="utf-8")):
                usadas.add(paso.produccion)
        usadas.discard(0)
        self.assertEqual(usadas, set(range(1, len(PRODUCCIONES) + 1)))

    def test_derivacion_del_documento(self):
        # La derivación de docs/gramatica.md sección 8.
        numeros = [
            paso.produccion
            for paso in recorrido("ecosistema eden { x := 2 + 3 * y; }")
            if paso.produccion
        ]
        self.assertEqual(
            numeros,
            [1, 2, 7, 17, 22, 39, 43, 49, 50, 46, 40, 43, 49, 50, 44, 48, 46, 42, 3],
        )

    def test_cada_variable_tiene_su_funcion(self):
        analizador = sintactico.AnalizadorSintactico([])
        for variable in VARIABLES:
            nombre = "programa" if variable == "S" else variable.lower()
            self.assertTrue(callable(getattr(analizador, nombre, None)), variable)

    def test_formas_sentenciales_terminan_en_los_tokens(self):
        codigo = "ecosistema e { si (a < 1) { b := 2; } sino { observar c; } }"
        tokens = analizar_codigo(codigo)
        forma = [SIMBOLO_INICIAL]
        for paso in recorrido(codigo):
            if paso.produccion:
                indice = next(i for i, s in enumerate(forma) if es_variable(s))
                forma[indice:indice + 1] = PRODUCCIONES[paso.produccion - 1][1]
        self.assertEqual(forma, [terminal_de(token) for token in tokens])


if __name__ == "__main__":
    unittest.main()

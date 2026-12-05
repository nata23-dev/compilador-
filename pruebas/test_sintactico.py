"""Pruebas del analizador sintáctico con programas válidos e inválidos."""

import unittest

from genesis.analizador_lexico import analizar_codigo
from genesis.analizador_sintactico import (
    LIMITE_ANIDAMIENTO,
    AnalizadorSintactico,
    analizar_sintaxis,
)


def analizar(codigo):
    return analizar_sintaxis(analizar_codigo(codigo))


def en_ecosistema(cuerpo):
    return "ecosistema eden {\n" + cuerpo + "\n}"


def producciones(codigo):
    return [paso.produccion for paso in analizar(codigo).pasos if paso.produccion]


class PruebasProgramasValidos(unittest.TestCase):
    def aceptar(self, codigo):
        resultado = analizar(codigo)
        self.assertTrue(resultado.aceptado, resultado.error)
        return resultado

    def test_ecosistema_vacio(self):
        self.aceptar("ecosistema eden { }")

    def test_habitat_y_especie(self):
        self.aceptar(en_ecosistema(
            "habitat selva { temperatura := 28.5; alimento := 90; }"
            "especie lumina { poblacion := 40; }"
        ))

    def test_habitat_vacio(self):
        self.aceptar(en_ecosistema("habitat selva { }"))

    def test_declaraciones(self):
        self.aceptar(en_ecosistema("entero poblacion; decimal energia;"))

    def test_asignaciones(self):
        self.aceptar(en_ecosistema(
            "poblacion := 40; energia := 75.5; poblacion := poblacion + 10;"
            "energia := (energia + 5) / 2;"
        ))

    def test_decision_sin_sino(self):
        resultado = self.aceptar(en_ecosistema("si (x > 1) { observar x; }"))
        self.assertIn(25, [p.produccion for p in resultado.pasos])

    def test_decision_con_sino(self):
        resultado = self.aceptar(en_ecosistema(
            "si (energia >= 50) { reproducir lumina; } sino { observar lumina; }"
        ))
        self.assertIn(24, [p.produccion for p in resultado.pasos])

    def test_todos_los_operadores_relacionales(self):
        for operador in ("==", "!=", "<", ">", "<=", ">="):
            with self.subTest(operador=operador):
                self.aceptar(en_ecosistema(f"si (a {operador} 2) {{ }}"))

    def test_repeticion(self):
        self.aceptar(en_ecosistema(
            "mientras (poblacion < 200) { poblacion := poblacion + 10; }"
        ))

    def test_evolucion_original(self):
        self.aceptar(en_ecosistema(
            "evolucionar 8 ciclos { mutar lumina resistencia tasa 0.10;"
            " seleccionar lumina por resistencia; }"
        ))

    def test_operaciones_fuera_de_evolucion(self):
        self.aceptar(en_ecosistema("reproducir lumina; observar lumina;"))

    def test_bloques_anidados(self):
        self.aceptar(en_ecosistema(
            "evolucionar 2 ciclos { mientras (a < 3) { si (b > 1) {"
            " si (c == 2) { a := a + 1; } sino { mutar e p tasa 1; } } } }"
        ))

    def test_parentesis_anidados(self):
        self.aceptar(en_ecosistema("x := ((((1 + 2)) * (3 - y)) / 4.5);"))

    def test_condicion_con_expresiones(self):
        self.aceptar(en_ecosistema("si ((x + 1) * 2 >= y / 3 - 1) { }"))

    def test_precedencia_multiplicacion_dentro_de_termino(self):
        # En "a + b * c", el "*" se reconoce dentro del segundo TERMINO:
        # la producción 44 (*) se aplica después de la 40 (+).
        numeros = producciones(en_ecosistema("x := a + b * c;"))
        self.assertLess(numeros.index(40), numeros.index(44))
        # Y en "a * b + c" el "*" se cierra (46) antes de abrir la suma (40).
        numeros = producciones(en_ecosistema("x := a * b + c;"))
        self.assertLess(numeros.index(44), numeros.index(46))
        self.assertLess(numeros.index(46), numeros.index(40))

    def test_programa_largo_no_agota_la_pila(self):
        cuerpo = " ".join(f"x{n} := x{n} + 1 - 2 * 3;" for n in range(3000))
        self.aceptar(en_ecosistema(cuerpo))

    def test_cien_niveles_de_anidamiento(self):
        codigo = "si (a < 1) {" * LIMITE_ANIDAMIENTO + "}" * LIMITE_ANIDAMIENTO
        self.aceptar(en_ecosistema(codigo))

    def test_resultado_incluye_tokens_consumidos(self):
        resultado = self.aceptar("ecosistema eden { }")
        consumidos = [p.terminal for p in resultado.pasos if not p.produccion]
        self.assertEqual(consumidos, ["ecosistema", "id", "{", "}"])


class PruebasProgramasInvalidos(unittest.TestCase):
    def rechazar(self, codigo, fragmento, linea=None, columna=None):
        resultado = analizar(codigo)
        self.assertFalse(resultado.aceptado)
        self.assertIn(fragmento, resultado.error.mensaje)
        if linea is not None:
            self.assertEqual(
                (resultado.error.linea, resultado.error.columna), (linea, columna)
            )
        return resultado.error

    def test_archivo_vacio(self):
        self.rechazar("", "'ecosistema' al inicio", 1, 1)

    def test_falta_punto_y_coma_al_final_de_linea(self):
        # El error se señala justo después del 40, donde falta el ';'.
        self.rechazar(en_ecosistema("x := 40\nobservar x;"), "';' al final", 2, 8)

    def test_falta_punto_y_coma_misma_linea(self):
        error = self.rechazar("ecosistema e { x := 1 }", "';'", 1, 23)
        self.assertEqual(error.encontrado, "}")

    def test_falta_llave_de_cierre(self):
        self.rechazar("ecosistema e { observar x;", "final del archivo")

    def test_falta_llave_de_apertura(self):
        self.rechazar("ecosistema e observar x; }", "'{' para abrir el ecosistema")

    def test_falta_parentesis_de_cierre(self):
        self.rechazar(en_ecosistema("x := (1 + 2;"), "')' para cerrar el paréntesis")

    def test_falta_parentesis_en_condicion(self):
        self.rechazar(en_ecosistema("si x > 1 { }"), "'(' después de 'si'")

    def test_operadores_seguidos(self):
        self.rechazar(en_ecosistema("x := 1 + * 2;"), "Se esperaba un número")

    def test_operador_unario_no_permitido(self):
        self.rechazar(en_ecosistema("x := -5;"), "Se esperaba un número")

    def test_declaracion_incompleta(self):
        self.rechazar(en_ecosistema("entero ;"), "identificador después del tipo")

    def test_asignacion_sin_expresion(self):
        self.rechazar(en_ecosistema("x := ;"), "Se esperaba un número")

    def test_asignacion_sin_operador(self):
        self.rechazar(en_ecosistema("x 5;"), "':='")

    def test_condicion_sin_operador_relacional(self):
        self.rechazar(en_ecosistema("si (x) { }"), "operador relacional")

    def test_condicion_incompleta(self):
        self.rechazar(en_ecosistema("mientras (x < ) { }"), "Se esperaba un número")

    def test_dos_comparaciones_no_permitidas(self):
        self.rechazar(en_ecosistema("si (a < b < c) { }"), "')' para cerrar la condición")

    def test_bloque_mal_cerrado(self):
        self.rechazar(en_ecosistema("si (a < 1) { observar a;"), "'}'")

    def test_palabra_reservada_como_identificador(self):
        self.rechazar(en_ecosistema("entero ciclos;"), "la palabra reservada 'ciclos'")

    def test_declaracion_dentro_de_bloque(self):
        self.rechazar(en_ecosistema("mientras (a < 1) { decimal b; }"), "declaraciones")

    def test_especie_dentro_de_bloque(self):
        self.rechazar(en_ecosistema("si (a < 1) { especie x { } }"), "especies")

    def test_sino_sin_si(self):
        self.rechazar(en_ecosistema("sino { }"), "'sino' solo puede")

    def test_instruccion_dentro_de_habitat(self):
        self.rechazar(en_ecosistema("habitat h { observar x; }"), "solo se permiten")

    def test_tokens_sobrantes(self):
        self.rechazar("ecosistema e { } observar x;", "después de la llave", 1, 18)

    def test_segundo_ecosistema(self):
        self.rechazar("ecosistema a { } ecosistema b { }", "después de la llave")

    def test_ciclos_con_decimal(self):
        self.rechazar(en_ecosistema("evolucionar 2.5 ciclos { }"), "número entero")

    def test_mutar_incompleto(self):
        self.rechazar(en_ecosistema("mutar lumina tasa 0.1;"), "propiedad que muta")

    def test_final_inesperado_dentro_de_expresion(self):
        error = self.rechazar("ecosistema e { x := 1 +", "final del archivo")
        self.assertEqual(error.encontrado, "$")

    def test_limite_de_anidamiento(self):
        nivel = LIMITE_ANIDAMIENTO + 1
        self.rechazar(en_ecosistema("x := " + "(" * nivel + "1" + ")" * nivel + ";"),
                      "límite")

    def test_anidamiento_extremo_no_rompe_el_programa(self):
        codigo = en_ecosistema("mientras (a < 1) {" * 5000)
        self.rechazar(codigo, "límite")

    def test_tokens_con_error_lexico_no_se_analizan(self):
        with self.assertRaises(ValueError):
            AnalizadorSintactico(analizar_codigo("ecosistema @ { }"))

    def test_mensaje_completo(self):
        error = analizar("ecosistema e { x := 1 }").error
        self.assertEqual(
            str(error),
            "Error sintáctico en la línea 1, columna 23: Se esperaba ';' al final "
            "de la asignación, pero se encontró '}'.",
        )


if __name__ == "__main__":
    unittest.main()

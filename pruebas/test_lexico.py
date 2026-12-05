"""Pruebas del analizador léxico."""

import unittest

from genesis.analizador_lexico import analizar_codigo, errores_lexicos, tokenizar
from genesis.lenguaje import PALABRAS_RESERVADAS


def pares(codigo):
    return [(token.lexema, token.clasificacion) for token in analizar_codigo(codigo)]


class PruebasAnalizadorLexico(unittest.TestCase):
    def test_dieciseis_palabras_reservadas(self):
        self.assertEqual(len(PALABRAS_RESERVADAS), 16)
        for palabra, _ in PALABRAS_RESERVADAS:
            with self.subTest(palabra=palabra):
                self.assertEqual(pares(palabra), [(palabra, "PALABRA_RESERVADA")])

    def test_reservadas_distinguen_mayusculas(self):
        self.assertEqual(pares("Si"), [("Si", "IDENTIFICADOR")])

    def test_palabra_que_contiene_reservada_es_identificador(self):
        self.assertEqual(pares("sinopsis"), [("sinopsis", "IDENTIFICADOR")])
        self.assertEqual(pares("enteros"), [("enteros", "IDENTIFICADOR")])

    def test_identificadores_y_numeros(self):
        self.assertEqual(
            pares("lumina 40 75.5"),
            [("lumina", "IDENTIFICADOR"), ("40", "ENTERO"), ("75.5", "DECIMAL")],
        )

    def test_operadores_aritmeticos(self):
        self.assertEqual(
            [clase for _, clase in pares("+ - * /")],
            ["OPERADOR_ARITMETICO"] * 4,
        )

    def test_operadores_relacionales(self):
        lexemas = ["==", "!=", "<", ">", "<=", ">="]
        resultado = pares(" ".join(lexemas))
        self.assertEqual([lexema for lexema, _ in resultado], lexemas)
        self.assertTrue(all(clase == "OPERADOR_RELACIONAL" for _, clase in resultado))

    def test_operadores_dobles_antes_que_simples(self):
        # Sin espacios: ">=" debe salir como un solo token, no ">" y "=".
        self.assertEqual(
            pares("a>=b<=c==d!=e:=f"),
            [
                ("a", "IDENTIFICADOR"), (">=", "OPERADOR_RELACIONAL"),
                ("b", "IDENTIFICADOR"), ("<=", "OPERADOR_RELACIONAL"),
                ("c", "IDENTIFICADOR"), ("==", "OPERADOR_RELACIONAL"),
                ("d", "IDENTIFICADOR"), ("!=", "OPERADOR_RELACIONAL"),
                ("e", "IDENTIFICADOR"), (":=", "OPERADOR_ASIGNACION"),
                ("f", "IDENTIFICADOR"),
            ],
        )

    def test_menor_seguido_de_otro_simbolo(self):
        self.assertEqual(
            pares("x<(y)"),
            [
                ("x", "IDENTIFICADOR"), ("<", "OPERADOR_RELACIONAL"),
                ("(", "SEPARADOR"), ("y", "IDENTIFICADOR"), (")", "SEPARADOR"),
            ],
        )

    def test_separadores(self):
        self.assertEqual(
            pares("{ } ( ) ;"),
            [(simbolo, "SEPARADOR") for simbolo in "{}();"],
        )

    def test_coma_ya_no_pertenece_al_lenguaje(self):
        self.assertEqual(pares(","), [(",", "TOKEN_DESCONOCIDO")])

    def test_simbolos_sueltos_desconocidos(self):
        for simbolo in ("=", "!", ":", "@", "&", "."):
            with self.subTest(simbolo=simbolo):
                self.assertEqual(pares(simbolo), [(simbolo, "TOKEN_DESCONOCIDO")])

    def test_resta_sin_espacios(self):
        self.assertEqual(
            pares("x-5"),
            [("x", "IDENTIFICADOR"), ("-", "OPERADOR_ARITMETICO"), ("5", "ENTERO")],
        )

    def test_identificador_con_acento_es_un_solo_token_invalido(self):
        self.assertEqual(pares("población"), [("población", "IDENTIFICADOR_INVALIDO")])

    def test_identificador_con_guion_bajo_inicial(self):
        self.assertEqual(pares("_x"), [("_x", "IDENTIFICADOR_INVALIDO")])

    def test_numeros_invalidos_completos(self):
        self.assertEqual(
            pares("1.2.3 5. .5 8ciclos"),
            [
                ("1.2.3", "NUMERO_INVALIDO"), ("5.", "NUMERO_INVALIDO"),
                (".5", "NUMERO_INVALIDO"), ("8ciclos", "NUMERO_INVALIDO"),
            ],
        )

    def test_posiciones_con_espacios_tabulaciones_y_saltos(self):
        tokens = analizar_codigo("si\n\t x := 1;\r\n  observar y;")
        posiciones = [(t.lexema, t.linea, t.columna) for t in tokens]
        self.assertEqual(
            posiciones,
            [
                ("si", 1, 1), ("x", 2, 3), (":=", 2, 5), ("1", 2, 8), (";", 2, 9),
                ("observar", 3, 3), ("y", 3, 12), (";", 3, 13),
            ],
        )

    def test_retorno_de_carro_solo_cuenta_como_salto(self):
        tokens = analizar_codigo("a\rb")
        self.assertEqual([(t.lexema, t.linea) for t in tokens], [("a", 1), ("b", 2)])

    def test_codigo_vacio_y_solo_espacios(self):
        self.assertEqual(analizar_codigo(""), [])
        self.assertEqual(analizar_codigo("  \t\n\r\n "), [])

    def test_tokenizar_deja_candidatos_sin_validar(self):
        clases = [token.clasificacion for token in tokenizar("abc 12")]
        self.assertEqual(clases, ["IDENTIFICADOR_CANDIDATO", "NUMERO_CANDIDATO"])

    def test_errores_lexicos_con_descripcion(self):
        errores = errores_lexicos(analizar_codigo("_x 1.2.3 @ lumina"))
        self.assertEqual([e.token.lexema for e in errores], ["_x", "1.2.3", "@"])
        self.assertIn("Identificador inválido", errores[0].descripcion)
        self.assertIn("más de un punto", errores[1].descripcion)
        self.assertIn("desconocido", errores[2].descripcion)
        self.assertIn("línea 1, columna 1", str(errores[0]))

    def test_programa_valido_no_tiene_errores_lexicos(self):
        codigo = "ecosistema eden { si (x >= 50) { reproducir x; } sino { } }"
        self.assertEqual(errores_lexicos(analizar_codigo(codigo)), [])


if __name__ == "__main__":
    unittest.main()

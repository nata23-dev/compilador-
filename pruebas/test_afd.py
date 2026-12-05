"""Pruebas de los autómatas finitos deterministas."""

import unittest

from genesis import afd_identificadores as afd_id
from genesis import afd_numeros as afd_num


class PruebasAfdIdentificadores(unittest.TestCase):
    def test_acepta_identificador_de_una_letra(self):
        self.assertTrue(afd_id.acepta_identificador("x"))

    def test_acepta_letras_digitos_y_guion_bajo(self):
        for cadena in ("lumina", "Especie2", "tasa_de_cambio", "a_1_b"):
            with self.subTest(cadena=cadena):
                self.assertTrue(afd_id.acepta_identificador(cadena))

    def test_rechaza_cadena_vacia(self):
        # q0 no es estado final, así que la cadena vacía no es identificador.
        self.assertFalse(afd_id.acepta_identificador(""))
        self.assertEqual(afd_id.estado_final(""), afd_id.Q0)

    def test_rechaza_inicio_con_digito_o_guion_bajo(self):
        for cadena in ("1abc", "_x", "9"):
            with self.subTest(cadena=cadena):
                self.assertFalse(afd_id.acepta_identificador(cadena))

    def test_rechaza_acentos_y_enie(self):
        for cadena in ("energía", "año", "ñu"):
            with self.subTest(cadena=cadena):
                self.assertFalse(afd_id.acepta_identificador(cadena))

    def test_estado_de_rechazo_es_absorbente(self):
        # Una vez en qE ningún carácter nos saca de ahí.
        for categoria in range(len(afd_id.CATEGORIAS)):
            self.assertEqual(afd_id.TRANSICIONES[afd_id.QE][categoria], afd_id.QE)
        self.assertEqual(afd_id.estado_final("a@bc"), afd_id.QE)

    def test_tabla_completa(self):
        # Cada estado tiene una transición por cada categoría.
        for estado in afd_id.ESTADOS:
            self.assertEqual(len(afd_id.TRANSICIONES[estado]), len(afd_id.CATEGORIAS))

    def test_motivos_de_rechazo(self):
        self.assertIn("comenzar con una letra", afd_id.motivo_identificador_invalido("_a"))
        self.assertIn("no permitidos", afd_id.motivo_identificador_invalido("aé"))
        self.assertIn("vacío", afd_id.motivo_identificador_invalido(""))


class PruebasAfdNumeros(unittest.TestCase):
    def test_enteros(self):
        for cadena in ("0", "7", "40", "000123"):
            with self.subTest(cadena=cadena):
                self.assertEqual(afd_num.clasificar_numero(cadena), "ENTERO")
                self.assertEqual(afd_num.estado_final(cadena), afd_num.Q1)

    def test_decimales(self):
        for cadena in ("0.10", "75.5", "3.14159"):
            with self.subTest(cadena=cadena):
                self.assertEqual(afd_num.clasificar_numero(cadena), "DECIMAL")
                self.assertEqual(afd_num.estado_final(cadena), afd_num.Q3)

    def test_punto_sin_digitos_despues(self):
        self.assertEqual(afd_num.clasificar_numero("5."), "NUMERO_INVALIDO")
        self.assertEqual(afd_num.estado_final("5."), afd_num.Q2)

    def test_punto_sin_digitos_antes(self):
        self.assertEqual(afd_num.clasificar_numero(".5"), "NUMERO_INVALIDO")

    def test_varios_puntos(self):
        self.assertEqual(afd_num.clasificar_numero("1.2.3"), "NUMERO_INVALIDO")

    def test_letras_pegadas(self):
        self.assertEqual(afd_num.clasificar_numero("8ciclos"), "NUMERO_INVALIDO")

    def test_cadena_vacia(self):
        self.assertEqual(afd_num.clasificar_numero(""), "NUMERO_INVALIDO")

    def test_estados_finales(self):
        self.assertEqual(set(afd_num.ESTADOS_FINALES), {afd_num.Q1, afd_num.Q3})

    def test_motivos_de_rechazo(self):
        casos = {
            ".5": "antes del punto",
            "5.": "después del punto",
            "1.2.3": "más de un punto",
            "8ciclos": "no permitidos",
        }
        for cadena, motivo in casos.items():
            with self.subTest(cadena=cadena):
                self.assertIn(motivo, afd_num.motivo_numero_invalido(cadena))


if __name__ == "__main__":
    unittest.main()

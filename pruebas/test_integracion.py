"""Pruebas del proceso completo: léxico → tabla HASH → sintáctico."""

from pathlib import Path
import tempfile
import unittest
from unittest import mock

from genesis import compilador
from genesis.compilador import compilar
from genesis.lenguaje import CLASIFICACIONES_INVALIDAS, PALABRAS_RESERVADAS
from genesis.tabla_simbolos import buscar_simbolo, leer_tabla

RAIZ = Path(__file__).resolve().parent.parent
VALIDOS = sorted((RAIZ / "ejemplos" / "validos").glob("*.gen"))
INVALIDOS = sorted((RAIZ / "ejemplos" / "invalidos").glob("*.gen"))


class PruebasIntegracion(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "tabla"

    def compilar_archivo(self, ruta):
        return compilar(ruta.read_text(encoding="utf-8"), self.ruta)

    def test_hay_ejemplos_de_cada_tipo(self):
        self.assertGreaterEqual(len(VALIDOS), 10)
        nombres = {ruta.name.split("_")[0] for ruta in INVALIDOS}
        self.assertEqual(nombres, {"lexico", "sintactico"})

    def test_ejemplos_validos_se_aceptan(self):
        for ruta in VALIDOS:
            with self.subTest(ejemplo=ruta.name):
                resultado = self.compilar_archivo(ruta)
                self.assertTrue(resultado.aceptado)
                self.assertEqual(resultado.avisos, [])

    def test_ejemplos_lexicos_se_rechazan_sin_analisis_sintactico(self):
        for ruta in INVALIDOS:
            if ruta.name.startswith("lexico"):
                with self.subTest(ejemplo=ruta.name):
                    resultado = self.compilar_archivo(ruta)
                    self.assertFalse(resultado.aceptado)
                    self.assertTrue(resultado.errores_lexicos)
                    self.assertIsNone(resultado.sintaxis)
                    self.assertTrue(resultado.tabla_correcta)

    def test_ejemplos_sintacticos_se_rechazan(self):
        for ruta in INVALIDOS:
            if ruta.name.startswith("sintactico"):
                with self.subTest(ejemplo=ruta.name):
                    resultado = self.compilar_archivo(ruta)
                    self.assertFalse(resultado.aceptado)
                    self.assertTrue(resultado.lexico_correcto)
                    self.assertIsNotNone(resultado.sintaxis.error)

    def test_simbolos_de_la_tabla_corresponden_a_los_tokens(self):
        resultado = self.compilar_archivo(RAIZ / "ejemplos/validos/10_demostracion.gen")
        validos = {
            (t.lexema, t.clasificacion)
            for t in resultado.tokens
            if t.clasificacion not in CLASIFICACIONES_INVALIDAS
        }
        en_tabla = {(r.lexema, r.tipo) for r in leer_tabla(self.ruta) if r.ocupado}
        # La tabla tiene exactamente los tokens válidos del programa más las
        # palabras reservadas precargadas.
        reservadas = {(p, "PALABRA_RESERVADA") for p, _ in PALABRAS_RESERVADAS}
        self.assertEqual(en_tabla, validos | reservadas)
        for lexema, tipo in validos:
            self.assertTrue(buscar_simbolo(lexema, tipo, self.ruta).encontrado)

    def test_primera_aparicion_guardada(self):
        compilar("ecosistema eden {\n  x := 1;\n  x := x;\n}", self.ruta)
        registro = next(r for r in leer_tabla(self.ruta) if r.lexema == "x")
        self.assertEqual((registro.linea, registro.columna), (2, 3))

    def test_compilaciones_consecutivas_reemplazan_la_tabla(self):
        compilar("ecosistema primero { }", self.ruta)
        compilar("ecosistema segundo { }", self.ruta)
        lexemas = {r.lexema for r in leer_tabla(self.ruta) if r.ocupado}
        self.assertIn("segundo", lexemas)
        self.assertNotIn("primero", lexemas)

    def test_error_de_almacenamiento_rechaza_el_programa(self):
        with mock.patch.object(
            compilador, "construir_tabla", side_effect=OSError("sin permiso")
        ):
            resultado = compilar("ecosistema eden { }", self.ruta)
        self.assertTrue(resultado.sintaxis_correcta)
        self.assertEqual(resultado.error_tabla, "sin permiso")
        self.assertFalse(resultado.aceptado)

    def test_simbolo_no_almacenado_rechaza_el_programa(self):
        resultado = compilar(f"ecosistema {'a' * 300} {{ }}", self.ruta)
        self.assertTrue(resultado.sintaxis_correcta)
        self.assertFalse(resultado.tabla_correcta)
        self.assertFalse(resultado.aceptado)

    def test_demostracion_crece_y_tiene_colisiones(self):
        resultado = self.compilar_archivo(RAIZ / "ejemplos/validos/10_demostracion.gen")
        registros = [r for r in leer_tabla(self.ruta) if r.ocupado]
        self.assertEqual(resultado.reporte_tabla.ocupados, len(registros))
        self.assertTrue(any(r.colisiones for r in registros))


if __name__ == "__main__":
    unittest.main()

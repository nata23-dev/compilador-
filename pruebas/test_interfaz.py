"""Pruebas de la interfaz gráfica con una ventana real de Tkinter.

Si el equipo no tiene pantalla (por ejemplo, un servidor sin entorno
gráfico), estas pruebas se omiten y unittest lo indica.
"""

from pathlib import Path
import re
import tempfile
import tkinter as tk
import unittest
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
DEMOSTRACION = RAIZ / "ejemplos" / "validos" / "10_demostracion.gen"

try:
    _raiz = tk.Tk()
    _raiz.destroy()
    HAY_PANTALLA = True
except tk.TclError:
    HAY_PANTALLA = False

if HAY_PANTALLA:
    from genesis.interfaz import GenesisApp
    from genesis.tabla_simbolos import consultar_renglon


@unittest.skipUnless(HAY_PANTALLA, "No hay pantalla disponible para Tkinter.")
class PruebasInterfaz(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.carpeta = Path(carpeta.name)
        self.app = GenesisApp(self.carpeta / "tabla")
        self.addCleanup(self._cerrar)
        self.app.update()

    def _cerrar(self):
        try:
            self.app.destroy()
        except tk.TclError:
            pass

    def escribir(self, codigo):
        self.app.editor.delete("1.0", "end")
        self.app.editor.insert("1.0", codigo)
        self.app.update()

    def filas(self, tabla):
        return [tabla.item(fila, "values") for fila in tabla.get_children()]

    def test_inicio_con_palabras_reservadas(self):
        self.assertEqual(len(self.app.tabla_simbolos.get_children()), 16)
        self.assertIn("Capacidad 53", self.app.etiqueta_metricas.cget("text"))

    def test_abrir_archivo(self):
        self.app.abrir(str(DEMOSTRACION))
        self.assertEqual(
            self.app.editor.get("1.0", "end-1c"),
            DEMOSTRACION.read_text(encoding="utf-8"),
        )
        self.assertFalse(self.app.hay_cambios)
        self.assertEqual(self.app.etiqueta_archivo.cget("text"), DEMOSTRACION.name)

    def test_editar_marca_cambios(self):
        self.app.editor.insert("1.0", "ecosistema")
        self.app.update()
        self.assertTrue(self.app.hay_cambios)
        self.assertEqual(self.app.etiqueta_cambios.cget("text"), "●")

    def test_guardar(self):
        destino = self.carpeta / "programa.gen"
        self.app.ruta_actual = destino
        self.escribir("ecosistema eden { }")
        self.assertTrue(self.app.guardar())
        self.assertEqual(destino.read_text(encoding="utf-8"), "ecosistema eden { }")
        self.assertFalse(self.app.hay_cambios)

    def test_compilar_con_boton(self):
        self.app.abrir(str(DEMOSTRACION))
        self.app.boton_compilar.invoke()
        self.assertTrue(self.filas(self.app.tabla_tokens))
        self.assertIn("aceptado", self.app.estado.cget("text"))
        ultima = self.filas(self.app.tabla_producciones)[-1]
        self.assertEqual(ultima[1], "RESULTADO")
        self.assertIn("aceptado", ultima[2])

    def test_compilar_con_f5(self):
        self.escribir("ecosistema eden { observar eden; }")
        self.app.editor.focus_force()
        self.app.editor.event_generate("<F5>")
        self.app.update()
        self.assertEqual(len(self.filas(self.app.tabla_tokens)), 7)
        self.assertIn("aceptado", self.app.estado.cget("text"))

    def test_vista_de_errores_lexicos(self):
        self.escribir("ecosistema eden { x := 1.2.3; }")
        self.app.compilar()
        filas = self.filas(self.app.tabla_errores)
        self.assertEqual(filas[0][0], "LÉXICO")
        self.assertEqual(filas[1][0], "SINTÁCTICO")
        self.assertIn("errores léxicos", self.app.estado.cget("text"))
        self.assertEqual(self.filas(self.app.tabla_producciones), [])
        self.assertIn(
            "corrige los errores léxicos",
            self.app.avisos_vacios["producciones"].cget("text"),
        )
        self.assertIn("no realizado", self.app.indicadores["sintactico"].cget("text"))

    def test_vista_de_error_sintactico(self):
        self.escribir("ecosistema eden {\n    x := 40\n}")
        self.app.compilar()
        filas = self.filas(self.app.tabla_errores)
        self.assertEqual(len(filas), 1)
        self.assertEqual([str(v) for v in filas[0][:3]], ["SINTÁCTICO", "2", "12"])
        self.assertIn("error sintáctico", self.app.estado.cget("text"))
        ultima = self.filas(self.app.tabla_producciones)[-1]
        self.assertIn("rechazado", ultima[2])

    def test_producciones_mostradas_son_las_del_analizador(self):
        self.escribir("ecosistema eden { }")
        resultado = self.app.compilar()
        filas = self.filas(self.app.tabla_producciones)[:-1]
        self.assertEqual(len(filas), len(resultado.sintaxis.pasos))
        self.assertEqual(filas[0][1], "S")
        self.assertIn("1.  S → ecosistema id { CUERPO }", filas[0][2])
        self.assertIn("se reconoce el terminal  ecosistema", filas[1][2])

    def test_tabla_de_simbolos_y_colisiones(self):
        self.app.abrir(str(RAIZ / "ejemplos/validos/11_colisiones_hash.gen"))
        self.app.compilar()
        filas = self.filas(self.app.tabla_simbolos)
        con_colision = [f for f in filas if int(f[4]) > 0]
        self.assertTrue(con_colision)
        # Cada fila mostrada corresponde al registro físico de su renglón.
        for fila in filas:
            registro = consultar_renglon(int(fila[0]), self.app.ruta_tabla)
            self.assertEqual(str(fila[1]), registro.lexema)
            self.assertEqual(int(fila[4]), registro.colisiones)

    def test_mostrar_renglones_vacios(self):
        self.app.mostrar_vacios.set(True)
        self.app._mostrar_tabla()
        self.assertEqual(len(self.app.tabla_simbolos.get_children()), 53)

    def test_consulta_directa_de_renglon(self):
        self.app.compilar()
        ocupado = self.app.tabla_simbolos.get_children()[0]
        self.app.entrada_renglon.insert(0, ocupado)
        self.app._consultar_renglon()
        texto = self.app.detalle_consulta.cget("text")
        inicio = (int(ocupado) - 1) * 300
        self.assertIn(f"seek({inicio})", texto)
        self.assertIn("Contiene", texto)
        self.assertEqual(self.app.tabla_simbolos.selection(), (ocupado,))

    def test_consulta_de_renglon_vacio_y_fuera_de_rango(self):
        vacio = next(r.renglon for r in self.app.registros_tabla if not r.ocupado)
        for texto, esperado in ((str(vacio), "vacío"), ("999", "no existe"),
                                ("abc", "válido"), ("0", "mayor o igual")):
            self.app.entrada_renglon.delete(0, "end")
            self.app.entrada_renglon.insert(0, texto)
            self.app._consultar_renglon()
            self.assertIn(esperado, self.app.detalle_consulta.cget("text"))

    def test_buscar_token_con_hash(self):
        self.app.entrada_token.insert(0, "mientras")
        self.app._buscar_token()
        texto = self.app.detalle_consulta.cget("text")
        self.assertIn("h1 = renglón", texto)
        self.assertIn("Encontrado", texto)
        self.app.entrada_token.delete(0, "end")
        self.app.entrada_token.insert(0, "inexistente")
        self.app._buscar_token()
        self.assertIn("No está", self.app.detalle_consulta.cget("text"))
        self.app.entrada_token.delete(0, "end")
        self.app.entrada_token.insert(0, "a b")
        self.app._buscar_token()
        self.assertIn("un solo token", self.app.detalle_consulta.cget("text"))

    def test_compilaciones_consecutivas_limpian_resultados(self):
        self.escribir("ecosistema eden { x := @; }")
        self.app.compilar()
        self.assertTrue(self.filas(self.app.tabla_errores))
        self.escribir("ecosistema eden { }")
        self.app.compilar()
        self.assertEqual(self.filas(self.app.tabla_errores), [])
        self.assertEqual(len(self.filas(self.app.tabla_tokens)), 4)
        # Confirmamos el descarte para probar la apertura tras haber editado.
        with mock.patch("genesis.interfaz.messagebox.askyesno", return_value=True):
            self.app.abrir(str(DEMOSTRACION))
        self.app.compilar()
        self.assertIn("aceptado", self.app.estado.cget("text"))

    def test_resaltado_de_reservadas_y_operadores(self):
        self.escribir("si (x >= 1) { y := 2; }")
        self.app._iniciar_resaltado(self.app._version_resaltado)
        self.assertEqual(self.app.editor.tag_ranges("control")[0].string, "1.0")
        operadores = [str(i) for i in self.app.editor.tag_ranges("operador")]
        self.assertEqual(operadores, ["1.6", "1.8", "1.16", "1.18"])

    def test_redimensionar(self):
        for geometria in ("1120x640", "1366x768", "1600x900"):
            self.app.geometry(geometria)
            self.app.update()
            self.assertGreater(self.app.panel_simbolos.winfo_width(), 500)
            self.assertGreater(self.app.panel_editor.winfo_width(), 400)

    def test_cerrar_sin_cambios(self):
        self.app.salir()
        with self.assertRaises(tk.TclError):
            self.app.winfo_exists()

    def test_cerrar_con_cambios_pide_confirmacion(self):
        self.escribir("ecosistema")
        with mock.patch("genesis.interfaz.messagebox.askyesno", return_value=False) as pregunta:
            self.app.salir()
        pregunta.assert_called_once()
        self.assertTrue(self.app.winfo_exists())

    def test_todos_los_colores_del_tema_se_usan(self):
        codigo = (RAIZ / "genesis" / "interfaz.py").read_text(encoding="utf-8")
        for color in GenesisApp.COLOR:
            usos = len(re.findall(rf'"{color}"', codigo))
            self.assertGreater(usos, 1, f"El color {color} no se usa.")


if __name__ == "__main__":
    unittest.main()

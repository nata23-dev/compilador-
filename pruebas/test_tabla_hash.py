"""Pruebas de la función HASH, las colisiones y el archivo de acceso aleatorio."""

import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from genesis.analizador_lexico import analizar_codigo
from genesis.lenguaje import PALABRAS_RESERVADAS
from genesis import tabla_simbolos as ts
from genesis.tabla_simbolos import (
    CAPACIDAD_INICIAL,
    ErrorTablaSimbolos,
    TablaHash,
    TablaLlena,
    buscar_simbolo,
    construir_tabla,
    consultar_renglon,
    hash_primario,
    hash_secundario,
    leer_tabla,
    resumir,
    secuencia_sondeo,
)

RAIZ = Path(__file__).resolve().parent.parent

# En M = 53 estos cinco lexemas tienen el mismo renglón inicial (15).
COLISIONAN_EN_53 = ("lobo", "sapo", "salamandra", "energia", "peso")


class ConCarpetaTemporal(unittest.TestCase):
    def setUp(self):
        # La carpeta se borra al final, después de cerrar los archivos abiertos.
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.carpeta = Path(carpeta.name)
        self.ruta = self.carpeta / "tabla"

    def nueva_tabla(self, capacidad=53, crecer=True):
        tabla = TablaHash.crear(self.carpeta / "t.dat", capacidad, crecer)
        self.addCleanup(tabla.cerrar)
        return tabla


class PruebasFuncionHash(unittest.TestCase):
    def test_resultado_en_rango(self):
        for lexema in ("a", "lumina", ":=", "75.5", "x" * 200):
            for capacidad in (53, 107, 223):
                self.assertTrue(1 <= hash_primario(lexema, capacidad) <= capacidad)
                self.assertTrue(1 <= hash_secundario(lexema, capacidad) < capacidad)

    def test_formula_polinomial(self):
        # h = (31·h + c) mod M para "ab" con M = 53: (31·97 + 98) mod 53 = 10.
        self.assertEqual(hash_primario("ab", 53), (31 * 97 + 98) % 53 + 1)

    def test_determinista_entre_ejecuciones(self):
        # Ejecutamos otro proceso con otra semilla de hash() de Python y el
        # resultado de nuestra función debe ser el mismo.
        codigo = (
            "from genesis.tabla_simbolos import hash_primario as h;"
            "print(h('lumina', 53), h('energia', 107))"
        )
        salidas = set()
        for semilla in ("1", "999"):
            entorno = dict(os.environ, PYTHONHASHSEED=semilla)
            salida = subprocess.run(
                [sys.executable, "-c", codigo], capture_output=True, text=True,
                env=entorno, cwd=Path(__file__).resolve().parent.parent, check=True,
            ).stdout.strip()
            salidas.add(salida)
        self.assertEqual(salidas, {f"{hash_primario('lumina', 53)} "
                                   f"{hash_primario('energia', 107)}"})

    def test_sondeo_recorre_todos_los_renglones(self):
        for lexema in ("lumina", "lobo", "+", "0.65"):
            with self.subTest(lexema=lexema):
                renglones = list(secuencia_sondeo(lexema, 53))
                self.assertEqual(sorted(renglones), list(range(1, 54)))

    def test_anagramas_se_distinguen_y_la_suma_no(self):
        anagramas = ("amor", "roma", "mora", "ramo")
        suma = {sum(p.encode()) % 107 for p in anagramas}
        polinomial = {hash_primario(p, 107) for p in anagramas}
        self.assertEqual(len(suma), 1)
        self.assertEqual(len(polinomial), 4)

    def test_capacidad_debe_ser_prima_y_distinta_de_31(self):
        with tempfile.TemporaryDirectory() as carpeta:
            for capacidad in (50, 31):
                with self.assertRaises(ValueError):
                    TablaHash.crear(Path(carpeta) / "x", capacidad)

    def test_siguiente_primo(self):
        self.assertEqual(ts.siguiente_primo(107), 107)
        self.assertEqual(ts.siguiente_primo(108), 109)
        self.assertFalse(ts.es_primo(1))


class PruebasInsercionYColisiones(ConCarpetaTemporal):
    def test_insercion_sin_colision(self):
        tabla = self.nueva_tabla()
        resultado = tabla.insertar("lumina", "IDENTIFICADOR", 3, 5)
        self.assertEqual(resultado.estado, "insertado")
        self.assertEqual(resultado.renglon, hash_primario("lumina", 53))
        self.assertEqual(resultado.colisiones, 0)

    def test_colision_real_resuelta_con_doble_hashing(self):
        tabla = self.nueva_tabla()
        self.assertEqual(hash_primario("lobo", 53), hash_primario("sapo", 53))
        tabla.insertar("lobo", "IDENTIFICADOR")
        resultado = tabla.insertar("sapo", "IDENTIFICADOR")
        esperado = (hash_primario("sapo", 53) - 1 + hash_secundario("sapo", 53)) % 53 + 1
        self.assertEqual(resultado.estado, "colision")
        self.assertEqual(resultado.colisiones, 1)
        self.assertEqual(resultado.renglon, esperado)

    def test_colisiones_multiples(self):
        tabla = self.nueva_tabla()
        resultados = [tabla.insertar(l, "IDENTIFICADOR") for l in COLISIONAN_EN_53]
        self.assertEqual(len({r.hash_inicial for r in resultados}), 1)
        self.assertEqual(len({r.renglon for r in resultados}), 5)
        self.assertTrue(all(r.colisiones >= 1 for r in resultados[1:]))
        # Todos se pueden volver a encontrar.
        for lexema, resultado in zip(COLISIONAN_EN_53, resultados):
            busqueda = tabla.buscar(lexema, "IDENTIFICADOR")
            self.assertTrue(busqueda.encontrado)
            self.assertEqual(busqueda.renglon, resultado.renglon)
            self.assertEqual(len(busqueda.sondeos) - 1, resultado.colisiones)

    def test_duplicado_no_se_inserta(self):
        tabla = self.nueva_tabla()
        primero = tabla.insertar("x", "IDENTIFICADOR", 1, 1)
        segundo = tabla.insertar("x", "IDENTIFICADOR", 9, 9)
        self.assertEqual(segundo.estado, "duplicado")
        self.assertEqual(segundo.renglon, primero.renglon)
        self.assertEqual(tabla.ocupados, 1)
        # Se conserva la posición de la primera aparición.
        self.assertEqual(tabla.leer(primero.renglon).linea, 1)

    def test_mismo_lexema_con_otro_tipo_es_otro_simbolo(self):
        tabla = self.nueva_tabla()
        tabla.insertar("x", "IDENTIFICADOR")
        resultado = tabla.insertar("x", "OTRO")
        self.assertEqual(resultado.estado, "colision")
        self.assertEqual(tabla.ocupados, 2)

    def test_busqueda_de_simbolo_ausente_termina_en_vacio(self):
        tabla = self.nueva_tabla()
        busqueda = tabla.buscar("nada", "IDENTIFICADOR")
        self.assertFalse(busqueda.encontrado)
        self.assertEqual(busqueda.sondeos, [hash_primario("nada", 53)])

    def test_tabla_llena_sin_ciclo_infinito(self):
        tabla = self.nueva_tabla(capacidad=5, crecer=False)
        for numero in range(5):
            tabla.insertar(f"s{numero}", "IDENTIFICADOR")
        with self.assertRaises(TablaLlena):
            tabla.insertar("otro", "IDENTIFICADOR")
        busqueda = tabla.buscar("otro", "IDENTIFICADOR")
        self.assertIsNone(busqueda.renglon)
        self.assertEqual(len(busqueda.sondeos), 5)

    def test_crecimiento_por_factor_de_carga(self):
        tabla = self.nueva_tabla()
        ruta_inicial = tabla.ruta
        lexemas = [f"especie{numero}" for numero in range(60)]
        for lexema in lexemas:
            tabla.insertar(lexema, "IDENTIFICADOR")
            self.assertLessEqual(tabla.ocupados / tabla.capacidad, 0.7)
        self.assertEqual(tabla.capacidad, 107)
        self.assertEqual(tabla.crecimientos, 1)
        self.assertEqual(tabla.ocupados, 60)
        self.assertFalse(ruta_inicial.exists())
        for lexema in lexemas:
            self.assertTrue(tabla.buscar(lexema, "IDENTIFICADOR").encontrado)

    def test_crecimiento_recalcula_posiciones_hash(self):
        tabla = self.nueva_tabla()
        for numero in range(40):
            tabla.insertar(f"v{numero}", "IDENTIFICADOR")
        for renglon in range(1, tabla.capacidad + 1):
            registro = tabla.leer(renglon)
            if registro.ocupado:
                self.assertEqual(
                    registro.hash_inicial, hash_primario(registro.lexema, tabla.capacidad)
                )

    def test_limites_del_registro(self):
        tabla = self.nueva_tabla()
        self.assertEqual(tabla.insertar("a" * 244, "IDENTIFICADOR").estado, "insertado")
        with self.assertRaises(ErrorTablaSimbolos):
            tabla.insertar("b" * 245, "IDENTIFICADOR")
        with self.assertRaises(ErrorTablaSimbolos):
            tabla.insertar("c", "T" * 33)
        with self.assertRaises(ErrorTablaSimbolos):
            tabla.insertar("", "IDENTIFICADOR")

    def test_registro_mide_300_bytes(self):
        self.assertEqual(ts.TAMANO_REGISTRO, 300)
        tabla = self.nueva_tabla()
        self.assertEqual(tabla.ruta.stat().st_size, 53 * 300)


class PruebasAccesoAleatorio(ConCarpetaTemporal):
    def test_posicion_hash_es_el_registro_fisico(self):
        construir_tabla(analizar_codigo("ecosistema eden { }"), self.ruta)
        renglon = buscar_simbolo("eden", "IDENTIFICADOR", self.ruta).renglon
        # Leemos los bytes a mano, sin usar el módulo, para comprobar la posición.
        with self.ruta.open("rb") as archivo:
            archivo.seek((renglon - 1) * 300)
            datos = archivo.read(300)
        numero, estado, lexema = struct.unpack("<IB3x244s", datos[:252])
        self.assertEqual((numero, estado), (renglon, 1))
        self.assertEqual(lexema.rstrip(b"\0"), b"eden")

    def test_escritura_directa_no_toca_otros_renglones(self):
        tabla = self.nueva_tabla()
        tabla.archivo.flush()
        antes = tabla.ruta.read_bytes()
        renglon = tabla.insertar("x", "IDENTIFICADOR").renglon
        tabla.archivo.flush()
        despues = tabla.ruta.read_bytes()
        inicio = (renglon - 1) * 300
        self.assertEqual(antes[:inicio], despues[:inicio])
        self.assertEqual(antes[inicio + 300:], despues[inicio + 300:])
        self.assertNotEqual(antes[inicio:inicio + 300], despues[inicio:inicio + 300])

    def test_consulta_de_renglon_lee_solo_ese_registro(self):
        construir_tabla([], self.ruta)
        registro_esperado = leer_tabla(self.ruta)[9]
        leidos = []
        original = ts._decodificar

        def espiar(datos, renglon):
            leidos.append(renglon)
            return original(datos, renglon)

        with mock.patch.object(ts, "_decodificar", espiar):
            registro = consultar_renglon(10, self.ruta)
        self.assertEqual(leidos, [10])
        self.assertEqual(registro, registro_esperado)

    def test_consulta_de_renglon_vacio(self):
        construir_tabla([], self.ruta)
        vacios = [r for r in leer_tabla(self.ruta) if not r.ocupado]
        registro = consultar_renglon(vacios[0].renglon, self.ruta)
        self.assertFalse(registro.ocupado)
        self.assertEqual(registro.lexema, "")

    def test_renglones_fuera_de_rango(self):
        construir_tabla([], self.ruta)
        with self.assertRaises(IndexError):
            consultar_renglon(CAPACIDAD_INICIAL + 1, self.ruta)
        for invalido in (0, -1, True, "3"):
            with self.assertRaises(ValueError):
                consultar_renglon(invalido, self.ruta)

    def test_archivo_inexistente(self):
        with self.assertRaises(ErrorTablaSimbolos):
            consultar_renglon(1, self.carpeta / "no_existe")
        with self.assertRaises(ErrorTablaSimbolos):
            leer_tabla(self.carpeta / "no_existe")

    def test_archivo_incompleto(self):
        construir_tabla([], self.ruta)
        datos = self.ruta.read_bytes()
        self.ruta.write_bytes(datos[:-10])
        with self.assertRaises(ErrorTablaSimbolos):
            consultar_renglon(1, self.ruta)

    def test_archivo_vacio(self):
        self.ruta.write_bytes(b"")
        with self.assertRaises(ErrorTablaSimbolos):
            leer_tabla(self.ruta)

    def test_archivo_danado(self):
        construir_tabla([], self.ruta)
        datos = bytearray(self.ruta.read_bytes())
        datos[300:304] = (99).to_bytes(4, "little")  # renglón 2 con número falso
        self.ruta.write_bytes(bytes(datos))
        with self.assertRaises(ErrorTablaSimbolos):
            consultar_renglon(2, self.ruta)
        # El renglón 1 sigue bien porque solo leemos lo que pedimos.
        consultar_renglon(1, self.ruta)

    def test_texto_utf8_invalido(self):
        tabla = self.nueva_tabla()
        renglon = tabla.insertar("x", "IDENTIFICADOR").renglon
        tabla.archivo.seek((renglon - 1) * 300 + 8)
        tabla.archivo.write(b"\xff\xfe")
        with self.assertRaises(ErrorTablaSimbolos):
            tabla.leer(renglon)

    def test_formato_anterior_se_detecta_y_se_reemplaza(self):
        # Formato anterior: registros consecutivos "<I256s32sII" sin estado.
        anterior = struct.Struct("<I256s32sII")
        with self.ruta.open("wb") as archivo:
            for numero, (palabra, _) in enumerate(PALABRAS_RESERVADAS[:11], 1):
                archivo.write(anterior.pack(
                    numero, palabra.encode(), b"PALABRA_RESERVADA", 0, 0
                ))
        with self.assertRaises(ErrorTablaSimbolos) as contexto:
            consultar_renglon(1, self.ruta)
        self.assertIn("formato anterior", str(contexto.exception))
        construir_tabla([], self.ruta)
        self.assertEqual(resumir(leer_tabla(self.ruta)).ocupados, 16)

    def test_persistencia_entre_aperturas(self):
        tokens = analizar_codigo("ecosistema eden { x := 40 + y; }")
        construir_tabla(tokens, self.ruta)
        for token in tokens:
            with self.subTest(lexema=token.lexema):
                self.assertTrue(
                    buscar_simbolo(token.lexema, token.clasificacion, self.ruta).encontrado
                )

    def test_error_al_reconstruir_conserva_archivo_valido(self):
        construir_tabla(analizar_codigo("ecosistema eden { }"), self.ruta)
        original = self.ruta.read_bytes()
        insertar_real = TablaHash.insertar
        llamadas = []

        def fallar(tabla, *argumentos):
            llamadas.append(1)
            if len(llamadas) == 20:
                raise OSError("disco lleno (simulado)")
            return insertar_real(tabla, *argumentos)

        with mock.patch.object(TablaHash, "insertar", fallar):
            with self.assertRaises(OSError):
                construir_tabla(analizar_codigo("ecosistema otro { a := b; }"), self.ruta)
        self.assertEqual(self.ruta.read_bytes(), original)
        self.assertEqual(list(self.carpeta.glob(".tabla_*")), [])


class PruebasConstruccionTabla(ConCarpetaTemporal):
    def test_precarga_de_palabras_reservadas(self):
        reporte = construir_tabla([], self.ruta)
        ocupados = [r for r in leer_tabla(self.ruta) if r.ocupado]
        self.assertEqual(reporte.capacidad, CAPACIDAD_INICIAL)
        self.assertEqual(len(ocupados), 16)
        self.assertTrue(all(r.tipo == "PALABRA_RESERVADA" for r in ocupados))

    def test_metricas_reales(self):
        codigo = (RAIZ / "ejemplos/validos/11_colisiones_hash.gen").read_text(encoding="utf-8")
        tokens = analizar_codigo(codigo)
        reporte = construir_tabla(tokens, self.ruta)
        registros = leer_tabla(self.ruta)
        resumen = resumir(registros)
        unicos = {(t.lexema, t.clasificacion) for t in tokens}
        unicos |= {(p, "PALABRA_RESERVADA") for p, _ in PALABRAS_RESERVADAS}
        self.assertEqual(resumen.ocupados, len(unicos))
        self.assertEqual(resumen.libres, resumen.capacidad - resumen.ocupados)
        self.assertAlmostEqual(resumen.factor_carga, len(unicos) / resumen.capacidad)
        # Duplicados = tokens del programa que ya estaban en la tabla. Los
        # nuevos son los ocupados menos las 16 reservadas precargadas.
        self.assertEqual(reporte.duplicados, len(tokens) - (resumen.ocupados - 16))
        self.assertEqual(
            resumen.colisiones, sum(r.colisiones for r in registros if r.ocupado)
        )
        self.assertGreater(resumen.colisiones, 0)

    def test_tokens_invalidos_no_se_guardan(self):
        construir_tabla(analizar_codigo("_x 1.2.3 @ bien"), self.ruta)
        lexemas = {r.lexema for r in leer_tabla(self.ruta) if r.ocupado}
        self.assertIn("bien", lexemas)
        self.assertFalse({"_x", "1.2.3", "@"} & lexemas)

    def test_lexema_demasiado_largo_se_reporta(self):
        largo = "a" * 300
        reporte = construir_tabla(analizar_codigo(f"x {largo} y"), self.ruta)
        self.assertEqual(len(reporte.no_almacenados), 1)
        self.assertEqual(reporte.no_almacenados[0].lexema, largo)
        lexemas = {r.lexema for r in leer_tabla(self.ruta) if r.ocupado}
        self.assertTrue({"x", "y"} <= lexemas)

    def test_no_quedan_archivos_temporales(self):
        tokens = analizar_codigo(" ".join(f"v{n}" for n in range(200)))
        reporte = construir_tabla(tokens, self.ruta)
        self.assertGreaterEqual(reporte.crecimientos, 2)
        self.assertEqual(sorted(p.name for p in self.carpeta.iterdir()), ["tabla"])


if __name__ == "__main__":
    unittest.main()

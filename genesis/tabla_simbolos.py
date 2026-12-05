"""Tabla de símbolos HASH guardada en un archivo de acceso aleatorio.

El archivo no tiene cabecera: solo registros de 300 bytes. El renglón r de
la tabla ocupa los bytes desde (r - 1) * 300 hasta r * 300 - 1, así que para
leerlo o escribirlo usamos seek() directamente sobre esa posición.

Formato de cada registro (little-endian, struct "<IB3x244s32sIIII"):

    bytes   0-3    renglón (u32), debe coincidir con la posición física
    byte    4      estado: 0 = vacío, 1 = ocupado
    bytes   5-7    relleno
    bytes   8-251  lexema en UTF-8 (244 bytes, completado con bytes nulos)
    bytes 252-283  tipo de token en UTF-8 (32 bytes)
    bytes 284-287  renglón que calculó la función HASH (u32)
    bytes 288-291  colisiones que tuvo el símbolo al insertarse (u32)
    bytes 292-295  línea de la primera aparición (u32, 0 si es precargado)
    bytes 296-299  columna de la primera aparición (u32)

Función HASH (polinomial):        h1 = (31 · h1 + c) mod M, por cada byte c
Segunda función (doble hashing):  h2 = 1 + ((37 · h + c) mod (M − 1))
Posición del intento i:           p(i) = (h1 + i · h2) mod M,  renglón = p(i) + 1

M siempre es primo y 1 ≤ h2 ≤ M − 1, así que h2 y M no tienen divisores en
común y los M intentos visitan cada renglón exactamente una vez.
"""

from dataclasses import dataclass, field
import os
from pathlib import Path
import struct
import tempfile
from typing import BinaryIO

from genesis.analizador_lexico import Token
from genesis.lenguaje import (
    CLASIFICACIONES_INVALIDAS,
    PALABRA_RESERVADA,
    PALABRAS_RESERVADAS,
)


RUTA_TABLA = Path(__file__).resolve().parent.parent / "datos" / "Tabla de símbolos"
FORMATO_REGISTRO = struct.Struct("<IB3x244s32sIIII")
TAMANO_REGISTRO = FORMATO_REGISTRO.size  # 300 bytes
CAPACIDAD_LEXEMA = 244
CAPACIDAD_TIPO = 32
MAXIMO_U32 = 2**32 - 1

VACIO = 0
OCUPADO = 1

BASE_HASH = 31
BASE_HASH_SECUNDARIO = 37
# La capacidad inicial es prima y no puede ser 31: con M = 31 la base 31
# vale 0 módulo M y el polinomio solo dependería del último byte.
CAPACIDAD_INICIAL = 53
# Antes de que la tabla pase de este factor de carga la hacemos crecer.
FACTOR_CARGA_MAXIMO = 0.7


class ErrorTablaSimbolos(Exception):
    """Archivo dañado, con otro formato, o un símbolo que no cabe."""


class TablaLlena(ErrorTablaSimbolos):
    """Recorrimos los M renglones y ninguno estaba libre."""


@dataclass(frozen=True, slots=True)
class RegistroSimbolo:
    renglon: int
    ocupado: bool
    lexema: str = ""
    tipo: str = ""
    hash_inicial: int = 0
    colisiones: int = 0
    linea: int = 0
    columna: int = 0


@dataclass(frozen=True, slots=True)
class ResultadoBusqueda:
    encontrado: bool
    renglon: int | None  # renglón del símbolo, o el primer renglón vacío
    sondeos: list[int]  # renglones revisados, en orden
    hash_inicial: int
    hash_secundario: int


@dataclass(frozen=True, slots=True)
class ResultadoInsercion:
    estado: str  # "insertado", "colision" o "duplicado"
    renglon: int
    hash_inicial: int
    colisiones: int


@dataclass(frozen=True, slots=True)
class SimboloNoAlmacenado:
    lexema: str
    tipo: str
    linea: int
    columna: int
    motivo: str


@dataclass(slots=True)
class ReporteTabla:
    """Lo que pasó mientras construimos la tabla en una compilación."""

    capacidad: int = 0
    ocupados: int = 0
    duplicados: int = 0
    crecimientos: int = 0
    no_almacenados: list[SimboloNoAlmacenado] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ResumenTabla:
    """Métricas que leemos directamente del archivo."""

    capacidad: int
    ocupados: int
    colisiones: int
    renglones_con_colision: int

    @property
    def libres(self) -> int:
        return self.capacidad - self.ocupados

    @property
    def factor_carga(self) -> float:
        return self.ocupados / self.capacidad if self.capacidad else 0.0


# ----------------------------------------------------------------------
# Funciones HASH
# ----------------------------------------------------------------------

def hash_primario(lexema: str, capacidad: int) -> int:
    """Calculamos el renglón inicial (de 1 a M) con la función polinomial.

    Usamos los bytes UTF-8 del lexema y no la función hash() de Python,
    porque hash() cambia entre ejecuciones y necesitamos que el mismo
    lexema caiga siempre en el mismo renglón del archivo.
    """
    h = 0
    for byte in lexema.encode("utf-8"):
        h = (BASE_HASH * h + byte) % capacidad
    return h + 1


def hash_secundario(lexema: str, capacidad: int) -> int:
    """Calculamos el salto del doble hashing; siempre está entre 1 y M − 1."""
    h = 0
    for byte in lexema.encode("utf-8"):
        h = (BASE_HASH_SECUNDARIO * h + byte) % (capacidad - 1)
    return h + 1


def secuencia_sondeo(lexema: str, capacidad: int):
    """Generamos los renglones que revisamos: p(i) = (h1 + i · h2) mod M."""
    inicio = hash_primario(lexema, capacidad) - 1
    salto = hash_secundario(lexema, capacidad)
    for intento in range(capacidad):
        yield (inicio + intento * salto) % capacidad + 1


def es_primo(numero: int) -> bool:
    if numero < 2:
        return False
    divisor = 2
    while divisor * divisor <= numero:
        if numero % divisor == 0:
            return False
        divisor += 1
    return True


def siguiente_primo(numero: int) -> int:
    """Devolvemos el primer primo mayor o igual al número."""
    while not es_primo(numero):
        numero += 1
    return numero


def posicion_en_bytes(renglon: int) -> int:
    """Desplazamiento = (renglón − 1) × tamaño del registro."""
    return (renglon - 1) * TAMANO_REGISTRO


# ----------------------------------------------------------------------
# Conversión entre registros y bytes
# ----------------------------------------------------------------------

def _validar_simbolo(lexema: str, tipo: str, linea: int, columna: int) -> None:
    """Revisamos que el símbolo quepa en los campos de tamaño fijo."""
    tamano_lexema = len(lexema.encode("utf-8"))
    if tamano_lexema == 0:
        raise ErrorTablaSimbolos("El lexema está vacío.")
    if tamano_lexema > CAPACIDAD_LEXEMA:
        raise ErrorTablaSimbolos(
            f"El lexema ocupa {tamano_lexema} bytes; el máximo es "
            f"{CAPACIDAD_LEXEMA}."
        )
    if len(tipo.encode("utf-8")) > CAPACIDAD_TIPO:
        raise ErrorTablaSimbolos(f"El tipo ocupa más de {CAPACIDAD_TIPO} bytes.")
    if not 0 <= linea <= MAXIMO_U32 or not 0 <= columna <= MAXIMO_U32:
        raise ErrorTablaSimbolos("La línea o la columna están fuera de rango.")


def _codificar(registro: RegistroSimbolo) -> bytes:
    return FORMATO_REGISTRO.pack(
        registro.renglon,
        OCUPADO if registro.ocupado else VACIO,
        registro.lexema.encode("utf-8"),
        registro.tipo.encode("utf-8"),
        registro.hash_inicial,
        registro.colisiones,
        registro.linea,
        registro.columna,
    )


def _decodificar(datos: bytes, renglon_esperado: int) -> RegistroSimbolo:
    """Convertimos 300 bytes en un registro y revisamos que no estén dañados."""
    if len(datos) != TAMANO_REGISTRO:
        raise ErrorTablaSimbolos(
            f"El renglón {renglon_esperado} está incompleto en el archivo."
        )
    renglon, estado, lexema, tipo, hash_inicial, colisiones, linea, columna = (
        FORMATO_REGISTRO.unpack(datos)
    )
    if renglon != renglon_esperado:
        raise ErrorTablaSimbolos(
            f"El renglón {renglon_esperado} no coincide con su posición física; "
            "el archivo está dañado."
        )
    if estado not in (VACIO, OCUPADO):
        # El formato anterior guardaba el lexema justo en este byte, así que
        # aquí también detectamos los archivos de la versión anterior.
        raise ErrorTablaSimbolos(
            f"El renglón {renglon_esperado} tiene un estado inválido; el archivo "
            "está dañado o pertenece al formato anterior. Compila de nuevo para "
            "reconstruir la tabla."
        )
    if estado == VACIO:
        return RegistroSimbolo(renglon, False)
    try:
        lexema_texto = lexema.rstrip(b"\0").decode("utf-8")
        tipo_texto = tipo.rstrip(b"\0").decode("utf-8")
    except UnicodeError as error:
        raise ErrorTablaSimbolos(
            f"El renglón {renglon_esperado} contiene texto UTF-8 inválido."
        ) from error
    if not lexema_texto:
        raise ErrorTablaSimbolos(
            f"El renglón {renglon_esperado} está ocupado pero no tiene lexema."
        )
    return RegistroSimbolo(
        renglon, True, lexema_texto, tipo_texto,
        hash_inicial, colisiones, linea, columna,
    )


def _capacidad_del_archivo(archivo: BinaryIO) -> int:
    """Calculamos cuántos renglones tiene el archivo a partir de su tamaño."""
    archivo.seek(0, os.SEEK_END)
    tamano = archivo.tell()
    if tamano == 0:
        raise ErrorTablaSimbolos("El archivo de la tabla de símbolos está vacío.")
    if tamano % TAMANO_REGISTRO != 0:
        raise ErrorTablaSimbolos(
            "El tamaño del archivo no corresponde a registros completos de "
            f"{TAMANO_REGISTRO} bytes; el archivo está incompleto o dañado."
        )
    return tamano // TAMANO_REGISTRO


# ----------------------------------------------------------------------
# Tabla HASH sobre el archivo
# ----------------------------------------------------------------------

class TablaHash:
    """Tabla HASH cuyo almacenamiento es el archivo, no una lista en memoria.

    Cada búsqueda e inserción lee o escribe solo los renglones que visita,
    con seek() sobre su posición física.
    """

    def __init__(
        self, archivo: BinaryIO, ruta: Path, capacidad: int,
        ocupados: int = 0, permitir_crecimiento: bool = True,
    ) -> None:
        self.archivo = archivo
        self.ruta = ruta
        self.capacidad = capacidad
        self.ocupados = ocupados
        self.permitir_crecimiento = permitir_crecimiento
        self.crecimientos = 0

    @classmethod
    def crear(
        cls, ruta: Path, capacidad: int, permitir_crecimiento: bool = True
    ) -> "TablaHash":
        """Creamos el archivo con M renglones vacíos."""
        if not es_primo(capacidad) or capacidad % BASE_HASH == 0:
            raise ValueError(
                "La capacidad debe ser un número primo distinto de la base 31."
            )
        archivo = open(ruta, "w+b")
        try:
            for renglon in range(1, capacidad + 1):
                archivo.write(_codificar(RegistroSimbolo(renglon, False)))
            archivo.flush()
        except BaseException:
            archivo.close()
            raise
        return cls(archivo, Path(ruta), capacidad, 0, permitir_crecimiento)

    def leer(self, renglon: int) -> RegistroSimbolo:
        """Leemos directamente el registro que necesitamos."""
        if not 1 <= renglon <= self.capacidad:
            raise IndexError(f"El renglón {renglon} no existe en la tabla.")
        self.archivo.seek(posicion_en_bytes(renglon))
        return _decodificar(self.archivo.read(TAMANO_REGISTRO), renglon)

    def escribir(self, registro: RegistroSimbolo) -> None:
        """Escribimos el registro en su posición física, sin tocar los demás."""
        if not 1 <= registro.renglon <= self.capacidad:
            raise IndexError(f"El renglón {registro.renglon} no existe en la tabla.")
        self.archivo.seek(posicion_en_bytes(registro.renglon))
        self.archivo.write(_codificar(registro))

    def buscar(self, lexema: str, tipo: str) -> ResultadoBusqueda:
        """Seguimos la secuencia de doble hashing hasta hallar el símbolo.

        Como nunca borramos símbolos, si llegamos a un renglón vacío sabemos
        que el símbolo no está; ese renglón vacío es donde lo insertaríamos.
        """
        sondeos: list[int] = []
        for renglon in secuencia_sondeo(lexema, self.capacidad):
            sondeos.append(renglon)
            registro = self.leer(renglon)
            if not registro.ocupado:
                return self._resultado(lexema, False, renglon, sondeos)
            if registro.lexema == lexema and registro.tipo == tipo:
                return self._resultado(lexema, True, renglon, sondeos)
            # El renglón está ocupado por otro símbolo: es una colisión y
            # pasamos al siguiente intento.
        # Revisamos los M renglones sin encontrar el símbolo ni un hueco.
        return self._resultado(lexema, False, None, sondeos)

    def _resultado(
        self, lexema: str, encontrado: bool, renglon: int | None,
        sondeos: list[int],
    ) -> ResultadoBusqueda:
        return ResultadoBusqueda(
            encontrado, renglon, sondeos,
            hash_primario(lexema, self.capacidad),
            hash_secundario(lexema, self.capacidad),
        )

    def insertar(
        self, lexema: str, tipo: str, linea: int = 0, columna: int = 0
    ) -> ResultadoInsercion:
        """Insertamos el símbolo si todavía no existe en la tabla."""
        _validar_simbolo(lexema, tipo, linea, columna)
        busqueda = self.buscar(lexema, tipo)
        if busqueda.encontrado:
            return ResultadoInsercion(
                "duplicado", busqueda.renglon, busqueda.hash_inicial,
                len(busqueda.sondeos) - 1,
            )

        # Si al agregar este símbolo pasaríamos el factor de carga máximo,
        # primero hacemos crecer la tabla y volvemos a buscar el hueco.
        if (
            self.permitir_crecimiento
            and self.ocupados + 1 > FACTOR_CARGA_MAXIMO * self.capacidad
        ):
            self._crecer()
            busqueda = self.buscar(lexema, tipo)

        if busqueda.renglon is None:
            raise TablaLlena(
                f"La tabla de {self.capacidad} renglones está llena; no se pudo "
                f"insertar '{lexema}'."
            )

        colisiones = len(busqueda.sondeos) - 1
        self.escribir(RegistroSimbolo(
            busqueda.renglon, True, lexema, tipo,
            busqueda.hash_inicial, colisiones, linea, columna,
        ))
        self.ocupados += 1
        estado = "colision" if colisiones else "insertado"
        return ResultadoInsercion(
            estado, busqueda.renglon, busqueda.hash_inicial, colisiones
        )

    def _crecer(self) -> None:
        """Reconstruimos la tabla en un archivo nuevo con el doble de capacidad.

        La capacidad nueva es el primer primo mayor o igual a 2M + 1. Como M
        cambia, todos los símbolos se vuelven a insertar con la función HASH
        para que cada uno quede en el renglón que le corresponde.
        """
        descriptor, nombre = tempfile.mkstemp(
            dir=self.ruta.parent, prefix=".tabla_", suffix=".tmp"
        )
        os.close(descriptor)
        nueva = TablaHash.crear(
            Path(nombre), siguiente_primo(2 * self.capacidad + 1),
            permitir_crecimiento=False,
        )
        try:
            for renglon in range(1, self.capacidad + 1):
                registro = self.leer(renglon)
                if registro.ocupado:
                    nueva.insertar(
                        registro.lexema, registro.tipo,
                        registro.linea, registro.columna,
                    )
        except BaseException:
            nueva.cerrar()
            Path(nombre).unlink(missing_ok=True)
            raise

        # Cambiamos al archivo nuevo y borramos el temporal anterior.
        self.cerrar()
        self.ruta.unlink(missing_ok=True)
        self.archivo = nueva.archivo
        self.ruta = nueva.ruta
        self.capacidad = nueva.capacidad
        self.ocupados = nueva.ocupados
        self.crecimientos += 1

    def cerrar(self) -> None:
        if not self.archivo.closed:
            self.archivo.close()


# ----------------------------------------------------------------------
# Operaciones que usa el resto del compilador
# ----------------------------------------------------------------------

def construir_tabla(tokens: list[Token], ruta: Path = RUTA_TABLA) -> ReporteTabla:
    """Construimos la tabla de una compilación y la guardamos en ruta.

    Trabajamos sobre un archivo temporal en la misma carpeta y solo al
    terminar sin errores lo ponemos en lugar del archivo anterior. Si algo
    falla a la mitad, el archivo anterior queda intacto.
    """
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    descriptor, nombre = tempfile.mkstemp(
        dir=ruta.parent, prefix=".tabla_", suffix=".tmp"
    )
    os.close(descriptor)
    tabla = TablaHash.crear(Path(nombre), CAPACIDAD_INICIAL)
    reporte = ReporteTabla()
    try:
        # Precargamos las palabras reservadas, igual que en la versión anterior.
        for palabra, _ in PALABRAS_RESERVADAS:
            tabla.insertar(palabra, PALABRA_RESERVADA)

        # Después insertamos los tokens válidos del programa en su orden.
        for token in tokens:
            if token.clasificacion in CLASIFICACIONES_INVALIDAS:
                continue
            try:
                _validar_simbolo(
                    token.lexema, token.clasificacion, token.linea, token.columna
                )
            except ErrorTablaSimbolos as error:
                # El símbolo no cabe en el registro: lo reportamos y seguimos.
                reporte.no_almacenados.append(SimboloNoAlmacenado(
                    token.lexema, token.clasificacion,
                    token.linea, token.columna, str(error),
                ))
                continue
            resultado = tabla.insertar(
                token.lexema, token.clasificacion, token.linea, token.columna
            )
            if resultado.estado == "duplicado":
                reporte.duplicados += 1

        reporte.capacidad = tabla.capacidad
        reporte.ocupados = tabla.ocupados
        reporte.crecimientos = tabla.crecimientos
        tabla.cerrar()
        os.replace(tabla.ruta, ruta)
    finally:
        tabla.cerrar()
        tabla.ruta.unlink(missing_ok=True)
    return reporte


def _abrir_lectura(ruta: Path) -> tuple[BinaryIO, int]:
    try:
        archivo = Path(ruta).open("rb")
    except FileNotFoundError as error:
        raise ErrorTablaSimbolos(
            "El archivo de la tabla de símbolos no existe; compila un programa "
            "para crearlo."
        ) from error
    try:
        return archivo, _capacidad_del_archivo(archivo)
    except BaseException:
        archivo.close()
        raise


def consultar_renglon(numero: int, ruta: Path = RUTA_TABLA) -> RegistroSimbolo:
    """Leemos un solo renglón con seek((numero − 1) × 300), sin leer los demás."""
    if isinstance(numero, bool) or not isinstance(numero, int) or numero < 1:
        raise ValueError("El renglón debe ser un entero mayor o igual a 1.")
    archivo, capacidad = _abrir_lectura(ruta)
    with archivo:
        if numero > capacidad:
            raise IndexError(
                f"El renglón {numero} no existe; la tabla tiene {capacidad} "
                "renglones."
            )
        return TablaHash(archivo, Path(ruta), capacidad).leer(numero)


def buscar_simbolo(lexema: str, tipo: str, ruta: Path = RUTA_TABLA) -> ResultadoBusqueda:
    """Buscamos un símbolo en el archivo usando la función HASH."""
    archivo, capacidad = _abrir_lectura(ruta)
    with archivo:
        return TablaHash(archivo, Path(ruta), capacidad).buscar(lexema, tipo)


def leer_tabla(ruta: Path = RUTA_TABLA) -> list[RegistroSimbolo]:
    """Leemos todos los renglones (vacíos y ocupados) para mostrarlos."""
    archivo, capacidad = _abrir_lectura(ruta)
    with archivo:
        tabla = TablaHash(archivo, Path(ruta), capacidad)
        return [tabla.leer(renglon) for renglon in range(1, capacidad + 1)]


def resumir(registros: list[RegistroSimbolo]) -> ResumenTabla:
    """Calculamos las métricas a partir de los registros leídos del archivo."""
    ocupados = [registro for registro in registros if registro.ocupado]
    return ResumenTabla(
        capacidad=len(registros),
        ocupados=len(ocupados),
        colisiones=sum(registro.colisiones for registro in ocupados),
        renglones_con_colision=sum(1 for registro in ocupados if registro.colisiones),
    )

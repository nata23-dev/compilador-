"""Interfaz de escritorio del compilador GENESIS (Tkinter)."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from genesis.analizador_lexico import Token, analizar_codigo, tokenizar
from genesis.compilador import ResultadoCompilacion, compilar
from genesis.gramatica import texto_produccion
from genesis.lenguaje import (
    ARITMETICO,
    ASIGNACION,
    CATEGORIA_RESERVADA,
    CLASIFICACIONES_INVALIDAS,
    DECIMAL,
    ENTERO,
    PALABRA_RESERVADA,
    RELACIONAL,
)
from genesis.tabla_simbolos import (
    RUTA_TABLA,
    TAMANO_REGISTRO,
    ErrorTablaSimbolos,
    RegistroSimbolo,
    ReporteTabla,
    buscar_simbolo,
    consultar_renglon,
    construir_tabla,
    leer_tabla,
    posicion_en_bytes,
    resumir,
)


class GenesisApp(tk.Tk):
    """Ventana principal: editor, tabla de símbolos y resultados."""

    TITULO = "GENESIS | Compilador"
    # Color con el que resaltamos cada categoría en el editor.
    COLORES_RESALTADO = {
        "estructura": "lila",
        "evolucion": "rosa",
        "operaciones": "acento",
        "tipos": "azul",
        "control": "dorado",
        "operador": "naranja",
    }
    COLOR = {
        "fondo": "#0C1314", "panel": "#142022", "editor": "#0F191B",
        "texto": "#EAF3F2", "secundario": "#95A9A6", "borde": "#2C3F42",
        "acento": "#57C7B6", "acento_activo": "#7DDFC8",
        "exito": "#79DFA7", "lila": "#C28AE8", "rosa": "#EC8CAC",
        "azul": "#7B9BEE", "dorado": "#E3C97C", "error": "#F36C78",
        "naranja": "#F0A86B", "margen": "#101C1D", "seleccion": "#285149",
        "scroll_control": "#36534F",
    }

    def __init__(self, ruta_tabla: Path = RUTA_TABLA) -> None:
        super().__init__()
        self.ruta_tabla = Path(ruta_tabla)
        self.ruta_actual: Path | None = None
        self.hay_cambios = False
        self.menu_archivo_abierto = False
        self.reporte_tabla: ReporteTabla | None = None
        self.registros_tabla: list[RegistroSimbolo] = []
        self._actualizacion_editor_pendiente = False
        self._trabajo_resaltado = None
        self._version_resaltado = 0
        self._reparto_automatico = True
        self._ajuste_horizontal_pendiente = False

        self.title(self.TITULO)
        ancho = min(1366, max(1120, self.winfo_screenwidth() - 80))
        alto = min(768, max(640, self.winfo_screenheight() - 80))
        izquierda = max(0, (self.winfo_screenwidth() - ancho) // 2)
        arriba = max(0, (self.winfo_screenheight() - alto) // 2)
        self.geometry(f"{ancho}x{alto}+{izquierda}+{arriba}")
        self.minsize(1120, 640)
        self.configure(bg=self.COLOR["fondo"])
        self.protocol("WM_DELETE_WINDOW", self.salir)
        # Si algún evento falla de forma inesperada, lo mostramos en lugar de
        # dejar la ventana en un estado raro.
        self.report_callback_exception = self._error_inesperado

        self._configurar_estilos()
        self._crear_menu()
        self._crear_cabecera()
        self._crear_area_central()
        self._crear_barra_estado()
        self._configurar_atajos()
        self._actualizar_archivo()
        self._actualizar_cursor()
        self._dibujar_marca()

        # Al abrir creamos la tabla solo con las palabras reservadas.
        try:
            self.reporte_tabla = construir_tabla([], self.ruta_tabla)
        except (OSError, ErrorTablaSimbolos) as error:
            self._registrar_error("SISTEMA", f"No se pudo crear la tabla: {error}")
        self._mostrar_tabla()
        self.after(60, self._ajustar_paneles)

    # ------------------------------------------------------------------
    # Estilos y elementos fijos de la ventana
    # ------------------------------------------------------------------

    def _configurar_estilos(self) -> None:
        self.fuente_editor = tkfont.Font(family="Consolas", size=12)
        self.fuente_interfaz = "Segoe UI"
        self.fuente_cabecera_tabla = tkfont.Font(
            family=self.fuente_interfaz, size=10, weight="bold"
        )
        estilo = ttk.Style(self)
        estilo.theme_use("clam")
        # Las dos tablas (símbolos y resultados) comparten estilo; solo cambia
        # el color de fondo.
        for nombre, fondo in (
            ("Genesis.Treeview", self.COLOR["panel"]),
            ("Genesis.Results.Treeview", self.COLOR["editor"]),
        ):
            estilo.configure(
                nombre,
                background=fondo,
                fieldbackground=fondo,
                foreground=self.COLOR["texto"],
                borderwidth=0,
                bordercolor=self.COLOR["borde"],
                lightcolor=self.COLOR["borde"],
                darkcolor=self.COLOR["borde"],
                relief="flat",
                rowheight=25,
                font=(self.fuente_interfaz, 10),
            )
            estilo.configure(
                f"{nombre}.Heading",
                background=self.COLOR["margen"],
                foreground=self.COLOR["texto"],
                borderwidth=0,
                relief="flat",
                padding=(8, 7),
                font=self.fuente_cabecera_tabla,
            )
            estilo.map(
                nombre,
                background=[("selected", self.COLOR["seleccion"])],
                foreground=[("selected", self.COLOR["texto"])],
            )
            estilo.map(
                f"{nombre}.Heading",
                background=[("active", self.COLOR["borde"])],
            )
        for orientacion in ("Vertical", "Horizontal"):
            nombre = f"Genesis.{orientacion}.TScrollbar"
            estilo.configure(
                nombre,
                background=self.COLOR["scroll_control"],
                troughcolor=self.COLOR["editor"],
                arrowcolor=self.COLOR["secundario"],
                bordercolor=self.COLOR["borde"],
                lightcolor=self.COLOR["scroll_control"],
                darkcolor=self.COLOR["scroll_control"],
                borderwidth=1,
                width=16,
                arrowsize=16,
                relief="flat",
            )
            estilo.map(
                nombre,
                background=[("active", self.COLOR["acento"])],
                lightcolor=[("active", self.COLOR["acento"])],
                darkcolor=[("active", self.COLOR["acento"])],
            )

    def _dibujar_marca(self) -> None:
        """Dibujamos el logotipo: una doble hélice con los colores del tema."""
        self.marca.delete("all")
        self.marca.create_line(
            14, 7, 35, 19, 14, 31, 35, 43,
            fill=self.COLOR["acento"], width=2, smooth=True,
        )
        self.marca.create_line(
            35, 7, 14, 19, 35, 31, 14, 43,
            fill=self.COLOR["lila"], width=2, smooth=True,
        )
        for paso in range(4):
            y = 7 + paso * 12
            izquierdo = 14 if paso % 2 == 0 else 35
            derecho = 35 if paso % 2 == 0 else 14
            self.marca.create_line(
                izquierdo, y, derecho, y, fill=self.COLOR["azul"], width=2
            )
            self.marca.create_oval(
                izquierdo - 3, y - 3, izquierdo + 3, y + 3,
                fill=self.COLOR["acento"], outline="",
            )
            self.marca.create_oval(
                derecho - 3, y - 3, derecho + 3, y + 3,
                fill=self.COLOR["rosa"], outline="",
            )

    def _boton(self, padre, texto: str, comando, **opciones) -> tk.Button:
        """Creamos los botones secundarios con el mismo aspecto."""
        return tk.Button(
            padre,
            text=texto,
            command=comando,
            bg=self.COLOR["borde"],
            fg=self.COLOR["texto"],
            activebackground=self.COLOR["seleccion"],
            activeforeground=self.COLOR["acento_activo"],
            relief="flat",
            bd=0,
            padx=11,
            pady=4,
            cursor="hand2",
            font=(self.fuente_interfaz, 9),
            **opciones,
        )

    def _entrada(self, padre, ancho: int) -> tk.Entry:
        return tk.Entry(
            padre,
            width=ancho,
            bg=self.COLOR["editor"],
            fg=self.COLOR["texto"],
            insertbackground=self.COLOR["acento"],
            relief="flat",
            font=(self.fuente_interfaz, 9),
        )

    # ------------------------------------------------------------------
    # Menú Archivo (desplegable propio para respetar el tema oscuro)
    # ------------------------------------------------------------------

    def _crear_menu(self) -> None:
        self.barra_navegacion = tk.Frame(self, bg=self.COLOR["panel"], height=64)
        self.barra_navegacion.grid(row=0, column=0, sticky="ew")
        self.barra_navegacion.grid_propagate(False)
        self.barra_navegacion.columnconfigure(6, weight=1)

        self.boton_archivo = tk.Button(
            self.barra_navegacion,
            text="Archivo  ▾",
            command=self._alternar_menu_archivo,
            bg=self.COLOR["panel"],
            fg=self.COLOR["secundario"],
            activebackground=self.COLOR["seleccion"],
            activeforeground=self.COLOR["acento_activo"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=7,
            cursor="hand2",
            font=(self.fuente_interfaz, 10, "bold"),
        )
        self.boton_archivo.grid(row=0, column=5, padx=(12, 0), sticky="w")
        self.boton_archivo.bind("<Enter>", self._al_entrar_archivo)
        self.boton_archivo.bind("<Leave>", self._al_salir_archivo)

        self.desplegable_archivo = tk.Frame(
            self,
            bg=self.COLOR["panel"],
            highlightbackground=self.COLOR["borde"],
            highlightthickness=1,
            bd=0,
        )
        opciones = (
            ("Nuevo", "Ctrl+N", self.nuevo),
            ("Abrir archivo", "Ctrl+O", self.abrir),
            None,
            ("Guardar", "Ctrl+S", self.guardar),
            ("Guardar como", "", self.guardar_como),
            None,
            ("Salir", "", self.salir),
        )
        for opcion in opciones:
            if opcion is None:
                tk.Frame(
                    self.desplegable_archivo, bg=self.COLOR["borde"], height=1
                ).pack(fill="x", padx=12, pady=4)
            else:
                self._crear_fila_archivo(*opcion)

        self.bind_all("<ButtonPress-1>", self._al_click_fuera_menu, add="+")
        self.bind_all("<Escape>", self._al_escape_menu, add="+")
        self.bind_all("<FocusOut>", self._al_perder_foco_menu, add="+")
        self.bind("<Configure>", self._al_configurar_ventana, add="+")

    def _crear_fila_archivo(self, nombre: str, atajo: str, accion) -> None:
        fila = tk.Frame(self.desplegable_archivo, bg=self.COLOR["panel"], height=34)
        fila.pack(fill="x")
        fila.pack_propagate(False)
        texto = tk.Label(
            fila,
            text=nombre,
            bg=self.COLOR["panel"],
            fg=self.COLOR["texto"],
            font=(self.fuente_interfaz, 10),
            cursor="hand2",
        )
        texto.pack(side="left", padx=(14, 0), pady=7)
        atajo_texto = tk.Label(
            fila,
            text=atajo,
            bg=self.COLOR["panel"],
            fg=self.COLOR["secundario"],
            font=(self.fuente_interfaz, 9),
            cursor="hand2",
        )
        atajo_texto.pack(side="right", padx=(10, 14))
        componentes = (fila, texto, atajo_texto)
        for widget in componentes:
            widget.bind(
                "<Enter>",
                lambda evento: self._resaltar_fila_archivo(componentes, True),
            )
            widget.bind(
                "<Leave>",
                lambda evento: self._resaltar_fila_archivo(componentes, False),
            )
            widget.bind(
                "<Button-1>",
                lambda evento: self._seleccionar_opcion_archivo(accion),
            )

    def _resaltar_fila_archivo(self, componentes, activo: bool) -> None:
        fondo = self.COLOR["seleccion"] if activo else self.COLOR["panel"]
        for widget in componentes:
            widget.configure(bg=fondo)
        componentes[1].configure(
            fg=self.COLOR["acento_activo"] if activo else self.COLOR["texto"]
        )
        componentes[2].configure(
            fg=self.COLOR["acento_activo"] if activo else self.COLOR["secundario"]
        )

    def _al_entrar_archivo(self, evento=None) -> None:
        self.boton_archivo.configure(
            bg=self.COLOR["seleccion"], fg=self.COLOR["acento_activo"]
        )

    def _al_salir_archivo(self, evento=None) -> None:
        if not self.menu_archivo_abierto:
            self.boton_archivo.configure(
                bg=self.COLOR["panel"], fg=self.COLOR["secundario"]
            )

    def _alternar_menu_archivo(self) -> None:
        if self.menu_archivo_abierto:
            self._cerrar_menu_archivo()
        else:
            self.menu_archivo_abierto = True
            self._al_entrar_archivo()
            self._posicionar_menu_archivo()

    def _posicionar_menu_archivo(self) -> None:
        x = self.boton_archivo.winfo_rootx() - self.winfo_rootx()
        y = (
            self.barra_navegacion.winfo_rooty()
            + self.barra_navegacion.winfo_height()
            - self.winfo_rooty()
        )
        self.desplegable_archivo.place(x=x, y=y, width=276)
        self.desplegable_archivo.lift()

    def _cerrar_menu_archivo(self) -> None:
        self.desplegable_archivo.place_forget()
        self.menu_archivo_abierto = False
        self.boton_archivo.configure(
            bg=self.COLOR["panel"], fg=self.COLOR["secundario"]
        )

    def _seleccionar_opcion_archivo(self, accion) -> None:
        self._cerrar_menu_archivo()
        accion()

    @staticmethod
    def _pertenece_a(widget, contenedor) -> bool:
        while widget is not None:
            if widget is contenedor:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _al_click_fuera_menu(self, evento) -> None:
        if self.menu_archivo_abierto and not (
            self._pertenece_a(evento.widget, self.desplegable_archivo)
            or self._pertenece_a(evento.widget, self.boton_archivo)
        ):
            self._cerrar_menu_archivo()

    def _al_escape_menu(self, evento) -> str | None:
        if self.menu_archivo_abierto:
            self._cerrar_menu_archivo()
            return "break"
        return None

    def _al_perder_foco_menu(self, evento) -> None:
        if self.menu_archivo_abierto:
            self.after_idle(self._cerrar_menu_si_inactivo)

    def _cerrar_menu_si_inactivo(self) -> None:
        if self.menu_archivo_abierto and self.focus_displayof() is None:
            self._cerrar_menu_archivo()

    def _al_configurar_ventana(self, evento) -> None:
        if evento.widget is self and self.menu_archivo_abierto:
            self._posicionar_menu_archivo()

    def _crear_cabecera(self) -> None:
        cabecera = self.barra_navegacion
        self.marca = tk.Canvas(
            cabecera, width=50, height=50, bg=self.COLOR["panel"],
            bd=0, highlightthickness=0,
        )
        self.marca.grid(row=0, column=0, padx=(12, 6), pady=7)
        tk.Label(
            cabecera,
            text="GENESIS",
            bg=self.COLOR["panel"],
            fg=self.COLOR["texto"],
            font=(self.fuente_interfaz, 17, "bold"),
        ).grid(row=0, column=1, sticky="w", padx=(0, 16), pady=7)
        tk.Frame(cabecera, bg=self.COLOR["borde"], width=1, height=26).grid(
            row=0, column=2, padx=(0, 16)
        )
        tk.Label(
            cabecera,
            text="Analizador léxico y sintáctico",
            bg=self.COLOR["panel"],
            fg=self.COLOR["secundario"],
            font=(self.fuente_interfaz, 10),
        ).grid(row=0, column=3, sticky="w")
        tk.Frame(cabecera, bg=self.COLOR["borde"], width=1, height=26).grid(
            row=0, column=4, padx=(18, 0)
        )
        self.boton_compilar = tk.Button(
            cabecera,
            text="▶  Compilar  (F5)",
            command=self.compilar,
            bg=self.COLOR["acento"],
            fg=self.COLOR["fondo"],
            activebackground=self.COLOR["acento_activo"],
            activeforeground=self.COLOR["fondo"],
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            padx=22,
            pady=10,
            cursor="hand2",
            font=(self.fuente_interfaz, 10, "bold"),
        )
        self.boton_compilar.grid(row=0, column=7, padx=(0, 16))
        tk.Frame(self, bg=self.COLOR["borde"], height=1).grid(
            row=1, column=0, sticky="ew"
        )

    # ------------------------------------------------------------------
    # Paneles: editor, tabla de símbolos y resultados
    # ------------------------------------------------------------------

    def _crear_area_central(self) -> None:
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.divisor_vertical = tk.PanedWindow(
            self, orient=tk.VERTICAL, bg=self.COLOR["fondo"],
            sashwidth=8, sashrelief="flat", bd=0, showhandle=False,
        )
        self.divisor_vertical.grid(
            row=2, column=0, sticky="nsew", padx=16, pady=(12, 10)
        )
        self.divisor_horizontal = tk.PanedWindow(
            self.divisor_vertical, orient=tk.HORIZONTAL, bg=self.COLOR["fondo"],
            sashwidth=8, sashrelief="flat", bd=0, showhandle=False,
        )
        self.divisor_horizontal.bind("<Configure>", self._programar_reparto_horizontal)
        self.divisor_horizontal.bind(
            "<ButtonPress-1>", self._desactivar_reparto_automatico
        )
        self._crear_editor()
        self._crear_panel_simbolos()
        self._crear_resultados()

        self.divisor_horizontal.add(self.panel_editor, minsize=460, stretch="always")
        self.divisor_horizontal.add(self.panel_simbolos, minsize=540, stretch="never")
        self.divisor_vertical.add(
            self.divisor_horizontal, minsize=270, stretch="always"
        )
        self.divisor_vertical.add(self.panel_resultados, minsize=200, stretch="never")

    def _crear_panel(self, padre, color_raya: str) -> tk.Frame:
        """Creamos un panel con borde y una raya de color en la parte superior."""
        panel = tk.Frame(
            padre, bg=self.COLOR["panel"],
            highlightbackground=self.COLOR["borde"], highlightthickness=1,
        )
        panel.grid_columnconfigure(0, weight=1)
        tk.Frame(panel, bg=self.COLOR[color_raya], height=2).grid(
            row=0, column=0, sticky="ew"
        )
        return panel

    def _crear_editor(self) -> None:
        self.panel_editor = self._crear_panel(self.divisor_horizontal, "acento")
        self.panel_editor.grid_rowconfigure(2, weight=1)

        encabezado = tk.Frame(self.panel_editor, bg=self.COLOR["margen"], height=42)
        encabezado.grid(row=1, column=0, sticky="ew")
        encabezado.grid_propagate(False)
        pestana = tk.Frame(encabezado, bg=self.COLOR["panel"], height=39)
        pestana.grid(row=0, column=0, sticky="ns", padx=(1, 0), pady=(1, 0))
        pestana.columnconfigure(1, weight=1)
        icono = tk.Canvas(
            pestana, width=18, height=20, bg=self.COLOR["panel"],
            bd=0, highlightthickness=0,
        )
        icono.grid(row=0, column=0, padx=(12, 8), pady=9)
        icono.create_polygon(
            3, 2, 11, 2, 15, 6, 15, 18, 3, 18,
            outline=self.COLOR["acento"], fill="", width=1,
        )
        icono.create_line(11, 2, 11, 6, 15, 6, fill=self.COLOR["acento"])
        icono.create_line(6, 10, 12, 10, fill=self.COLOR["secundario"])
        icono.create_line(6, 13, 12, 13, fill=self.COLOR["secundario"])
        self.etiqueta_archivo = tk.Label(
            pestana, bg=self.COLOR["panel"], fg=self.COLOR["texto"],
            font=(self.fuente_interfaz, 10, "bold"), anchor="w",
        )
        self.etiqueta_archivo.grid(row=0, column=1, sticky="w", pady=9)
        self.etiqueta_cambios = tk.Label(
            pestana, bg=self.COLOR["panel"], fg=self.COLOR["acento"],
            font=(self.fuente_interfaz, 10, "bold"), width=2,
        )
        self.etiqueta_cambios.grid(row=0, column=2, padx=(6, 12))

        cuerpo = tk.Frame(self.panel_editor, bg=self.COLOR["editor"])
        cuerpo.grid(row=2, column=0, sticky="nsew")
        cuerpo.grid_rowconfigure(0, weight=1)
        cuerpo.grid_columnconfigure(1, weight=1)

        self.numeros_linea = tk.Canvas(
            cuerpo, width=56, bg=self.COLOR["margen"], bd=0, highlightthickness=0
        )
        self.numeros_linea.grid(row=0, column=0, sticky="ns")

        self.editor = tk.Text(
            cuerpo,
            wrap="none",
            undo=True,
            maxundo=-1,
            bg=self.COLOR["editor"],
            fg=self.COLOR["texto"],
            insertbackground=self.COLOR["acento"],
            selectbackground=self.COLOR["seleccion"],
            selectforeground=self.COLOR["texto"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            font=self.fuente_editor,
            padx=13,
            pady=12,
            spacing1=1,
            spacing3=1,
            insertwidth=2,
            tabs=(self.fuente_editor.measure("    "),),
        )
        for categoria, color in self.COLORES_RESALTADO.items():
            self.editor.tag_configure(categoria, foreground=self.COLOR[color])
        self.editor.tag_raise("sel")
        self.editor.grid(row=0, column=1, sticky="nsew")
        barra_vertical = ttk.Scrollbar(
            cuerpo, orient="vertical", command=self._desplazar_editor,
            style="Genesis.Vertical.TScrollbar",
        )
        barra_vertical.grid(row=0, column=2, sticky="ns")
        barra_horizontal = ttk.Scrollbar(
            cuerpo, orient="horizontal", command=self.editor.xview,
            style="Genesis.Horizontal.TScrollbar",
        )
        barra_horizontal.grid(row=1, column=1, sticky="ew")
        self.editor.configure(
            yscrollcommand=lambda primero, ultimo: self._sincronizar_desplazamiento(
                barra_vertical, primero, ultimo
            ),
            xscrollcommand=barra_horizontal.set,
        )
        self.editor.bind("<<Modified>>", self._al_modificar_editor)
        self.editor.bind("<KeyRelease>", self._programar_actualizacion_editor)
        self.editor.bind("<ButtonRelease-1>", self._programar_actualizacion_editor)
        self.editor.bind("<MouseWheel>", self._programar_actualizacion_editor)
        self.editor.bind("<Configure>", self._programar_actualizacion_editor)
        self.editor.bind("<Tab>", self._insertar_tabulacion)
        self.editor.bind("<Return>", self._insertar_nueva_linea)
        self.editor.edit_modified(False)

    def _crear_panel_simbolos(self) -> None:
        self.panel_simbolos = self._crear_panel(self.divisor_horizontal, "lila")
        self.panel_simbolos.grid_rowconfigure(3, weight=1)

        encabezado = tk.Frame(self.panel_simbolos, bg=self.COLOR["panel"], height=44)
        encabezado.grid(row=1, column=0, sticky="ew")
        encabezado.grid_propagate(False)
        encabezado.columnconfigure(0, weight=1)
        tk.Label(
            encabezado,
            text="TABLA DE SÍMBOLOS (HASH)",
            bg=self.COLOR["panel"],
            fg=self.COLOR["lila"],
            font=(self.fuente_interfaz, 10, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=16, pady=11)
        self.mostrar_vacios = tk.BooleanVar(value=False)
        tk.Checkbutton(
            encabezado,
            text="Mostrar renglones vacíos",
            variable=self.mostrar_vacios,
            command=self._mostrar_tabla,
            bg=self.COLOR["panel"],
            fg=self.COLOR["secundario"],
            activebackground=self.COLOR["panel"],
            activeforeground=self.COLOR["texto"],
            selectcolor=self.COLOR["editor"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            font=(self.fuente_interfaz, 9),
        ).grid(row=0, column=1, padx=(0, 14))

        self.etiqueta_metricas = tk.Label(
            self.panel_simbolos,
            text="",
            bg=self.COLOR["margen"],
            fg=self.COLOR["secundario"],
            font=(self.fuente_interfaz, 9),
            justify="left",
            anchor="w",
            padx=14,
            pady=4,
        )
        self.etiqueta_metricas.grid(row=2, column=0, sticky="ew", padx=8)

        contenedor = tk.Frame(self.panel_simbolos, bg=self.COLOR["panel"])
        contenedor.grid(row=3, column=0, sticky="nsew", padx=8, pady=(4, 4))
        contenedor.grid_rowconfigure(0, weight=1)
        contenedor.grid_columnconfigure(0, weight=1)
        self.tabla_simbolos = self._crear_tabla(
            contenedor,
            (
                ("renglon", "Renglón", 72, "center"),
                ("lexema", "Lexema", 90, "w"),
                ("tipo", "Tipo de token", 165, "w"),
                ("hash", "Hash", 56, "center"),
                ("colisiones", "Colisiones", 84, "center"),
                ("linea", "Línea", 56, "center"),
                ("columna", "Col.", 50, "center"),
            ),
            "Genesis.Treeview",
            ("lexema", "tipo"),
        )
        self.tabla_simbolos.tag_configure("colision", foreground=self.COLOR["dorado"])
        self.tabla_simbolos.tag_configure("vacio", foreground=self.COLOR["borde"])

        consulta = tk.Frame(
            self.panel_simbolos, bg=self.COLOR["panel"],
            highlightbackground=self.COLOR["borde"], highlightthickness=1,
        )
        consulta.grid(row=4, column=0, sticky="ew")
        consulta.columnconfigure(6, weight=1)
        estilo_etiqueta = {
            "bg": self.COLOR["panel"],
            "fg": self.COLOR["secundario"],
            "font": (self.fuente_interfaz, 9),
        }
        tk.Label(consulta, text="Renglón:", **estilo_etiqueta).grid(
            row=0, column=0, padx=(14, 6), pady=(7, 3)
        )
        self.entrada_renglon = self._entrada(consulta, 6)
        self.entrada_renglon.grid(row=0, column=1, ipady=4, pady=(7, 3))
        self.entrada_renglon.bind("<Return>", self._consultar_renglon)
        self._boton(consulta, "Leer", self._consultar_renglon).grid(
            row=0, column=2, padx=(6, 18), pady=(7, 3)
        )
        tk.Label(consulta, text="Token:", **estilo_etiqueta).grid(
            row=0, column=3, padx=(0, 6), pady=(7, 3)
        )
        self.entrada_token = self._entrada(consulta, 14)
        self.entrada_token.grid(row=0, column=4, ipady=4, pady=(7, 3))
        self.entrada_token.bind("<Return>", self._buscar_token)
        self._boton(consulta, "Buscar con HASH", self._buscar_token).grid(
            row=0, column=5, padx=(6, 10), pady=(7, 3)
        )
        self.detalle_consulta = tk.Label(
            consulta,
            text="Lee un renglón con acceso aleatorio o busca un token con HASH.",
            bg=self.COLOR["panel"],
            fg=self.COLOR["secundario"],
            font=(self.fuente_interfaz, 9),
            justify="left",
            anchor="w",
            wraplength=500,
        )
        self.detalle_consulta.grid(
            row=1, column=0, columnspan=7, sticky="ew", padx=14, pady=(2, 7)
        )
        consulta.bind(
            "<Configure>",
            lambda evento: self.detalle_consulta.configure(
                wraplength=max(200, evento.width - 30)
            ),
        )

    def _crear_tabla(
        self, padre, columnas, estilo: str, estirables: tuple[str, ...]
    ) -> ttk.Treeview:
        """Creamos una tabla con sus barras de desplazamiento.

        Solo las columnas en estirables crecen cuando el panel se agranda.
        """
        tabla = ttk.Treeview(
            padre, columns=tuple(columna[0] for columna in columnas),
            show="headings", selectmode="browse", style=estilo,
        )
        for clave, titulo, ancho, anclaje in columnas:
            ancho = max(ancho, self.fuente_cabecera_tabla.measure(titulo) + 18)
            tabla.heading(clave, text=titulo, anchor=anclaje)
            tabla.column(
                clave, width=ancho, minwidth=ancho, anchor=anclaje,
                stretch=clave in estirables,
            )
        tabla.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(
            padre, orient="vertical", command=tabla.yview,
            style="Genesis.Vertical.TScrollbar",
        )
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(
            padre, orient="horizontal", command=tabla.xview,
            style="Genesis.Horizontal.TScrollbar",
        )
        horizontal.grid(row=1, column=0, sticky="ew")
        tabla.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        return tabla

    def _crear_resultados(self) -> None:
        self.panel_resultados = self._crear_panel(self.divisor_vertical, "lila")
        self.panel_resultados.grid_rowconfigure(2, weight=1)

        encabezado = tk.Frame(self.panel_resultados, bg=self.COLOR["margen"], height=46)
        encabezado.grid(row=1, column=0, sticky="ew")
        encabezado.grid_propagate(False)
        encabezado.columnconfigure(1, weight=1)
        barra_pestanas = tk.Frame(encabezado, bg=self.COLOR["margen"])
        barra_pestanas.grid(row=0, column=0, sticky="w", padx=(2, 0))
        self.botones_resultados = {}
        self.rayas_resultados = {}
        for clave, texto in (
            ("tokens", "TOKENS"),
            ("errores", "ERRORES"),
            ("producciones", "PRODUCCIONES"),
        ):
            contenedor = tk.Frame(barra_pestanas, bg=self.COLOR["margen"])
            contenedor.pack(side="left", fill="y")
            boton = tk.Button(
                contenedor, text=texto,
                command=lambda nombre=clave: self._seleccionar_resultado(nombre),
                bg=self.COLOR["margen"], fg=self.COLOR["secundario"],
                activebackground=self.COLOR["panel"],
                activeforeground=self.COLOR["texto"],
                relief="flat", bd=0, highlightthickness=0,
                padx=18, pady=11, cursor="hand2",
                font=(self.fuente_interfaz, 9, "bold"),
            )
            boton.pack(fill="x")
            raya = tk.Frame(contenedor, bg=self.COLOR["margen"], height=2)
            raya.pack(fill="x")
            self.botones_resultados[clave] = boton
            self.rayas_resultados[clave] = raya

        # Indicadores del resultado de cada etapa.
        etapas = tk.Frame(encabezado, bg=self.COLOR["margen"])
        etapas.grid(row=0, column=1, sticky="e", padx=12)
        self.indicadores = {}
        for clave in ("lexico", "sintactico", "tabla"):
            etiqueta = tk.Label(
                etapas, bg=self.COLOR["margen"], fg=self.COLOR["secundario"],
                font=(self.fuente_interfaz, 9, "bold"), padx=8,
            )
            etiqueta.pack(side="left")
            self.indicadores[clave] = etiqueta
        self._mostrar_indicadores(None)

        superficie = tk.Frame(self.panel_resultados, bg=self.COLOR["editor"])
        superficie.grid(row=2, column=0, sticky="nsew", padx=7, pady=(0, 7))
        superficie.grid_rowconfigure(0, weight=1)
        superficie.grid_columnconfigure(0, weight=1)
        self.vistas_resultados = {}
        for clave in self.botones_resultados:
            vista = tk.Frame(superficie, bg=self.COLOR["editor"])
            vista.grid(row=0, column=0, sticky="nsew")
            vista.grid_rowconfigure(0, weight=1)
            vista.grid_columnconfigure(0, weight=1)
            self.vistas_resultados[clave] = vista

        self.tabla_tokens = self._crear_tabla(
            self.vistas_resultados["tokens"],
            (
                ("numero", "#", 60, "center"),
                ("lexema", "Lexema", 260, "w"),
                ("tipo", "Tipo de token", 300, "w"),
                ("linea", "Línea", 90, "center"),
                ("columna", "Columna", 100, "center"),
            ),
            "Genesis.Results.Treeview",
            ("lexema", "tipo"),
        )
        self.tabla_tokens.tag_configure("reservada", background="#1B2730")
        self.tabla_tokens.tag_configure("numero", foreground=self.COLOR["azul"])
        self.tabla_tokens.tag_configure("operador", foreground=self.COLOR["naranja"])
        self.tabla_tokens.tag_configure("error", foreground=self.COLOR["error"])

        self.tabla_errores = self._crear_tabla(
            self.vistas_resultados["errores"],
            (
                ("etapa", "Etapa", 110, "center"),
                ("linea", "Línea", 80, "center"),
                ("columna", "Columna", 90, "center"),
                ("lexema", "Lexema", 160, "w"),
                ("descripcion", "Descripción del error", 560, "w"),
            ),
            "Genesis.Results.Treeview",
            ("descripcion",),
        )
        self.tabla_errores.tag_configure("error", foreground=self.COLOR["error"])
        self.tabla_errores.tag_configure("aviso", foreground=self.COLOR["dorado"])

        self.tabla_producciones = self._crear_tabla(
            self.vistas_resultados["producciones"],
            (
                ("orden", "#", 60, "center"),
                ("variable", "Variable", 150, "w"),
                ("detalle", "Producción aplicada o terminal reconocido", 430, "w"),
                ("token", "Token actual", 160, "w"),
                ("posicion", "Línea:Col.", 100, "center"),
            ),
            "Genesis.Results.Treeview",
            ("detalle",),
        )
        self.tabla_producciones.tag_configure(
            "terminal", foreground=self.COLOR["acento"]
        )
        self.tabla_producciones.tag_configure(
            "aceptado", foreground=self.COLOR["exito"]
        )
        self.tabla_producciones.tag_configure("error", foreground=self.COLOR["error"])

        # Mensaje que tapa cada vista mientras no tenga datos.
        self.avisos_vacios = {}
        for clave, vista in self.vistas_resultados.items():
            aviso = tk.Label(
                vista, text="Ejecuta Compilar (F5) para ver los resultados.",
                bg=self.COLOR["editor"], fg=self.COLOR["secundario"],
                font=(self.fuente_interfaz, 10),
            )
            aviso.grid(row=0, column=0, columnspan=2, sticky="nsew")
            self.avisos_vacios[clave] = aviso
        self._seleccionar_resultado("tokens")

    def _seleccionar_resultado(self, nombre: str) -> None:
        self.vistas_resultados[nombre].tkraise()
        for clave, boton in self.botones_resultados.items():
            activo = clave == nombre
            boton.configure(
                bg=self.COLOR["panel"] if activo else self.COLOR["margen"],
                fg=self.COLOR["texto"] if activo else self.COLOR["secundario"],
            )
            self.rayas_resultados[clave].configure(
                bg=self.COLOR["lila"] if activo else self.COLOR["margen"]
            )

    def _crear_barra_estado(self) -> None:
        barra = tk.Frame(
            self, bg=self.COLOR["panel"], height=34,
            highlightbackground=self.COLOR["borde"], highlightthickness=1,
        )
        barra.grid(row=3, column=0, sticky="ew")
        barra.grid_propagate(False)
        barra.columnconfigure(1, weight=1)
        self.estado = tk.Label(
            barra, text="●  Listo para compilar",
            bg=self.COLOR["panel"], fg=self.COLOR["exito"],
            font=(self.fuente_interfaz, 9, "bold"),
        )
        self.estado.grid(row=0, column=0, padx=(16, 20), pady=7)
        self.cursor_estado = tk.Label(
            barra, bg=self.COLOR["panel"], fg=self.COLOR["secundario"],
            font=(self.fuente_interfaz, 9),
        )
        self.cursor_estado.grid(row=0, column=2, padx=(8, 16))

    def _configurar_atajos(self) -> None:
        self.bind_all("<Control-n>", lambda evento: self._ejecutar_atajo(self.nuevo))
        self.bind_all("<Control-o>", lambda evento: self._ejecutar_atajo(self.abrir))
        self.bind_all("<Control-s>", lambda evento: self._ejecutar_atajo(self.guardar))
        self.bind_all("<F5>", lambda evento: self._ejecutar_atajo(self.compilar))

    def _ejecutar_atajo(self, accion) -> str:
        if self.menu_archivo_abierto:
            self._cerrar_menu_archivo()
        accion()
        return "break"

    # ------------------------------------------------------------------
    # Reparto de los paneles al cambiar el tamaño de la ventana
    # ------------------------------------------------------------------

    def _programar_reparto_horizontal(self, evento=None) -> None:
        if self._reparto_automatico and not self._ajuste_horizontal_pendiente:
            self._ajuste_horizontal_pendiente = True
            self.after_idle(self._aplicar_reparto_horizontal)

    def _aplicar_reparto_horizontal(self) -> None:
        self._ajuste_horizontal_pendiente = False
        if self._reparto_automatico:
            ancho = self.divisor_horizontal.winfo_width()
            if ancho > 0:
                self.divisor_horizontal.sash_place(0, round(ancho * 0.52), 0)

    def _desactivar_reparto_automatico(self, evento) -> None:
        # Si el usuario mueve el divisor, respetamos su posición.
        self._reparto_automatico = False

    def _ajustar_paneles(self) -> None:
        self.update_idletasks()
        alto = self.divisor_vertical.winfo_height()
        self._aplicar_reparto_horizontal()
        if alto > 440:
            altura_resultados = max(210, min(280, round(alto * 0.40)))
            self.divisor_vertical.sash_place(0, 0, alto - altura_resultados)
        self._programar_actualizacion_editor()

    # ------------------------------------------------------------------
    # Editor: números de línea, cursor y resaltado
    # ------------------------------------------------------------------

    def _sincronizar_desplazamiento(self, barra, primero: str, ultimo: str) -> None:
        barra.set(primero, ultimo)
        self._programar_actualizacion_editor()

    def _desplazar_editor(self, *argumentos: str) -> None:
        self.editor.yview(*argumentos)
        self._programar_actualizacion_editor()

    def _programar_actualizacion_editor(self, evento=None) -> None:
        # Juntamos varios eventos seguidos en una sola actualización.
        if not self._actualizacion_editor_pendiente:
            self._actualizacion_editor_pendiente = True
            self.after_idle(self._actualizar_editor)

    def _actualizar_editor(self) -> None:
        self._actualizacion_editor_pendiente = False
        self._actualizar_cursor()
        self._actualizar_numeros_linea()

    def _actualizar_numeros_linea(self) -> None:
        """Dibujamos solo los números de las líneas visibles."""
        self.numeros_linea.delete("all")
        indice = self.editor.index("@0,0")
        limite = self.editor.winfo_height()
        while True:
            posicion = self.editor.dlineinfo(indice)
            if posicion is None or posicion[1] >= limite:
                break
            self.numeros_linea.create_text(
                45, posicion[1] + posicion[3] / 2,
                text=indice.split(".")[0], anchor="e",
                fill=self.COLOR["secundario"], font=self.fuente_editor,
            )
            siguiente = self.editor.index(f"{indice} +1line")
            if siguiente == indice:
                break
            indice = siguiente

    def _actualizar_cursor(self) -> None:
        linea, columna = self.editor.index("insert").split(".")
        self.cursor_estado.configure(
            text=f"Línea {linea}  ·  Columna {int(columna) + 1}"
        )

    def _al_modificar_editor(self, evento=None) -> None:
        if not self.editor.edit_modified():
            return
        self.editor.edit_modified(False)
        self.hay_cambios = True
        self.estado.configure(text="●  Cambios sin compilar", fg=self.COLOR["dorado"])
        self._actualizar_archivo()
        self._programar_actualizacion_editor()
        self._programar_resaltado()

    def _programar_resaltado(self) -> None:
        # Esperamos un momento para no resaltar con cada tecla.
        if self._trabajo_resaltado is not None:
            self.after_cancel(self._trabajo_resaltado)
        self._version_resaltado += 1
        version = self._version_resaltado
        self._trabajo_resaltado = self.after(60, lambda: self._iniciar_resaltado(version))

    def _iniciar_resaltado(self, version: int) -> None:
        if version != self._version_resaltado:
            return
        self._trabajo_resaltado = None
        for categoria in self.COLORES_RESALTADO:
            self.editor.tag_remove(categoria, "1.0", "end")
        self._resaltar_bloque(1, version)

    @staticmethod
    def categoria_resaltado(token: Token) -> str | None:
        """Elegimos el color de un token usando el mismo analizador léxico."""
        if token.clasificacion == PALABRA_RESERVADA:
            return CATEGORIA_RESERVADA[token.lexema]
        if token.clasificacion in (ASIGNACION, ARITMETICO, RELACIONAL):
            return "operador"
        return None

    def _resaltar_bloque(self, primera_linea: int, version: int) -> None:
        """Resaltamos de 120 en 120 líneas para no congelar la ventana."""
        if version != self._version_resaltado:
            return
        ultima_linea = int(self.editor.index("end-1c").split(".")[0])
        siguiente_linea = min(primera_linea + 120, ultima_linea + 1)
        for numero in range(primera_linea, siguiente_linea):
            contenido = self.editor.get(f"{numero}.0", f"{numero}.end")
            for token in tokenizar(contenido):
                categoria = self.categoria_resaltado(token)
                if categoria is not None:
                    inicio = token.columna - 1
                    fin = inicio + len(token.lexema)
                    self.editor.tag_add(
                        categoria, f"{numero}.{inicio}", f"{numero}.{fin}"
                    )
        if siguiente_linea <= ultima_linea:
            self._trabajo_resaltado = self.after(
                1, lambda: self._resaltar_bloque(siguiente_linea, version)
            )
        else:
            self._trabajo_resaltado = None

    def _insertar_tabulacion(self, evento) -> str:
        self.editor.insert("insert", "\t")
        return "break"

    def _insertar_nueva_linea(self, evento) -> str:
        # Conservamos la sangría de la línea anterior.
        inicio = self.editor.index("insert linestart")
        contenido = self.editor.get(inicio, "insert")
        sangria = contenido[: len(contenido) - len(contenido.lstrip(" \t"))]
        self.editor.insert("insert", "\n" + sangria)
        return "break"

    # ------------------------------------------------------------------
    # Archivos
    # ------------------------------------------------------------------

    def _actualizar_archivo(self) -> None:
        nombre = self.ruta_actual.name if self.ruta_actual else "Sin título.gen"
        if len(nombre) > 32:
            nombre = f"{nombre[:19]}…{nombre[-12:]}"
        self.etiqueta_archivo.configure(text=nombre)
        self.etiqueta_cambios.configure(text="●" if self.hay_cambios else "")

    def _confirmar_descartar(self) -> bool:
        if not self.hay_cambios:
            return True
        nombre = self.ruta_actual.name if self.ruta_actual else "Sin título.gen"
        return messagebox.askyesno(
            "Cambios sin guardar",
            f"Hay cambios sin guardar en {nombre}.\n¿Deseas descartarlos?",
            parent=self,
            icon="warning",
        )

    def _reemplazar_editor(self, contenido: str) -> None:
        self.editor.delete("1.0", "end")
        if contenido:
            self.editor.insert("1.0", contenido)
        self.editor.edit_reset()
        self.editor.edit_modified(False)
        self.editor.mark_set("insert", "1.0")
        self.editor.yview_moveto(0)
        self.editor.xview_moveto(0)
        self.hay_cambios = False
        self.estado.configure(text="●  Listo para compilar", fg=self.COLOR["exito"])
        self._actualizar_archivo()
        self._programar_actualizacion_editor()
        self._programar_resaltado()
        self.editor.focus_set()

    def nuevo(self) -> None:
        if not self._confirmar_descartar():
            return
        self.ruta_actual = None
        self._reemplazar_editor("")

    def abrir(self, nombre: str | None = None) -> None:
        if not self._confirmar_descartar():
            return
        if nombre is None:
            nombre = filedialog.askopenfilename(
                parent=self,
                title="Abrir programa GENESIS",
                filetypes=[
                    ("Programas GENESIS y texto", "*.gen *.txt"),
                    ("Programas GENESIS", "*.gen"),
                    ("Archivos de texto", "*.txt"),
                    ("Todos los archivos", "*.*"),
                ],
            )
        if not nombre:
            return
        ruta = Path(nombre)
        try:
            contenido = ruta.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as error:
            self._registrar_error("SISTEMA", f"No se pudo abrir el archivo: {error}")
            messagebox.showerror("No se pudo abrir el archivo", str(error), parent=self)
            return
        self.ruta_actual = ruta
        self._reemplazar_editor(contenido)

    def guardar(self) -> bool:
        if self.ruta_actual is None:
            return self.guardar_como()
        try:
            self.ruta_actual.write_text(
                self.editor.get("1.0", "end-1c"), encoding="utf-8"
            )
        except (OSError, UnicodeError) as error:
            self._registrar_error("SISTEMA", f"No se pudo guardar el archivo: {error}")
            messagebox.showerror("No se pudo guardar el archivo", str(error), parent=self)
            return False
        self.hay_cambios = False
        self.editor.edit_modified(False)
        self._actualizar_archivo()
        return True

    def guardar_como(self) -> bool:
        nombre = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar programa GENESIS",
            defaultextension=".gen",
            initialfile=self.ruta_actual.name if self.ruta_actual else "Sin título.gen",
            filetypes=[
                ("Programas GENESIS", "*.gen"),
                ("Archivos de texto", "*.txt"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if not nombre:
            return False
        ruta_anterior = self.ruta_actual
        self.ruta_actual = Path(nombre)
        if self.guardar():
            return True
        self.ruta_actual = ruta_anterior
        self._actualizar_archivo()
        return False

    def salir(self) -> None:
        if self._confirmar_descartar():
            self.destroy()

    def destroy(self) -> None:
        # Cancelamos las tareas programadas con after() para que no se
        # ejecuten sobre una ventana que ya no existe.
        for tarea in self.tk.splitlist(self.tk.call("after", "info")):
            self.after_cancel(tarea)
        super().destroy()

    # ------------------------------------------------------------------
    # Compilación y resultados
    # ------------------------------------------------------------------

    def compilar(self) -> ResultadoCompilacion:
        """Ejecutamos todas las etapas y actualizamos cada vista."""
        if self.editor.edit_modified():
            self._al_modificar_editor()
        resultado = compilar(self.editor.get("1.0", "end-1c"), self.ruta_tabla)

        # Borramos lo que quedó de la compilación anterior.
        for tabla in (self.tabla_tokens, self.tabla_errores, self.tabla_producciones):
            tabla.delete(*tabla.get_children())
        for aviso in self.avisos_vacios.values():
            aviso.grid_remove()

        self._mostrar_tokens(resultado.tokens)
        self._mostrar_errores(resultado)
        self._mostrar_producciones(resultado)
        self.reporte_tabla = resultado.reporte_tabla
        if resultado.error_tabla is None:
            self._mostrar_tabla()
        else:
            # No mostramos la tabla anterior como si fuera de este programa.
            self.tabla_simbolos.delete(*self.tabla_simbolos.get_children())
            self.registros_tabla = []
            self.etiqueta_metricas.configure(
                text=f"Tabla no disponible: {resultado.error_tabla}"
            )
        self._mostrar_indicadores(resultado)
        self._mostrar_estado_general(resultado)

        if resultado.aceptado:
            self._seleccionar_resultado("producciones")
        else:
            self._seleccionar_resultado("errores")
        return resultado

    @staticmethod
    def _etiqueta_token(clasificacion: str) -> str:
        if clasificacion == PALABRA_RESERVADA:
            return "reservada"
        if clasificacion in (ENTERO, DECIMAL):
            return "numero"
        if clasificacion in (ASIGNACION, ARITMETICO, RELACIONAL):
            return "operador"
        if clasificacion in CLASIFICACIONES_INVALIDAS:
            return "error"
        return ""

    def _mostrar_tokens(self, tokens: list[Token]) -> None:
        for numero, token in enumerate(tokens, start=1):
            self.tabla_tokens.insert(
                "", "end",
                values=(
                    numero, token.lexema, token.clasificacion,
                    token.linea, token.columna,
                ),
                tags=(self._etiqueta_token(token.clasificacion),),
            )
        if not tokens:
            self._mostrar_aviso_vacio("tokens", "El código no contiene tokens.")

    def _mostrar_errores(self, resultado: ResultadoCompilacion) -> None:
        for error in resultado.errores_lexicos:
            token = error.token
            self.tabla_errores.insert(
                "", "end",
                values=("LÉXICO", token.linea, token.columna, token.lexema,
                        error.descripcion),
                tags=("error",),
            )
        for aviso in resultado.avisos:
            self.tabla_errores.insert(
                "", "end", values=("SINTÁCTICO", "—", "—", "", aviso),
                tags=("aviso",),
            )
        if resultado.sintaxis is not None and resultado.sintaxis.error is not None:
            error = resultado.sintaxis.error
            self.tabla_errores.insert(
                "", "end",
                values=("SINTÁCTICO", error.linea, error.columna, error.encontrado,
                        error.mensaje),
                tags=("error",),
            )
        if resultado.error_tabla is not None:
            self._registrar_error(
                "SISTEMA", f"No se pudo guardar la tabla: {resultado.error_tabla}"
            )
        if resultado.reporte_tabla is not None:
            for simbolo in resultado.reporte_tabla.no_almacenados:
                self._registrar_error(
                    "SISTEMA",
                    f"No se pudo almacenar el símbolo. {simbolo.motivo}",
                    simbolo.linea, simbolo.columna, simbolo.lexema,
                )
        if not self.tabla_errores.get_children():
            self._mostrar_aviso_vacio("errores", "No se detectaron errores.")

    def _mostrar_producciones(self, resultado: ResultadoCompilacion) -> None:
        """Mostramos el recorrido real del analizador, paso por paso."""
        sintaxis = resultado.sintaxis
        if sintaxis is None:
            self._mostrar_aviso_vacio(
                "producciones",
                "No hay producciones: primero corrige los errores léxicos.",
            )
            return
        for paso in sintaxis.pasos:
            token = paso.token
            lexema = token.lexema if token else "$ (fin)"
            posicion = f"{token.linea}:{token.columna}" if token else "—"
            if paso.produccion:
                valores = (
                    paso.orden, paso.variable,
                    f"{paso.produccion}.  {texto_produccion(paso.produccion)}",
                    lexema, posicion,
                )
                etiquetas = ()
            else:
                valores = (
                    paso.orden, "",
                    f"      ✓ se reconoce el terminal  {paso.terminal}",
                    lexema, posicion,
                )
                etiquetas = ("terminal",)
            self.tabla_producciones.insert("", "end", values=valores, tags=etiquetas)
        if sintaxis.aceptado:
            final = ("", "RESULTADO", "Programa aceptado: la entrada se derivó "
                     "completa desde S.", "", "")
            etiqueta = "aceptado"
        else:
            error = sintaxis.error
            final = ("", "RESULTADO", f"Programa rechazado: {error.mensaje}",
                     error.encontrado, f"{error.linea}:{error.columna}")
            etiqueta = "error"
        fila = self.tabla_producciones.insert("", "end", values=final, tags=(etiqueta,))
        self.tabla_producciones.see(fila)

    def _mostrar_aviso_vacio(self, clave: str, mensaje: str) -> None:
        aviso = self.avisos_vacios[clave]
        aviso.configure(text=mensaje)
        aviso.grid()
        aviso.lift()

    def _mostrar_indicadores(self, resultado: ResultadoCompilacion | None) -> None:
        """Mostramos el resultado de cada etapa con su propio color."""
        if resultado is None:
            textos = {
                "lexico": ("Léxico: —", "secundario"),
                "sintactico": ("Sintáctico: —", "secundario"),
                "tabla": ("Tabla: —", "secundario"),
            }
        else:
            if resultado.lexico_correcto:
                lexico = (f"Léxico: correcto ({len(resultado.tokens)} tokens)", "exito")
            else:
                lexico = (
                    f"Léxico: {len(resultado.errores_lexicos)} errores", "error"
                )
            if resultado.sintaxis is None:
                sintactico = ("Sintáctico: no realizado", "secundario")
            elif resultado.sintaxis.aceptado:
                sintactico = ("Sintáctico: aceptado", "exito")
            else:
                sintactico = ("Sintáctico: con error", "error")
            if resultado.tabla_correcta:
                tabla = ("Tabla: correcta", "exito")
            else:
                tabla = ("Tabla: error de almacenamiento", "error")
            textos = {"lexico": lexico, "sintactico": sintactico, "tabla": tabla}
        for clave, (texto, color) in textos.items():
            self.indicadores[clave].configure(text=texto, fg=self.COLOR[color])

    def _mostrar_estado_general(self, resultado: ResultadoCompilacion) -> None:
        if resultado.aceptado:
            texto, color = "●  Programa aceptado", "exito"
        elif not resultado.lexico_correcto:
            texto, color = "●  Programa rechazado: errores léxicos", "error"
        elif not resultado.sintaxis_correcta:
            texto, color = "●  Programa rechazado: error sintáctico", "error"
        else:
            texto, color = "●  Error de almacenamiento en la tabla de símbolos", "error"
        self.estado.configure(text=texto, fg=self.COLOR[color])

    def _registrar_error(
        self, etapa: str, descripcion: str, linea: int | None = None,
        columna: int | None = None, lexema: str = "",
    ) -> None:
        """Agregamos un error a la vista de errores y la mostramos."""
        self.tabla_errores.insert(
            "", "end",
            values=(
                etapa,
                linea if linea is not None else "—",
                columna if columna is not None else "—",
                lexema,
                descripcion,
            ),
            tags=("error",),
        )
        self.avisos_vacios["errores"].grid_remove()
        self._seleccionar_resultado("errores")
        self.estado.configure(text="●  Error del sistema", fg=self.COLOR["error"])

    def _error_inesperado(self, tipo, valor, rastreo) -> None:
        self._registrar_error("SISTEMA", f"Error inesperado: {valor}")
        messagebox.showerror("Error inesperado", str(valor), parent=self)

    # ------------------------------------------------------------------
    # Tabla de símbolos HASH
    # ------------------------------------------------------------------

    def _mostrar_tabla(self) -> None:
        """Leemos el archivo y mostramos los renglones en su posición física."""
        self.tabla_simbolos.delete(*self.tabla_simbolos.get_children())
        try:
            self.registros_tabla = leer_tabla(self.ruta_tabla)
        except (OSError, ErrorTablaSimbolos) as error:
            self.registros_tabla = []
            self.etiqueta_metricas.configure(text=f"Tabla no disponible: {error}")
            return

        for registro in self.registros_tabla:
            if registro.ocupado:
                self.tabla_simbolos.insert(
                    "", "end", iid=str(registro.renglon),
                    values=(
                        registro.renglon, registro.lexema, registro.tipo,
                        registro.hash_inicial, registro.colisiones,
                        registro.linea or "-", registro.columna or "-",
                    ),
                    tags=("colision",) if registro.colisiones else (),
                )
            elif self.mostrar_vacios.get():
                self.tabla_simbolos.insert(
                    "", "end", iid=str(registro.renglon),
                    values=(registro.renglon, "(vacío)", "", "", "", "", ""),
                    tags=("vacio",),
                )

        resumen = resumir(self.registros_tabla)
        duplicados = self.reporte_tabla.duplicados if self.reporte_tabla else "—"
        crecimientos = self.reporte_tabla.crecimientos if self.reporte_tabla else "—"
        self.etiqueta_metricas.configure(
            text=(
                f"Capacidad {resumen.capacidad}  ·  Ocupados {resumen.ocupados}  ·  "
                f"Libres {resumen.libres}  ·  Carga {resumen.factor_carga:.1%}  ·  "
                f"Registro {TAMANO_REGISTRO} bytes\n"
                f"Colisiones {resumen.colisiones} (en "
                f"{resumen.renglones_con_colision} símbolos)  ·  Duplicados "
                f"detectados {duplicados}  ·  Crecimientos {crecimientos}"
            )
        )

    def _seleccionar_renglon(self, renglon: int) -> None:
        if self.tabla_simbolos.exists(str(renglon)):
            self.tabla_simbolos.selection_set(str(renglon))
            self.tabla_simbolos.focus(str(renglon))
            self.tabla_simbolos.see(str(renglon))
        else:
            self.tabla_simbolos.selection_remove(*self.tabla_simbolos.selection())

    def _mostrar_detalle(self, texto: str, color: str) -> None:
        self.detalle_consulta.configure(text=texto, fg=self.COLOR[color])

    def _consultar_renglon(self, evento=None) -> None:
        """Leemos un renglón directo del archivo con seek()."""
        texto = self.entrada_renglon.get().strip()
        if not texto.isdigit() or not texto.isascii():
            self._mostrar_detalle("Escribe un número de renglón válido.", "dorado")
            return
        renglon = int(texto)
        try:
            registro = consultar_renglon(renglon, self.ruta_tabla)
        except (ValueError, IndexError) as error:
            self._mostrar_detalle(str(error), "dorado")
            return
        except (OSError, ErrorTablaSimbolos) as error:
            self._mostrar_detalle(f"No se pudo leer el renglón: {error}", "error")
            return

        inicio = posicion_en_bytes(renglon)
        acceso = (
            f"Renglón {renglon}: seek({inicio}) y read({TAMANO_REGISTRO}) "
            f"→ bytes {inicio} a {inicio + TAMANO_REGISTRO - 1}. "
        )
        if registro.ocupado:
            self._mostrar_detalle(
                acceso + f"Contiene '{registro.lexema}' ({registro.tipo}), hash "
                f"{registro.hash_inicial}, {registro.colisiones} colisiones.",
                "acento",
            )
        else:
            self._mostrar_detalle(acceso + "El renglón está vacío.", "secundario")
        self._seleccionar_renglon(renglon)

    def _buscar_token(self, evento=None) -> None:
        """Buscamos un token siguiendo la misma secuencia de doble hashing."""
        tokens = analizar_codigo(self.entrada_token.get())
        if len(tokens) != 1 or tokens[0].clasificacion in CLASIFICACIONES_INVALIDAS:
            self._mostrar_detalle("Escribe un solo token válido de GENESIS.", "dorado")
            return
        token = tokens[0]
        try:
            busqueda = buscar_simbolo(token.lexema, token.clasificacion, self.ruta_tabla)
        except (OSError, ErrorTablaSimbolos) as error:
            self._mostrar_detalle(f"No se pudo buscar el token: {error}", "error")
            return

        recorrido = " → ".join(str(renglon) for renglon in busqueda.sondeos)
        texto = (
            f"'{token.lexema}' ({token.clasificacion}): h1 = renglón "
            f"{busqueda.hash_inicial}, h2 = {busqueda.hash_secundario}. "
            f"Renglones revisados: {recorrido}. "
        )
        if busqueda.encontrado:
            colisiones = len(busqueda.sondeos) - 1
            self._mostrar_detalle(
                texto + f"Encontrado en el renglón {busqueda.renglon} "
                f"({colisiones} colisiones).",
                "acento",
            )
            self._seleccionar_renglon(busqueda.renglon)
        else:
            self._mostrar_detalle(
                texto + "No está en la tabla; el recorrido terminó en un renglón "
                "vacío.",
                "secundario",
            )
            self._seleccionar_renglon(0)

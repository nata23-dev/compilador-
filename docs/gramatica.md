# Gramática libre de contexto de GENESIS

Este documento contiene la gramática definitiva que reconoce nuestro analizador sintáctico. Las producciones están escritas en el mismo orden y con la misma numeración que `genesis/gramatica.py`; la pestaña PRODUCCIONES de la interfaz muestra esos números durante el análisis.

## 1. Definición formal

GLC = (V, Σ, R, S)

**V (24 variables)**

| Variable | Qué representa |
|---|---|
| S | Programa completo: un ecosistema |
| CUERPO | Lista (posiblemente vacía) de elementos del ecosistema |
| ELEMENTO | Un hábitat, una especie, una declaración o una instrucción |
| HABITAT | Definición de un hábitat con sus propiedades |
| ESPECIE | Definición de una especie con sus propiedades |
| PROPIEDADES | Lista (posiblemente vacía) de propiedades `nombre := expresión;` |
| DECLARACION | Declaración de una variable con su tipo |
| TIPO | Tipo de dato: `entero` o `decimal` |
| BLOQUE | Lista (posiblemente vacía) de instrucciones dentro de llaves |
| INSTRUCCION | Asignación, decisión, repetición, evolución u operación |
| ASIGNACION | `id := expresión ;` |
| DECISION | Estructura `si` con su bloque |
| ALTERNATIVA | Parte `sino` opcional de una decisión |
| REPETICION | Estructura `mientras` |
| EVOLUCION | Estructura `evolucionar n ciclos` |
| OPERACION | Operaciones originales: `mutar`, `seleccionar`, `reproducir`, `observar` |
| CONDICION | Comparación entre dos expresiones |
| RELACIONAL | Operador relacional |
| EXPRESION | Expresión aritmética (nivel de suma y resta) |
| RESTO_EXPRESION | Sumas y restas que siguen al primer término |
| TERMINO | Término (nivel de multiplicación y división) |
| RESTO_TERMINO | Multiplicaciones y divisiones que siguen al primer factor |
| FACTOR | Identificador, número o expresión entre paréntesis |
| NUMERO | Número entero o decimal |

**Σ (35 terminales)**

- Palabras reservadas (16): `ecosistema habitat especie evolucionar ciclos mutar tasa seleccionar por reproducir observar entero decimal si sino mientras`
- Operadores (11): `:=  +  -  *  /  ==  !=  <  >  <=  >=`
- Separadores (5): `{  }  (  )  ;`
- Categorías léxicas (3): `id` (token IDENTIFICADOR), `num_entero` (token ENTERO), `num_decimal` (token DECIMAL)

Cada palabra reservada, operador y separador es el terminal de su propio lexema. Los tokens con error léxico no son terminales: si existen, no realizamos el análisis sintáctico.

**S** es el símbolo inicial. λ representa la cadena vacía.

## 2. Producciones (R)

```text
 1.  S → ecosistema id { CUERPO }
 2.  CUERPO → ELEMENTO CUERPO
 3.  CUERPO → λ
 4.  ELEMENTO → HABITAT
 5.  ELEMENTO → ESPECIE
 6.  ELEMENTO → DECLARACION
 7.  ELEMENTO → INSTRUCCION
 8.  HABITAT → habitat id { PROPIEDADES }
 9.  ESPECIE → especie id { PROPIEDADES }
10.  PROPIEDADES → ASIGNACION PROPIEDADES
11.  PROPIEDADES → λ
12.  DECLARACION → TIPO id ;
13.  TIPO → entero
14.  TIPO → decimal
15.  BLOQUE → INSTRUCCION BLOQUE
16.  BLOQUE → λ
17.  INSTRUCCION → ASIGNACION
18.  INSTRUCCION → DECISION
19.  INSTRUCCION → REPETICION
20.  INSTRUCCION → EVOLUCION
21.  INSTRUCCION → OPERACION
22.  ASIGNACION → id := EXPRESION ;
23.  DECISION → si ( CONDICION ) { BLOQUE } ALTERNATIVA
24.  ALTERNATIVA → sino { BLOQUE }
25.  ALTERNATIVA → λ
26.  REPETICION → mientras ( CONDICION ) { BLOQUE }
27.  EVOLUCION → evolucionar num_entero ciclos { BLOQUE }
28.  OPERACION → mutar id id tasa NUMERO ;
29.  OPERACION → seleccionar id por id ;
30.  OPERACION → reproducir id ;
31.  OPERACION → observar id ;
32.  CONDICION → EXPRESION RELACIONAL EXPRESION
33.  RELACIONAL → ==
34.  RELACIONAL → !=
35.  RELACIONAL → <
36.  RELACIONAL → >
37.  RELACIONAL → <=
38.  RELACIONAL → >=
39.  EXPRESION → TERMINO RESTO_EXPRESION
40.  RESTO_EXPRESION → + TERMINO RESTO_EXPRESION
41.  RESTO_EXPRESION → - TERMINO RESTO_EXPRESION
42.  RESTO_EXPRESION → λ
43.  TERMINO → FACTOR RESTO_TERMINO
44.  RESTO_TERMINO → * FACTOR RESTO_TERMINO
45.  RESTO_TERMINO → / FACTOR RESTO_TERMINO
46.  RESTO_TERMINO → λ
47.  FACTOR → ( EXPRESION )
48.  FACTOR → id
49.  FACTOR → NUMERO
50.  NUMERO → num_entero
51.  NUMERO → num_decimal
```

## 3. Qué puede ir dentro de cada bloque

| Bloque | Contenido permitido |
|---|---|
| `ecosistema id { }` | Hábitats, especies, declaraciones e instrucciones, en cualquier orden |
| `habitat id { }` y `especie id { }` | Solo propiedades: `nombre := expresión;` |
| `si`, `sino`, `mientras`, `evolucionar` | Solo instrucciones (asignaciones, decisiones, repeticiones, evoluciones y operaciones). No se permiten declaraciones, hábitats ni especies |

Todos los bloques pueden estar vacíos y las instrucciones pueden anidarse (por ejemplo un `si` dentro de un `mientras` dentro de un `evolucionar`). El analizador acepta como máximo 100 niveles de bloques o paréntesis anidados.

## 4. Precedencia y restricciones

1. Paréntesis (FACTOR → ( EXPRESION )).
2. Multiplicación y división (RESTO_TERMINO).
3. Suma y resta (RESTO_EXPRESION).
4. Comparación relacional (CONDICION), solo una por condición.

Cuanto más abajo está la variable en la cadena EXPRESION → TERMINO → FACTOR, mayor es su precedencia: en `2 + 3 * y` el `3 * y` queda dentro de un TERMINO antes de sumarse. Las operaciones del mismo nivel forman una lista que se lee de izquierda a derecha.

Restricciones del lenguaje:

- No hay operadores unarios: `-5` no es válido; se escribe `0 - 5`.
- La condición compara exactamente dos expresiones; no hay operadores lógicos (y, o).
- Los paréntesis agrupan expresiones aritméticas, no condiciones: `si ((x + 1) > 2)` es válido, `si ((x > 2))` no.
- La cantidad de ciclos de `evolucionar` es un número entero; la tasa de `mutar` es un número entero o decimal.
- `sino` es opcional y solo puede aparecer justo después del bloque de un `si`.
- Las palabras reservadas distinguen mayúsculas y minúsculas: `Si` es un identificador.
- El análisis es léxico y sintáctico; no comprobamos tipos ni que las variables estén declaradas.

## 5. Preparación para LL(1)

**Recursividad izquierda.** La forma natural de las expresiones, `EXPRESION → EXPRESION + TERMINO` y `TERMINO → TERMINO * FACTOR`, es recursiva por la izquierda y haría que un analizador descendente se llamara a sí mismo sin consumir tokens. La eliminamos con la transformación A → A α | β ⇒ A → β A', A' → α A' | λ:

```text
EXPRESION → EXPRESION + TERMINO | TERMINO
⇒ EXPRESION → TERMINO RESTO_EXPRESION
  RESTO_EXPRESION → + TERMINO RESTO_EXPRESION | λ
```

**Factorización.** Una decisión con y sin `sino` comparte el prefijo `si ( CONDICION ) { BLOQUE }`. Lo factorizamos en DECISION y dejamos la parte opcional en ALTERNATIVA (producciones 23 a 25). Gracias a las llaves obligatorias no existe el problema del "sino colgante".

## 6. Conjuntos PRIMERO y SIGUIENTE

Para abreviar usamos:

- P_INS = { id, si, mientras, evolucionar, mutar, seleccionar, reproducir, observar }
- P_ELE = P_INS ∪ { habitat, especie, entero, decimal }
- REL = { ==, !=, <, >, <=, >= }
- NUM = { num_entero, num_decimal }

| Variable | PRIMERO | SIGUIENTE |
|---|---|---|
| S | ecosistema | $ |
| CUERPO | P_ELE, λ | } |
| ELEMENTO | P_ELE | P_ELE, } |
| HABITAT | habitat | P_ELE, } |
| ESPECIE | especie | P_ELE, } |
| PROPIEDADES | id, λ | } |
| DECLARACION | entero, decimal | P_ELE, } |
| TIPO | entero, decimal | id |
| BLOQUE | P_INS, λ | } |
| INSTRUCCION | P_INS | P_ELE, } |
| ASIGNACION | id | P_ELE, } |
| DECISION | si | P_ELE, } |
| ALTERNATIVA | sino, λ | P_ELE, } |
| REPETICION | mientras | P_ELE, } |
| EVOLUCION | evolucionar | P_ELE, } |
| OPERACION | mutar, seleccionar, reproducir, observar | P_ELE, } |
| CONDICION | (, id, NUM | ) |
| RELACIONAL | REL | (, id, NUM |
| EXPRESION | (, id, NUM | ;, ), REL |
| RESTO_EXPRESION | +, -, λ | ;, ), REL |
| TERMINO | (, id, NUM | +, -, ;, ), REL |
| RESTO_TERMINO | *, /, λ | +, -, ;, ), REL |
| FACTOR | (, id, NUM | *, /, +, -, ;, ), REL |
| NUMERO | NUM | *, /, +, -, ;, ), REL |

## 7. Verificación

- **Sin conflictos LL(1).** Para cada variable, los PRIMERO de sus alternativas son disjuntos, y en cada producción λ el SIGUIENTE no comparte terminales con las otras alternativas. Por ejemplo, SIGUIENTE(ALTERNATIVA) no contiene `sino`, y SIGUIENTE(RESTO_TERMINO) no contiene `*` ni `/`. La tabla predictiva se llena sin celdas repetidas.
- **No ambigua.** Toda gramática LL(1) es no ambigua: con un solo token de anticipación siempre hay como máximo una producción posible.
- **Alcanzables y productivas.** Las 24 variables se alcanzan desde S y todas derivan alguna cadena de terminales.
- **Terminales y tokens.** Los 35 terminales coinciden con las palabras reservadas, operadores, separadores y categorías que produce el analizador léxico.

Estas comprobaciones están automatizadas en `pruebas/test_gramatica.py`, que calcula los conjuntos con `pruebas/analisis_gramatica.py` y además compara la lista de producciones de este documento con `genesis/gramatica.py`.

## 8. Ejemplo de derivación por la izquierda

Programa: `ecosistema eden { x := 2 + 3 * y; }`

Tokens: `ecosistema id { id := num_entero + num_entero * id ; }`

```text
S
⇒ ecosistema id { CUERPO }                                                     (1)
⇒ ecosistema id { ELEMENTO CUERPO }                                            (2)
⇒ ecosistema id { INSTRUCCION CUERPO }                                         (7)
⇒ ecosistema id { ASIGNACION CUERPO }                                          (17)
⇒ ecosistema id { id := EXPRESION ; CUERPO }                                   (22)
⇒ ecosistema id { id := TERMINO RESTO_EXPRESION ; CUERPO }                     (39)
⇒ ecosistema id { id := FACTOR RESTO_TERMINO RESTO_EXPRESION ; CUERPO }        (43)
⇒ ecosistema id { id := NUMERO RESTO_TERMINO RESTO_EXPRESION ; CUERPO }        (49)
⇒ ecosistema id { id := num_entero RESTO_TERMINO RESTO_EXPRESION ; CUERPO }    (50)
⇒ ecosistema id { id := num_entero RESTO_EXPRESION ; CUERPO }                  (46)
⇒ ecosistema id { id := num_entero + TERMINO RESTO_EXPRESION ; CUERPO }        (40)
⇒ ecosistema id { id := num_entero + FACTOR RESTO_TERMINO RESTO_EXPRESION ; CUERPO }        (43)
⇒ ecosistema id { id := num_entero + NUMERO RESTO_TERMINO RESTO_EXPRESION ; CUERPO }        (49)
⇒ ecosistema id { id := num_entero + num_entero RESTO_TERMINO RESTO_EXPRESION ; CUERPO }    (50)
⇒ ecosistema id { id := num_entero + num_entero * FACTOR RESTO_TERMINO RESTO_EXPRESION ; CUERPO }  (44)
⇒ ecosistema id { id := num_entero + num_entero * id RESTO_TERMINO RESTO_EXPRESION ; CUERPO }      (48)
⇒ ecosistema id { id := num_entero + num_entero * id RESTO_EXPRESION ; CUERPO }    (46)
⇒ ecosistema id { id := num_entero + num_entero * id ; CUERPO }                    (42)
⇒ ecosistema id { id := num_entero + num_entero * id ; }                           (3)
```

Es exactamente la secuencia de producciones que aparece en la pestaña PRODUCCIONES al compilar este programa.

**Árbol de derivación** de la asignación (se ve que `3 * y` forma un TERMINO completo antes de la suma):

```text
ASIGNACION
├── id (x)
├── :=
├── EXPRESION
│   ├── TERMINO
│   │   ├── FACTOR ── NUMERO ── num_entero (2)
│   │   └── RESTO_TERMINO ── λ
│   └── RESTO_EXPRESION
│       ├── +
│       ├── TERMINO
│       │   ├── FACTOR ── NUMERO ── num_entero (3)
│       │   └── RESTO_TERMINO
│       │       ├── *
│       │       ├── FACTOR ── id (y)
│       │       └── RESTO_TERMINO ── λ
│       └── RESTO_EXPRESION ── λ
└── ;
```

**Árbol de una decisión con `sino`:** `si (x < 10) { x := x + 1; } sino { observar x; }`

```text
DECISION
├── si
├── (
├── CONDICION
│   ├── EXPRESION ── TERMINO ── FACTOR ── id (x)       (los RESTO_… derivan λ)
│   ├── RELACIONAL ── <
│   └── EXPRESION ── TERMINO ── FACTOR ── NUMERO ── num_entero (10)
├── )
├── {
├── BLOQUE
│   ├── INSTRUCCION ── ASIGNACION (x := x + 1 ;)
│   └── BLOQUE ── λ
├── }
└── ALTERNATIVA
    ├── sino
    ├── {
    ├── BLOQUE
    │   ├── INSTRUCCION ── OPERACION (observar id ;)
    │   └── BLOQUE ── λ
    └── }
```

## 9. Correspondencia con el analizador

En `genesis/analizador_sintactico.py` cada variable tiene una función con su nombre en minúsculas (`programa` para S, `cuerpo`, `elemento`, …, `numero`). Cada función revisa el token actual, registra el número de la producción que eligió y reconoce sus símbolos en orden. Las listas recursivas por la derecha (producciones 2, 10, 15, 40, 41, 44 y 45) se implementan con un ciclo `while`: cada vuelta registra una aplicación de la producción recursiva y, al terminar, se registra la producción λ correspondiente. La prueba `test_recorrido_es_derivacion_por_la_izquierda` comprueba con una pila que cada recorrido registrado es una derivación válida de la gramática, y que cada producción elegida coincide con la tabla predictiva LL(1).

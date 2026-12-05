# Tabla de símbolos HASH y acceso aleatorio en GENESIS

En este documento explicamos cómo diseñamos e implementamos la tabla de símbolos de GENESIS en `genesis/tabla_simbolos.py`.

## 1. ¿Por qué necesitamos una tabla de símbolos y qué es una función HASH?

Durante el análisis léxico reconocemos palabras reservadas, identificadores, números, operadores y separadores. Necesitamos guardar los símbolos únicos en una tabla de símbolos para consultar su tipo, evitar duplicados y registrar la línea y columna de su primera aparición.

Una **función HASH** transforma un lexema (una cadena de texto) en un número entero dentro del rango de renglones de la tabla. De esta forma podemos ir casi directamente a la posición que le corresponde al símbolo en lugar de recorrer todo el archivo desde el principio cada vez que insertamos o buscamos un token.

Nuestra función es **determinista**: calcula el resultado a partir de los bytes UTF-8 del lexema y no usa el `hash()` interno de Python (que cambia entre ejecuciones). Así el mismo lexema siempre produce el mismo renglón inicial para una capacidad dada.

## 2. Algoritmo polinomial y capacidad inicial

Para calcular el renglón inicial usamos una función HASH polinomial por acumulación (regla de Horner):

```text
h₀ = 0
hₖ = (B · hₖ₋₁ + cₖ) mod M     para cada byte cₖ del lexema en UTF-8
h₁(lexema) = hₙ + 1             (renglón entre 1 y M)
```

Significado de las variables:

- **B = 31**: base polinomial (número primo impar que mezcla la posición de cada carácter).
- **cₖ**: valor numérico (0 a 255) del k-ésimo byte UTF-8 del lexema.
- **M**: capacidad actual de la tabla (cantidad total de renglones del archivo).
- **h₁**: renglón inicial calculado (numerado desde 1 para mostrarlo igual que en la interfaz).

Elegimos una **capacidad inicial M = 53** por dos motivos:

1. **M debe ser un número primo** para reducir agrupamientos con patrones regulares y garantizar que el doble hashing recorra toda la tabla sin quedar atrapado en ciclos cortos.
2. **M no puede ser 31 ni múltiplo de 31.** Comprobamos que si `M = 31` con base `B = 31`, entonces `31 mod 31 = 0` y la fórmula colapsa a `cₙ mod 31`, dependiendo únicamente del último byte del lexema (por ejemplo, `"a"`, `"ba"`, `"ecosistema"`, `"luminosa"` y `"tasa"` caen todas en el renglón 5). Con `M = 53`, la base 31 y la capacidad son coprimos y todos los bytes influyen en el resultado.

## 3. Gestión de colisiones mediante doble hashing

Dos símbolos distintos pueden producir el mismo renglón inicial (colisión). Para resolverlo usamos direccionamiento abierto con **doble hashing**: cuando un renglón ya está ocupado por otro símbolo, avanzamos con un salto propio de cada lexema:

```text
s₀ = 0
sₖ = (37 · sₖ₋₁ + cₖ) mod (M − 1)
h₂(lexema) = sₙ + 1                    (salto entre 1 y M − 1)

p(i) = ((h₁ − 1) + i · h₂) mod M + 1   para i = 0, 1, ..., M − 1
```

Como `M` siempre es primo y `1 ≤ h₂ ≤ M − 1`, el máximo común divisor entre `h₂` y `M` es 1. Eso garantiza que la secuencia `p(0), p(1), ..., p(M − 1)` visita exactamente una vez los `M` renglones de la tabla y que toda búsqueda termina en un número finito de pasos.

Al buscar o insertar distinguimos cuatro conceptos:

- **Colisión inicial:** dos símbolos distintos comparten el mismo `h₁`.
- **Colisiones durante el sondeo:** cantidad de renglones ocupados por otros símbolos que tuvimos que saltar antes de encontrar un renglón libre (si el símbolo se insertó en el intento `i`, tuvo `i` colisiones y realizó `i + 1` intentos).
- **Duplicado:** el lexema con el mismo tipo ya estaba en la tabla; no se inserta de nuevo y se conserva su primera aparición.
- **Posición final:** el renglón físico `p(i)` donde quedó almacenado el registro.

## 4. Archivo binario de acceso aleatorio y crecimiento

La tabla vive directamente en un archivo binario (`datos/Tabla de símbolos`) compuesto únicamente por `M` registros fijos de **300 bytes** en formato little-endian (`<IB3x244s32sIIII`):

| Bytes | Campo | Descripción |
|---|---|---|
| 0 – 3 | `renglón` (u32) | Número de renglón físico (de 1 a M) |
| 4 | `estado` (u8) | `0` = vacío, `1` = ocupado |
| 5 – 7 | relleno | 3 bytes de alineación |
| 8 – 251 | `lexema` (244 B) | Texto UTF-8 completado con bytes nulos |
| 252 – 283 | `tipo` (32 B) | Clasificación del token en UTF-8 |
| 284 – 287 | `hash_inicial` (u32) | Renglón `h₁` calculado por la función HASH |
| 288 – 291 | `colisiones` (u32) | Cantidad de colisiones al insertarse |
| 292 – 295 | `linea` (u32) | Línea de la primera aparición (`0` si es precargada) |
| 296 – 299 | `columna` (u32) | Columna de la primera aparición |

Para leer o escribir directamente el renglón `r` sin recorrer el archivo completo aplicamos la fórmula de acceso aleatorio:

```text
desplazamiento = (r − 1) × 300 bytes
archivo.seek((r − 1) * 300)
```

No acumulamos primero los símbolos en un diccionario en memoria para escribirlos al final: cada búsqueda e inserción de `TablaHash` lee y escribe directamente sobre el archivo mediante `seek()`.

Cuando una inserción haría superar el **factor de carga máximo de 0.7** (`ocupados + 1 > 0.7 × M`), hacemos crecer la tabla:

1. Calculamos una nueva capacidad prima `M' = siguiente_primo(2 · M + 1)` (por ejemplo, de 53 pasa a 107, y de 107 a 223).
2. Creamos un archivo temporal con `M'` renglones vacíos.
3. Reinsertamos todos los símbolos ocupados recalculando su `h₁` y `h₂` con el nuevo `M'`.
4. Al terminar la compilación sin errores, reemplazamos el archivo destino con `os.replace()`. Si ocurre un error a mitad del proceso, el archivo anterior permanece intacto.

## 5. Ejemplo numérico real de una colisión

En `ejemplos/validos/11_colisiones_hash.gen` la tabla se mantiene en `M = 53` (32 símbolos ocupados, factor de carga 60.4 %). Tanto `"lobo"` como `"sapo"` producen `h₁ = 15`:

- `"lobo"` (bytes ASCII `108, 111, 98, 111`):
  - `(31·0 + 108) mod 53 = 2`
  - `(31·2 + 111) mod 53 = 14`
  - `(31·14 + 98) mod 53 = 2`
  - `(31·2 + 111) mod 53 = 14` → `h₁ = 14 + 1 = 15`.
  - Como el renglón 15 está libre, `"lobo"` se guarda ahí en 1 intento (`0` colisiones, `seek(4200)`).

- `"sapo"` (bytes ASCII `115, 97, 112, 111`):
  - `(31·0 + 115) mod 53 = 9`
  - `(31·9 + 97) mod 53 = 5`
  - `(31·5 + 112) mod 53 = 2`
  - `(31·2 + 111) mod 53 = 14` → `h₁ = 14 + 1 = 15` (colisión inicial con `"lobo"`).
  - Calculamos su salto con base 37 módulo 52: `h₂("sapo") = 32`.
  - Secuencia de sondeo `p(i) = (14 + i · 32) mod 53 + 1`:
    - `i = 0`: renglón **15** (ocupado por `"lobo"`).
    - `i = 1`: renglón **47** (ocupado por `"habitat"`).
    - `i = 2`: renglón **26** (ocupado por `"decimal"`).
    - `i = 3`: renglón **5** (ocupado por `":="`).
    - `i = 4`: renglón **37** (libre).
  - `"sapo"` se guarda en el renglón **37** (`seek(10800)`) después de 5 intentos y **4 colisiones**.

## 6. Resultados experimentales y comparación honesta

Comparamos nuestra función polinomial (base 31) contra una función basada únicamente en la suma de códigos de bytes (`sum(bytes) mod M + 1`), usando los símbolos reales de GENESIS y un conjunto de anagramas.

### Anagramas (`amor`, `roma`, `mora`, `ramo`)

| Capacidad (M) | Suma simple (posiciones distintas) | Polinomial base 31 (posiciones distintas) |
|---|---|---|
| M = 53 | 1 (todas caen en renglón 8) | 4 (renglones 34, 1, 25, 23) |
| M = 107 | 1 (todas caen en renglón 4) | 4 (renglones 106, 39, 76, 81) |

La suma simple ignora el orden de las letras, por lo que cualquier anagrama colisiona de inmediato. La función polinomial pondera cada byte según su posición y separa las cuatro palabras.

### Símbolos reales de GENESIS

| Conjunto probado | Símbolos únicos | Capacidad (M) | Colisiones iniciales (polinomial) | Colisiones iniciales (suma simple) | Colisiones de sondeo (polinomial) |
|---|---:|---:|---:|---:|---:|
| `10_demostracion.gen` | 49 | 107 | 9 | 11 | 10 (en 9 símbolos) |
| `11_colisiones_hash.gen` | 32 | 53 | 8 | 8 | 18 (en 9 símbolos) |
| Todos los ejemplos válidos + reservadas | 87 | 53 | 45 | 45 | — |
| Todos los ejemplos válidos + reservadas | 87 | 107 | 24 | 31 | — |
| Todos los ejemplos válidos + reservadas | 87 | 223 | 18 | 19 | — |

### Ventajas y limitaciones

- **Ventajas:** nuestra función polinomial es rápida, determinista, distingue el orden de los caracteres (evitando colisiones triviales en anagramas o identificadores cortos similares) y, combinada con doble hashing y factor de carga ≤ 0.7, mantiene búsquedas cortas y garantiza que nunca ocurran ciclos infinitos.
- **Limitaciones:** ninguna función HASH elimina por completo las colisiones (principio del palomar y efecto cumpleaños). Con vocabularios pequeños y tablas moderadas (como `M = 53`), la suma simple y la polinomial producen cantidades parecidas de colisiones iniciales; la ventaja de la polinomial se nota más al distinguir permutaciones y al crecer la tabla (`M = 107`). Además, al aumentar `M` debemos reconstruir el archivo completo porque las posiciones dependen de `M`.

## 7. Referencias

- Cormen, T. H., Leiserson, C. E., Rivest, R. L., y Stein, C. *Introduction to Algorithms* (3.ª ed.). MIT Press, 2009. Capítulo 11 (Hash Tables: funciones hash y direccionamiento abierto con doble hashing).
- Knuth, D. E. *The Art of Computer Programming, Volume 3: Sorting and Searching* (2.ª ed.). Addison-Wesley, 1998. Sección 6.4 (Hashing).
- Aho, A. V., Lam, M. S., Sethi, R., y Ullman, J. D. *Compilers: Principles, Techniques, and Tools* (2.ª ed.). Addison-Wesley, 2006. Sección 2.7 (Symbol Tables).

# Compilador GENESIS

Desarrollamos GENESIS como un lenguaje de programación académico orientado a representar ecosistemas, especies y procesos de evolución artificial para la materia de Lenguajes y Autómatas I. Nuestro compilador realiza únicamente reconocimiento léxico y sintáctico; no ejecuta simulaciones biológicas ni genera código máquina.

## Qué reconoce el lenguaje

GENESIS permite definir un `ecosistema` con bloques de `habitat` y `especie`, declaraciones de variables (`entero` y `decimal`), asignaciones con expresiones aritméticas (`:=`, `+`, `-`, `*`, `/`), estructuras de decisión (`si` y `sino` opcional con operadores relacionales), ciclos de repetición (`mientras`), bloques `evolucionar` y operaciones del dominio (`mutar`, `seleccionar`, `reproducir` y `observar`).

## Cómo funciona nuestro compilador

- **Análisis léxico:** recorremos el código carácter por carácter para separar los lexemas y validamos los identificadores, enteros y decimales mediante autómatas finitos deterministas (AFD) implementados con tablas de transición explícitas.
- **Tabla de símbolos HASH:** almacenamos los símbolos únicos en un archivo binario de acceso aleatorio con registros fijos de 300 bytes. Calculamos el renglón inicial con una función HASH polinomial determinista (base 31), resolvemos las colisiones con doble hashing, accedemos directamente a cada registro con `seek()` y reconstruimos la tabla en un archivo temporal cuando va a superar un factor de carga de 0.7.
- **Análisis sintáctico:** diseñamos una gramática libre de contexto LL(1) y construimos un analizador descendente recursivo con una función por variable gramatical. Durante la compilación registramos cada producción aplicada y cada terminal reconocido, y nos detenemos al encontrar el primer error sintáctico indicando su línea y columna.

## Ejecución y pruebas

El proyecto utiliza únicamente la biblioteca estándar de Python 3 con Tkinter (sin dependencias externas).

Para abrir la interfaz gráfica (donde podemos editar programas, compilar con `F5`, revisar tokens, errores, producciones y consultar registros o buscar símbolos con HASH):

```powershell
py main.py
```

Para ejecutar todas las pruebas automatizadas:

```powershell
py -m unittest
```

## Ejemplos y documentación

- Programas válidos de prueba (incluyendo `10_demostracion.gen` y `11_colisiones_hash.gen`): `ejemplos/validos/`
- Programas con errores léxicos y sintácticos: `ejemplos/invalidos/`
- Gramática libre de contexto, conjuntos PRIMERO y SIGUIENTE y derivaciones: `docs/gramatica.md`
- Diseño de la tabla de símbolos, función HASH, colisiones y experimentos: `docs/tabla_hash.md`

# IdentifyFibers 1.0.1

**Español** · [Português](README.pt-BR.md) · [English](README.md)

Mida las trayectorias de fibras en imágenes 2D y volúmenes 3D calibrados con **CellProfiler 4.2.8**. Cada fibra aceptada tiene una línea central para medir el recorrido y una región exclusiva para cuantificar la señal.

[Descargar solo el plugin](docs/downloads/IdentifyFibers-1.0.1-Plugin.zip) · [manual en GitHub](docs/manual.es.md) · [v1.0.1](RELEASE.md) · [CITATION.cff](CITATION.cff)

Esta versión aplica filtros de imagen, perfiles de intensidad y reglas geométricas. Funciona localmente con las bibliotecas de CellProfiler, sin modelos entrenados, instalaciones adicionales ni MATLAB. Puede recibir un mapa externo. Para evitar el aprendizaje automático en todas las etapas, utilice el canal original o una máscara obtenida mediante umbralización.

**Manual interactivo.** Después de extraer el paquete completo, abra `docs/index.es.html` en el navegador. Consulte también el [manual en GitHub](docs/manual.es.md).

![Imagen de colágeno con las regiones en color, las líneas centrales y la tabla de medidas en CellProfiler](docs/assets/representative.png)

*Cómo leer la figura.* Elija una fibra en la imagen original y siga la línea de color en **Centerlines**. Para medir la longitud, compruebe si la línea llega a ambos extremos. Para medir la intensidad, revise en **Fiber regions** si la región incluye parte de la fibra vecina. La captura muestra un campo con 79 objetos. Los ejemplos siguientes usan otras imágenes.

## Instale el plugin

1. Descomprima el ZIP. En la carpeta `active_plugins`, mantenga juntos el archivo `identifyfibers.py` y la carpeta completa `identifyfibers_engine`.
2. En las preferencias de CellProfiler, seleccione esa carpeta en **Plugins Directory** y reinicie el programa.
3. Busque **IdentifyFibers** en **Object Processing**. Si ya usa otros plugins, copie ambos elementos en la carpeta que utiliza para ellos. Guarde la versión anterior en otro lugar.

## Haga una primera prueba

Abra uno de los pipelines y añada al módulo **Images** solo **la imagen de la misma fila**. Elija una carpeta de salida vacía, revise la superposición en **Test Mode** y use **Analyze Images** para generar los archivos CSV.

| Quiero probar | Pipeline | Imagen | Resultado de referencia |
|---|---|---|---|
| Una imagen 2D | [Fiber2D_demo.cppipe](demo/Fiber2D_demo.cppipe) | [2B_D9_ROI2.tif](tests/fixtures/2B_D9_ROI2.tif) | 105 objetos, longitud media de la línea central de 45,502 px en Linux |
| Dos fibras próximas | [Fiber2D_contact.cppipe](demo/Fiber2D_contact.cppipe) | [Approach.tif](examples/Contact/input/Approach.tif) | 2 trayectorias revisadas |
| Una pila Z | [Fiber3D_demo.cppipe](demo/Fiber3D_demo.cppipe) | [fiber_phantom.ome.tif](demo/fiber_phantom.ome.tif) | 3 trayectorias de 19,25, 20,50 y 23,68 µm |

Estos valores sirven para comprobar la instalación. Antes de analizar su propia imagen, mida la anchura de una fibra aislada. En 3D, compruebe también el tamaño del píxel y la distancia entre planos Z. La calibración del ejemplo corresponde a la pila de demostración.

[Umbral en 2D](docs/manual.es.md#2-elija-la-escala-y-el-umbral-en-2d) · [Calibración 3D](docs/manual.es.md#3-calibre-una-pila-z) · [Solución de problemas](docs/manual.es.md#5-corrija-el-problema-que-observa) · [Columnas del CSV](docs/manual.es.md#6-elija-la-medida-que-responde-a-su-pregunta) · [Cómo citar los modos de histéresis](docs/manual.es.md#cómo-citar-los-modos-de-histéresis)

## Elija un método

| Elija un método | Empiece con | Ejemplo para revisar |
|---|---|---|
| Colágeno denso o haces | Ridge hysteresis | [2D](examples/Contact/README.md) |
| Fibras paralelas próximas | Ridge + transverse support | [Comparar](examples/Checks/README.md) |
| Microtúbulos dispersos o cruces | Coherence hysteresis · Oriented tracks | [IRM](examples/Tracks/README.md) |
| Curva con señal débil en una pila Z | Sato + ridge hysteresis · Sato + continuity | [3D](examples/Review3D/Inspect.html) |

Revise la señal original en planos consecutivos. Dos líneas centrales pueden cruzarse aunque cada píxel etiquetado pertenezca a una sola región. Aún debe comprobar la identidad biológica de cada fibra.

## ¿Qué columna debo usar?

| Pregunta | Imagen 2D | Volumen 3D |
|---|---|---|
| ¿Cuánto mide la fibra si sigo su curvatura? | `Fiber_CenterlineLength` en px | `Fiber3D_PathLength_um` en µm |
| ¿Cuál es la anchura aparente media? | `Fiber_WidthMean` en px | `Fiber3D_ApparentWidth_um` en µm |
| ¿Cuál es la intensidad media de la región? | `Fiber_IntensityMean` | `Fiber3D_IntensityMean` |

**Atención al campo `Fiber_Length`.** Mide el eje mayor de la región 2D. Si la fibra se curva, este valor puede diferir mucho de la longitud de su trayectoria. Cuando un haz aparece como una sola franja brillante, la imagen puede no revelar cuántas fibras lo componen.

## Versión de referencia

La versión del programa y la revisión de los parámetros son números diferentes. La versión 1.0.1 utiliza la revisión 18. Mueva las copias anteriores fuera del directorio de plugins y guarde el pipeline actualizado con otro nombre. Utilice nombres de objetos e imágenes de salida distintos para cada módulo. Cambiar el nombre o el orden de los módulos puede modificar los nombres de las columnas de resumen.

Los cálculos son los mismos de 1.0.1rc12. Se documentaron las pruebas en Linux. Queda pendiente la verificación de esta versión en las aplicaciones nativas de macOS y Windows. [VALIDATION.md](VALIDATION.md) · [Informe en portugués](RELATORIO.md) · [CHANGELOG.md](CHANGELOG.md)

## Cómo citar

Indique la versión del plugin y de CellProfiler y la opción seleccionada. Los modos con Sato usan un trazado inspirado en FIRE. El detector alternativo Oriented tracks funciona en 2D. Para los volúmenes, incluya la calibración de los vóxeles.

IdentifyFibers contributors. *IdentifyFibers* (1.0.1). [CITATION.cff](CITATION.cff) · [FIRE](https://doi.org/10.1111/j.1365-2818.2008.02141.x) · [Sato](https://doi.org/10.1016/S1361-8415%2898%2980009-1)

[LICENSE](LICENSE) · [NOTICE](NOTICE.txt) · [LICENSE_FIRE](LICENSE_FIRE.txt)

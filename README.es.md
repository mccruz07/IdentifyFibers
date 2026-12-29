# IdentifyFibers 2.0.0rc1

**Español** · [Português](README.pt-BR.md) · [English](README.md)

**IdentifyFibers** mide el recorrido y la intensidad de fibras en imágenes 2D y volúmenes 3D calibrados con **CellProfiler 4.2.8**. La versión 2 estima el intervalo de anchuras a partir del canal de microscopía. Usted decide la longitud mínima pertinente para su pregunta biológica. El análisis es local, sin aprendizaje automático ni bibliotecas adicionales.

**Versión preliminar · Mário Costa Cruz y colaboradores · Microscopía para investigación**

[Versiones en GitHub](https://github.com/mccruz07/IdentifyFibers/releases) · [SHA-256](SHA256SUMS.txt) · [Privacidad](docs/privacy.es.md) · [Manual](docs/manual.es.md) · [Notas de la versión](RELEASE.md) · [CITATION.cff](CITATION.cff)

Elija `2.0.0rc1` para probar el análisis preliminar o `1.0.1` para usar la referencia anterior. En **Assets**, seleccione el archivo `-Plugin.zip` y compruebe el SHA-256 antes de extraerlo.

[Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/) · [Guía por temas en GitHub](docs/wiki/es-home.md) · [Publicación en GitHub Pages](PUBLICAR.md)

Para consultar esta versión candidata antes de su publicación, abra `docs/es/index.html` en el paquete completo. En **Medidas y CSV**, seleccione `Image.csv` para consultar las anchuras utilizadas en cada campo. Los datos permanecen en el navegador.

En el paquete compacto, abra `Start.html`.

**[Compare 12 resultados en el mismo campo anotado](docs/assets/Compare.html)**

![Tres fibras simuladas. Los 57 círculos indican perfiles con una mediana de 7,24 píxeles. El filtro usó el intervalo de 1 a 13 píxeles.](docs/assets/preview2d.png)

## Instale el plugin

1. Extraiga el ZIP. Mantenga `identifyfibers.py`, `estimatefiberwidths.py` y la carpeta `identifyfibers_engine` completa dentro de `active_plugins`. Retire las versiones anteriores.
2. En las preferencias de CellProfiler, seleccione esa carpeta en **Plugins Directory**. Reinicie el programa.
3. Busque **IdentifyFibers** en **Object Processing**. El módulo opcional **EstimateFiberWidths** aparece en **Measurement**.

## Pruebe una imagen

Abra [Run.cppipe](examples/QuickStart/2D/Run.cppipe). En **Images**, añada solo [Field.tif](examples/QuickStart/2D/input/Field.tif). Elija una carpeta de salida vacía. En **Test Mode**, pulse **Step** hasta ejecutar IdentifyFibers. Debería ver **tres trayectorias**. Salga del modo de prueba y ejecute **Analyze Images** para exportar los CSV.

| Objetivo | Cómo hacerlo |
|---|---|
| Obtener el primer resultado | Mantenga **Parameter setup → Estimate per image**. Elija el canal y la longitud mínima. |
| Examinar los puntos de muestreo | Pruebe [Preview.cppipe](examples/QuickStart/2D/Preview.cppipe) con la misma imagen. Cada círculo marca una sección transversal. |
| Comparar grupos con un intervalo común | Ejecute **IdentifyFibers** en un campo representativo en **Test Mode**, vuelva a seleccionar el módulo y pulse **Fix last estimate**. Guarde otra copia del pipeline y compruebe ambos grupos. |
| Probar un volumen o una referencia | Consulte los [ocho ejemplos](examples/QuickStart/README.md). En 3D, indique el espaciado real de los vóxeles. |

Revise extremos tenues, haces y cruces. Use `FiberSetup_Fallback` para localizar campos con muestreo insuficiente. La elección de la escala puede cambiar qué fibras se detectan. La anchura aparente incorpora el efecto del sistema óptico.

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

![Imagen de colágeno con las regiones en color, las líneas centrales y la tabla de medidas en CellProfiler](docs/assets/representative.png)

*Cómo leer la figura.* Elija una fibra en la imagen original y siga la línea de color en **Centerlines**. Para medir la longitud, compruebe si la línea llega a ambos extremos. Para medir la intensidad, revise en **Fiber regions** si la región incluye parte de la fibra vecina. La captura muestra un campo con 79 objetos. Los ejemplos siguientes usan otras imágenes.

## Si utilizaba la versión 1.0.1

Esta versión es candidata para pruebas. La revisión 19 abre los pipelines antiguos en **Fixed widths** y conserva sus ajustes. Para probar la estimación, elija **Estimate per image** en una entrada en escala de grises y guarde una copia. Verificamos la ejecución por línea de comandos en Linux. Quedan pendientes las pruebas nativas en macOS y Windows.

[VALIDATION.md](VALIDATION.md) · [RELATORIO.md](RELATORIO.md) · [CHANGELOG.md](CHANGELOG.md)

## Cómo citar

Indique la versión del plugin y de CellProfiler y la opción seleccionada. Los modos con Sato usan un trazado inspirado en FIRE. El detector alternativo Oriented tracks funciona en 2D. Para los volúmenes, incluya la calibración de los vóxeles.

Mário Costa Cruz y colaboradores. *IdentifyFibers* (2.0.0rc1). [CITATION.cff](CITATION.cff) · [FIRE](https://doi.org/10.1111/j.1365-2818.2008.02141.x) · [Sato](https://doi.org/10.1016/S1361-8415%2898%2980009-1)

[LICENSE](LICENSE) · [NOTICE](NOTICE.txt) · [LICENSE_FIRE](LICENSE_FIRE.txt)

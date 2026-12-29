# Elija la medida que responde a su pregunta

[PT](pt-metrics.md) · **ES** · [EN](en-metrics.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/metrics/)

### Revise el muestreo en Image.csv

En la vista previa, busque `FiberSurvey_Supported`. El valor 1 indica soporte suficiente. En la extracción busque `FiberSetup_*`. Los sufijos `_px` y `_um` distinguen píxeles y micrómetros. Si utiliza varias instancias pueden aparecer identificadores adicionales.

| Después de `FiberSetup_` | Interpretación |
|---|---|
| `Source` | 0 para anchuras fijas, 1 para estimación por imagen y 2 para una referencia. |
| `Applied` y `Fallback` | El valor 1 indica que se aplicó la estimación o que se usó el intervalo estándar ante un muestreo insuficiente, respectivamente. Con anchuras fijas ambos son 0. |
| `Profiles` y `DoublePeaks` | Número de perfiles aceptados y, en 2D, de perfiles con dos picos. |
| `Q25FWHM`, `MedianFWHM` y `Q75FWHM` | Cuartiles y mediana de las anchuras muestreadas. Con `Source = 2` se refieren a la referencia. |
| `MinWidth`, `MaxWidth` y `Scales` | Intervalo aplicado y número de escalas. Cero escalas indica **Oriented tracks**. |
| `MinimumLength` | Longitud mínima definida en el pipeline. |
| `ThresholdRegions`, `MedianLowCut` y `MedianHighCut` | Número de regiones con umbrales registrados y medianas de los cortes inferior y superior en la señal procesada. |

En el modo fijo active **Export setup measurements for fixed widths?** en **Show advanced settings** para revisar el intervalo. Las anchuras de los perfiles quedan vacías porque el módulo no toma perfiles nuevos.

En la guía interactiva, abra **Medidas y CSV** y seleccione `Image.csv`. El navegador lee la tabla localmente. Empiece por el ejemplo de 66 campos de microtúbulos. Separe los casos de retorno al intervalo estándar y compare las medianas aceptadas con las imágenes. Compare solo campos con el mismo muestreo. El gráfico no evalúa diferencias biológicas.

Cuando hay al menos tres campos válidos con anchuras diferentes, las tarjetas señalan ejemplos estrechos, centrales y anchos. El campo central es una observación real, la inferior de las dos centrales cuando el número de campos es par. Esta selección no utiliza los grupos experimentales.

**[Compare 12 resultados en el mismo campo anotado](../assets/Compare.html)**

Alterne entre los tres detectores y los cuatro orígenes del intervalo de anchuras. Amplíe un extremo o un cruce. Los dos paneles se desplazan juntos. El visor utiliza resultados ya calculados para el campo IRM_000. Puede abrir el archivo en el navegador local.

**Pruebe las tres tarjetas.** En el CSV de ejemplo, busque las imágenes 40, 22 y 45. Ridge propuso los intervalos de 1–4, 1–5 y 1–8 px, respectivamente. Al aplicar cada intervalo a los mismos 63 campos restantes, contamos un total de 4.186, 5.181 y 8.196 objetos. Cambiar el intervalo de anchuras bastó para cambiar el recuento. Revise esos tres ejemplos. Antes de fijar el intervalo, compruebe que conserva los extremos y separa las fibras vecinas en campos de cada grupo.

Con el nombre predeterminado **Fibers**, cada fila de `Fibers.csv` describe un objeto y cada fila de `Image.csv` resume una imagen o un volumen. Use `ImageNumber` y `ObjectNumber` juntos para localizar una fibra. El número del objeto puede cambiar de una ejecución a otra.

| Pregunta | Columna 2D | Columna 3D |
|---|---|---|
| ¿Cuántos objetos se aceptaron? | `Count_Fibers` | `Count_Fibers` |
| ¿Cuánto mide la trayectoria a lo largo de la fibra? | `Fiber_CenterlineLength` en px | `Fiber3D_PathLength_um` en µm |
| ¿Cuál es la distancia en línea recta entre los extremos? | `Fiber_EndToEndLength` en px | `Fiber3D_EndToEnd_um` en µm |
| ¿Cuánto se aproxima la trayectoria a una recta? | `Fiber_Straightness` | `Fiber3D_Straightness` |
| ¿Cuál es la anchura aparente media? | `Fiber_WidthMean` en px | `Fiber3D_ApparentWidth_um` en µm |
| ¿Cuál es la intensidad media de la región? | `Fiber_IntensityMean` | `Fiber3D_IntensityMean` |
| ¿Cuánta señal se atribuyó a la región? | `Fiber_IntensityIntegrated` | `Fiber3D_IntensityIntegrated` |

### Cómo revisar un trazado dudoso

**¿Dos trayectorias pasan por la misma región?** En `Fibers.csv`, filtre `Fiber_ComponentPathCount` (2D) o `Fiber3D_ComponentPathCount` (3D) por valores superiores a 1. El valor indica cuántas trayectorias aceptadas comparten ese componente conectado de la máscara, incluida la actual. En 2D, si una trayectoria aporta marcadores a varios componentes, se informa el grupo más grande. Siga cada brazo hasta el otro extremo en la imagen original. En una red densa, muchas trayectorias pueden tener el mismo valor. Use el filtro para priorizar la revisión. Evite descartar esas filas automáticamente. Un valor de 1 también puede ocultar un haz sin resolver.

**¿La máscara perdió señal?** Revise `FiberQC_AssignedContrastPercent` en `Image.csv` (2D). Para fibras brillantes, sumamos la señal que supera la mediana de cada región y calculamos el porcentaje de ese total dentro de los objetos. Cada píxel contribuye una vez. En un campo sin contraste el valor queda ausente. El ruido y la señal difusa también contribuyen. Compare ajustes en la misma imagen. La cobertura del esqueleto puede llegar al 100 % aunque la máscara haya omitido una fibra entera.

**¿El centro es más brillante que ambos lados?** En 2D, con Coherence hysteresis, `Fiber_FlankSupportFraction` indica la fracción de puntos del trayecto con muestras válidas en el centro y en ambas bandas laterales. Un valor de 1 indica que fue posible examinar ambos lados a lo largo de todo el trayecto. Una máscara estrecha puede dejar pocos perfiles válidos. Revise estos objetos antes de incluirlos. La fracción describe el muestreo y no estima la probabilidad de acierto.

**¿Dos ramas se separan y vuelven a encontrarse?** En 3D, `Fiber3D_RejoiningPathCount` cuenta los trayectos distintos con los que se cumple esta condición. Los dos extremos de un trayecto abierto se encuentran sobre el otro y al menos un punto queda fuera de él. Ambos miembros registran el par. Revise cortes Z consecutivos para distinguir un bucle de un hueco en la máscara. El indicador conserva ambos trayectos. Un valor de cero no descarta otras superposiciones.

**¿Compara versiones?** En una unión 3D con dos direcciones igualmente plausibles, esta versión calcula la diferencia entre los índices de los vóxeles antes de aplicar la calibración. La elección de la rama puede cambiar. Use la misma versión y calibración en todos los grupos y revise los cortes originales.

**¿Falta una fibra paralela de señal débil?** En 2D, con Ridge hysteresis y reconstrucción de cruces, `Fiber_RidgePairWarning` vale 1 si aparecen dos crestas transversales persistentes y el soporte local no permite seguir ambas. Inspeccione el objeto y sus vecinos en la imagen original. El valor 0 incluye los métodos y las regiones donde no se ejecutó la prueba. Una interrupción real también puede activar el aviso. Evite sumar una fibra al recuento por este motivo. Bajar el umbral puede unir los lados de una brecha.

**¿Se ha recortado la fibra?** El valor 1 en `Fiber_TouchesAnalysisEdge` (2D) o `Fiber3D_TouchesAnalysisEdge` (3D) indica que la región asignada toca el límite de la imagen, una muestra excluida o el límite del objeto que delimita el análisis. El contacto se produce por un lado del píxel o una cara del vóxel. Una fibra puede seguir el borde sin estar cortada. Inspeccione los extremos y compare la distribución de longitudes con y sin los objetos marcados. El plugin conserva ambos grupos.

Para preparar una lista de revisión, guarde una copia de `Fibers.csv` en la raíz del repositorio completo y ejecute `python tools/review_objects.py Fibers.csv review.csv`. Exporte las columnas de control y la longitud de la trayectoria. La lista conserva todos los identificadores y muestra primero los objetos marcados de cada imagen. Un objeto sin aviso aún puede contener un error.

**¿Dónde termina la fibra?** Use `Fiber3D_PathLength_um` para medir la línea central. En **Sato + ridge hysteresis**, compare con `Fiber3D_HalfHeightLength_um`. Esta medida estima la longitud a lo largo del trazado hasta el punto en que el contraste cae a la mitad del nivel interior en cada extremo. Se supone que la señal es relativamente uniforme y termina de forma abrupta. Los extremos redondeados pueden parecer más largos. Los perfiles ambiguos, tenues o recortados pueden producir valores ausentes. Indique cuántos faltaron. El filtro de longitud y los resúmenes siguen usando la línea central.

**Longitud.** En el ejemplo 2D con Otsu, `FiberSummary_MeanCenterlineLength` vale 45,502 px y `FiberSummary_MeanLength` vale 46,693 px. El segundo valor resume `Fiber_Length`, el eje mayor de la región. Para medir una curva, use la primera columna. Si los píxeles son cuadrados, multiplique la longitud en px por el tamaño del píxel en µm. En 3D, `Fiber3D_VoxelPathLength_um` suma las distancias entre vóxeles consecutivos. `Fiber3D_PathLength_um` sigue la curva suavizada.

**Forma y anchura.** Para calcular la rectitud, se divide la distancia entre los extremos por la longitud de la trayectoria. Cuanto más se aproxima el resultado a 1, más recta es la fibra. En 2D, `Fiber_Tortuosity` es la razón inversa cuando está definida. `Fiber_CurvatureMean` y `Fiber_CurvatureMaximum` miden los cambios de dirección por unidad de longitud. Son sensibles al muestreo. La anchura se estima a partir de la distancia al fondo de la máscara antes de dividirla en regiones. Los cruces, el desenfoque y los haces pueden aumentarla.

**Intensidad y tamaño de la región.** Cada píxel o vóxel asignado pertenece a un solo objeto. La intensidad integrada suma la señal de entrada en esos puntos. Compare adquisiciones con exposición, ganancia y muestreo compatibles. Para medir el área en 2D, aplique **MeasureObjectSizeShape** a **Fibers**. En 3D, consulte `Fiber3D_Volume_um3`.

**Vecindad en 2D.** `Fiber_NearestCentroidDistance` mide la distancia al centroide más cercano de la misma región, incluso si está fuera del radio. `Fiber_Isolated` indica que no hay vecinos dentro del radio. `Fiber_NeighborAlignment` resume el grado de similitud entre la orientación de la fibra y la de esos vecinos.

**¿Obtiene los mismos trazados con intensidades diferentes?** Revise la escala de lectura y los límites entre las regiones. En 25 pilas de 8 bits, la importación en CellProfiler conservó los trazados del motor ejecutado con enteros. En 11 de ellas, algunos vóxeles pasaron de un objeto a otro. Un vóxel puede representar una fracción mayor de la señal de un objeto pequeño. Mantenga los mismos ajustes de importación en todos los grupos.

### Resúmenes e imágenes de salida

- Para la longitud total, use `FiberSummary_TotalCenterlineLength` en 2D y `FiberSummary_TotalPathLength_um` en 3D. Con **Within objects**, consulte también `Children_Fibers_Count` en la tabla de regiones y `Parent_` seguido del nombre de la región en la tabla de fibras.
- En 3D, `FiberSummary_MeanObjectIntensity` da el mismo peso a cada fibra. `FiberSummary_TotalIntegratedIntensity` suma la señal de todas las regiones asignadas. `FiberSummary_TotalVolume_um3` suma los volúmenes. Si no hay fibras, los totales son cero y las medias y medianas quedan indefinidas (`NaN`).
- Examine `Fiber3D_TouchesImageEdge` y `Fiber3D_FallbackTrace`. El primero indica contacto con el borde de la adquisición. El segundo identifica una ruta alternativa. Revise estas trayectorias antes de interpretar valores extremos de longitud.
- En 2D, `FiberSkeleton` incluye las trayectorias previas al filtro de longitud. En 3D, muestra las líneas centrales aceptadas. El ejemplo 2D guarda esta imagen. Para guardar también el realce, el diagnóstico o el informe, configure **SaveImages** para cada salida.
- Elija nombres distintos para los objetos y las imágenes de salida de cada módulo IdentifyFibers, incluidas las opciones ocultas. La primera instancia mantiene los nombres anteriores. Las siguientes añaden el nombre del objeto a los resúmenes de imagen y de objetos parentales, al control de calidad y a la FFT, por ejemplo `_Actina`. Los nombres 3D personalizados siguen identificando los resúmenes. El orden incluye los módulos desactivados. Revise las columnas utilizadas en los pasos posteriores al actualizar, reordenar o eliminar módulos.



[Revisar el lote](https://mccruz07.github.io/IdentifyFibers/es/metrics/#survey)

---

[Solución de problemas](es-troubleshoot.md) · [Orientación y FFT →](es-orientation.md)

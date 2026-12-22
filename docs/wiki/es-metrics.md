# Medidas y CSV

[Vista general](es-home.md)　/　[Português](pt-metrics.md) · **Español** · [English](en-metrics.md)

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

**Longitud.** En el ejemplo 2D con Otsu, `FiberSummary_MeanCenterlineLength` vale 45,502 px y `FiberSummary_MeanLength` vale 46,693 px. El segundo valor resume `Fiber_Length`, el eje mayor de la región. Para medir una curva, use la primera columna. Si los píxeles son cuadrados, multiplique la longitud en px por el tamaño del píxel en µm. En 3D, `Fiber3D_VoxelPathLength_um` suma las distancias entre vóxeles consecutivos. `Fiber3D_PathLength_um` sigue la curva suavizada.

**Forma y anchura.** Para calcular la rectitud, se divide la distancia entre los extremos por la longitud de la trayectoria. Cuanto más se aproxima el resultado a 1, más recta es la fibra. En 2D, `Fiber_Tortuosity` es la razón inversa cuando está definida. `Fiber_CurvatureMean` y `Fiber_CurvatureMaximum` miden los cambios de dirección por unidad de longitud. Son sensibles al muestreo. La anchura se estima a partir de la distancia al fondo de la máscara antes de dividirla en regiones. Los cruces, el desenfoque y los haces pueden aumentarla.

**Intensidad y tamaño de la región.** Cada píxel o vóxel asignado pertenece a un solo objeto. La intensidad integrada suma la señal de entrada en esos puntos. Compare adquisiciones con exposición, ganancia y muestreo compatibles. Para medir el área en 2D, aplique **MeasureObjectSizeShape** a **Fibers**. En 3D, consulte `Fiber3D_Volume_um3`.

**Vecindad en 2D.** `Fiber_NearestCentroidDistance` mide la distancia al centroide más cercano de la misma región, incluso si está fuera del radio. `Fiber_Isolated` indica que no hay vecinos dentro del radio. `Fiber_NeighborAlignment` resume el grado de similitud entre la orientación de la fibra y la de esos vecinos.

### Resúmenes e imágenes de salida

- Para la longitud total, use `FiberSummary_TotalCenterlineLength` en 2D y `FiberSummary_TotalPathLength_um` en 3D. Con **Within objects**, consulte también `Children_Fibers_Count` en la tabla de regiones y `Parent_` seguido del nombre de la región en la tabla de fibras.
- En 3D, `FiberSummary_MeanObjectIntensity` da el mismo peso a cada fibra. `FiberSummary_TotalIntegratedIntensity` suma la señal de todas las regiones asignadas. `FiberSummary_TotalVolume_um3` suma los volúmenes. Si no hay fibras, los totales son cero y las medias y medianas quedan indefinidas (`NaN`).
- Examine `Fiber3D_TouchesImageEdge` y `Fiber3D_FallbackTrace`. El primero indica contacto con el borde de la adquisición. El segundo identifica una ruta alternativa. Revise estas trayectorias antes de interpretar valores extremos de longitud.
- En 2D, `FiberSkeleton` incluye las trayectorias previas al filtro de longitud. En 3D, muestra las líneas centrales aceptadas. El ejemplo 2D guarda esta imagen. Para guardar también el realce, el diagnóstico o el informe, configure **SaveImages** para cada salida.
- Compare los métodos 2D en ejecuciones separadas. Dos módulos en el mismo pipeline pueden escribir resúmenes en las mismas columnas. En 3D, los nombres personalizados de los objetos aparecen como sufijos en los resúmenes. Use nombres distintos para los objetos y las imágenes.

[Solución de problemas](es-troubleshoot.md) · [Vista general](es-home.md) · [Orientación y FFT](es-orientation.md)

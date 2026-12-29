# Calibre una pila Z

[PT](pt-3d.md) · **ES** · [EN](en-3d.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/3d/)

La estimación mide anchuras aparentes. Para convertir distancias en micrómetros, consulte los metadatos de adquisición. En el ejemplo siguiente, el lado de cada píxel XY mide 0,25 µm y la distancia entre planos es de 0,80 µm.

Abra [demo/Fiber3D_demo.cppipe](../../demo/Fiber3D_demo.cppipe) y cargue solo [demo/fiber_phantom.ome.tif](../../demo/fiber_phantom.ome.tif). El volumen sintético contiene tres fibras. En la proyección XY, dos de ellas parecen cruzarse. En la vista XZ se aprecia que pasan a distintas profundidades.

![Proyección XY, trayectorias en XY y vista XZ del volumen sintético](../../demo/phantom_views.png)

### Convierta la calibración una sola vez

Consulte los metadatos de la adquisición. Use la distancia entre planos consecutivos. En este ejemplo, cada píxel mide 0,25 µm en X e Y. La separación entre planos es de 0,80 µm. Divida cada dimensión por el tamaño del píxel en Y. Para Z, la razón es **0,80 ÷ 0,25 = 3,2**.

| Dónde | Qué introducir o comprobar en este ejemplo |
|---|---|
| **NamesAndTypes** | **Process as 3D? → Yes**. En **Relative pixel spacing**, use X = 1, Y = 1 y Z = 3.2. |
| **IdentifyFibers** | **Image dimensionality → 3D volume**. En **Y pixel size (µm)**, escriba `0.25`. El valor inicial de cero indica que falta la calibración. |
| `Image.csv` | Compruebe `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` y `Fiber3D_VoxelSizeZ_um`. Deben ser 0,25, 0,25 y 0,80 µm, respectivamente. |

Use un canal y un tiempo por volumen. **Para píxeles rectangulares**, elija **Enter X and Z spacing directly? → Yes** e introduzca X, Y y Z en µm en el plugin y en la vista previa. En las pruebas, CellProfiler 4.2.8 pudo invertir el orden de X e Y al pasar los espaciados relativos a un módulo. La entrada directa solo afecta al módulo actual. Verifique la calibración de los demás módulos por separado.

**Mantenga la misma configuración de importación.** En un gel de colágeno la estimación con los valores enteros originales dio lugar a 50 trayectorias. Con la imagen convertida por CellProfiler obtuvimos 58. Al fijar cualquiera de los dos intervalos, las etiquetas coincidieron en ambas representaciones. El gel carecía de anotaciones individuales. Use el mismo pipeline, lector, canal y tratamiento de intensidad en la vista previa y en la medición.

En [QuickStart 3D](../../examples/QuickStart/3D/Preview.cppipe), cargue solo [Field.ome.tif](../../examples/QuickStart/3D/input/Field.ome.tif). X = 0,50 µm, Y = 0,25 µm y Z = 0,80 µm. La vista previa muestra un plano adquirido. Las estadísticas resumen 78 perfiles de los planos muestreados. Las dos fibras están a distintas profundidades. La inclinación y la resolución axial limitan la interpretación de la anchura.

![Plano adquirido con una fibra. Las estadísticas de la derecha resumen todos los planos muestreados](../assets/preview3d.png)

### Qué resultados esperar

En `Fiber3D_demo` con **Sato + Otsu**, las tres longitudes son aproximadamente **19,25, 20,50 y 23,68 µm**. El ejemplo utiliza anchuras fijas de 0,6 a 1,5 µm y longitud mínima de 4 µm. Un módulo nuevo comienza con una longitud mínima de 3 µm. Revise este criterio según su pregunta biológica.

En **3D segmentation source**, pruebe [Sato + hysteresis](../../demo/Fiber3D_hysteresis.cppipe) cuando desaparezca un tramo visible y [Sato + ridge hysteresis](../../demo/Fiber3D_ridge.cppipe) cuando dos fibras se acerquen o una curva pierda intensidad. Revise los planos anteriores y posteriores a la interrupción. La tabla resume toda la pila. Los ejemplos 3D exportan las medidas. Añada **SaveImages** si quiere guardar el trazado. [Cómo citar los modos de histéresis](#cómo-citar-los-modos-de-histéresis).

Para trabajar con dos volúmenes reales de colágeno tipo I, use [demo/Fiber3D_gel_Rossen.cppipe](../../demo/Fiber3D_gel_Rossen.cppipe) y los [dos archivos TIFF externos](../../demo/gel_sources.json). La calibración es específica de estos archivos.

### ¿Continúa la curva cuando disminuye la señal?

Elija una fibra curva con ambos extremos visibles y una interrupción que parezca real. Abra [Sato + ridge hysteresis](../../demo/Fiber3D_ridge.cppipe) y [Sato + continuity](../../demo/Fiber3D_continuity.cppipe) con el mismo volumen. Sustituya la calibración del ejemplo por la de la adquisición. Cambie solo **3D segmentation source**. Avance y retroceda en Z. Un trayecto plausible sigue el arco entre los extremos sin desviarse hacia una fibra vecina más brillante.

Siga una rama en planos consecutivos. En **Sato + continuity**, dos fragmentos de una misma región pueden formar una sola trayectoria antes de aplicar el filtro de longitud. Cada extremo debe apuntar al otro y tener una única pareja compatible. La conexión requiere contraste local en vóxeles ya segmentados. La búsqueda alcanza como máximo la anchura máxima prevista, en unidades físicas. Al aumentar la anchura se amplía la búsqueda, por lo que conviene medir primero fibras aisladas. Una fibra vecina brillante o una unión pueden favorecer una conexión errónea. Compare la misma región con Ridge y examine ambos lados del encuentro.

En **Centerlines**, el blanco indica un vóxel visitado por al menos dos trayectos aceptados. **Shared center sites** cuenta cada uno de estos vóxeles una sola vez aunque coincidan tres trayectos. Si un único trayecto vuelve a la misma posición, el recuento no aumenta. Un punto blanco aislado puede indicar un cruce. Examine las secuencias de puntos blancos en los cortes adyacentes. Si dos fibras se han fusionado en un solo trayecto, puede que no haya puntos blancos.

**Fiber objects** sigue asignando cada vóxel a una sola región. El esqueleto guardado es binario. El indicador de la vista 3D no crea objetos, elimina vóxeles ni modifica las medidas exportadas. Para obtener las coordenadas y los identificadores en una imagen aislada, use la [herramienta de comparación](../../tools/COMPARE.md#español).

---

[Comparar métodos](es-compare.md) · [Regiones y máscaras →](es-masks.md)

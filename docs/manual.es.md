# IdentifyFibers 1.0

**Español** · [Português](manual.pt-BR.md) · [English](manual.en.md) · [Inicio](../README.es.md)

Quiere saber si las fibras se acortaron después de un tratamiento. En la imagen de la muestra tratada, la señal también es más débil. Si el programa pierde la señal a mitad de una fibra, puede contar dos fragmentos cortos. **¿Cómo distinguir un cambio en la muestra de un error de trazado?**

Elija una fibra aislada, un tramo de señal débil y un cruce. Marque dónde espera encontrar los extremos. Use esos mismos tres lugares para evaluar cada ajuste. Los nombres en inglés de este manual coinciden con los que aparecen en CellProfiler 4.2.8.

**Ir a** · [Primera prueba](#1-haga-la-primera-prueba) · [Umbral en 2D](#2-elija-la-escala-y-el-umbral-en-2d) · [Calibración 3D](#3-calibre-una-pila-z) · [Máscaras](#4-use-una-región-o-una-máscara) · [Solución de problemas](#5-corrija-el-problema-que-observa) · [Columnas del CSV](#6-elija-la-medida-que-responde-a-su-pregunta) · [Orientación](#7-interprete-la-orientación-y-el-alineamiento) · [Método y referencias](#8-comprenda-el-procesamiento-y-documente-el-análisis)

## 1. Haga la primera prueba

1. Descomprima el paquete. En las preferencias de CellProfiler, seleccione `active_plugins` como carpeta de plugins. Mantenga juntos el archivo `identifyfibers.py` y la carpeta `identifyfibers_engine`. Reinicie el programa.
2. Abra [demo/Fiber2D_demo.cppipe](../demo/Fiber2D_demo.cppipe). En **Images**, añada solo [tests/fixtures/2B_D9_ROI2.tif](../tests/fixtures/2B_D9_ROI2.tif). Elija una carpeta de salida vacía.
3. Entre en **Test Mode**. Active la visualización del módulo **IdentifyFibers** y avance con **Step** hasta ver el resultado. Compare los tres lugares que eligió.
4. Salga del modo de prueba y use **Analyze Images**. Abra `Image.csv` para ver el resumen y `Fibers.csv` para examinar cada trayectoria. En este ejemplo, el resultado esperado es de **105 objetos** con una longitud media de **45,502 px**.

Para crear su propio pipeline, añada **Object Processing → IdentifyFibers** después de definir el canal en **NamesAndTypes**. Seleccione un canal en escala de grises con fibras claras sobre un fondo oscuro. Añada **ExportToSpreadsheet** para generar tablas y **SaveImages** para guardar las imágenes que le interesen.

### Examine la imagen antes de mirar el recuento

![Panel de CellProfiler con la imagen original, el realce, las regiones, las líneas centrales y las medidas](assets/representative.png)

*Ejemplo visual de otro campo.* La captura muestra 79 objetos con anchuras esperadas de 1 a 4 px. El archivo de demostración anterior usa otra imagen.

| Panel | Pregunta |
|---|---|
| **Input fiber image** | ¿Dónde empieza y termina la fibra? ¿Hay un espacio oscuro entre las fibras vecinas? |
| **Sato enhancement** | ¿El realce conserva el tramo débil? ¿Dos fibras cercanas se ven ahora como una sola franja? |
| **Centerlines** | Después del cruce, ¿la línea de color llega al extremo correcto? |
| **Fiber regions** | ¿La región sigue la línea central o incluye parte de la fibra vecina? |

Aunque la línea central sea correcta, la región puede estar mal delimitada. Esto afecta a la intensidad atribuida a la fibra, incluso cuando la longitud es correcta. El recuento del panel abarca toda el área analizada, incluidas las zonas que quedan fuera de la vista ampliada.

## 2. Elija la escala y el umbral en 2D

En la imagen original, mida la anchura de varias fibras aisladas en dirección perpendicular al eje de cada una. Si las fibras que le interesan tienen entre 2 y 5 px de grosor, pruebe ese intervalo. Usar la anchura del haz completo puede dificultar la separación de las fibras que lo componen.

![La anchura se mide de lado a lado. La trayectoria sigue la curva. Un cruce breve difiere de un tramo compartido](assets/geometry.es.svg)

### Empiece con cuatro ajustes

Estos son los valores predeterminados de un módulo nuevo. Los parámetros de anchura orientan el realce. La anchura medida de una fibra puede quedar fuera de ese intervalo.

| Control | Valor inicial | Qué cambia al ajustarlo |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Al aumentarlo, las estructuras finas influyen menos. Al reducirlo, puede recuperarlas junto con el ruido. Por debajo de 1 px, la escala más fina del filtro sigue siendo la misma. |
| **Maximum expected fiber width** | 8 px | Al aumentarlo, se favorecen las estructuras anchas y pueden fusionarse fibras vecinas. Reducirlo ayuda a mantenerlas separadas, pero puede perder fibras gruesas. |
| **Threshold correction factor** | 1 | Al reducirlo, se incluyen tramos débiles y más fondo. Al aumentarlo, se excluye fondo y pueden acortarse los extremos. Examine ambos efectos. |
| **Minimum fiber length** | 15 px | Al aumentarlo, se descartan trayectorias cortas, incluidas ramas reales. Al reducirlo, se conservan fragmentos. Este filtro se aplica después del trazado. |

### Cuándo cambiar de método

Empiece con **Otsu** en **Threshold method**. Si la máscara incluye el fondo, compare el resultado con **Li**. Si ve que la fibra atraviesa un tramo débil, pruebe **Directional hysteresis**. Si hay dos crestas de intensidad cercanas o una curva que pierde señal, compare con **Ridge hysteresis**. En ambos modos de histéresis, una zona brillante puede servir de punto de partida para seguir tramos más débiles. El factor de corrección actúa sobre ambos umbrales. [Cómo citar los modos de histéresis](#cómo-citar-los-modos-de-histéresis).

**Manual** aplica un umbral al realce normalizado de 0 a 1. Su valor inicial es 0,15. **Percentile** usa la posición en la distribución de los valores de realce y comienza en el percentil 75. Al aumentar estos valores, la selección se vuelve más restrictiva. Elegir el percentil 75 no significa que vaya a conservar el 75 % de las fibras.

### Un ejercicio con la misma imagen

Use la imagen de la primera prueba. Compare [demo/Fiber2D_demo.cppipe](../demo/Fiber2D_demo.cppipe), [demo/Fiber2D_hysteresis.cppipe](../demo/Fiber2D_hysteresis.cppipe) y [demo/Fiber2D_ridge.cppipe](../demo/Fiber2D_ridge.cppipe) en carpetas de salida separadas.

| Método | Objetos | Longitud media | Cobertura |
|---|---:|---:|---:|
| Otsu | 105 | 45,502 px | 77,6 % |
| Directional hysteresis | 221 | 48,094 px | 81,2 % |
| Ridge hysteresis | 225 | 36,112 px | 65,7 % |

**Siga la franja que desciende de izquierda a derecha.** Donde se interrumpe el trazado de Otsu, ¿se ve señal en la imagen original? Amplíe la figura y compare el recorrido que siguió cada método.

![Compare el trazado de la fibra diagonal con los tres métodos de umbralización](assets/compare.png)

*Los cuatro paneles muestran el mismo recorte. Los colores distinguen trayectorias dentro de cada panel y pueden cambiar de un método a otro. La tabla resume todo el campo.*

¿Qué método elegiría? Vuelva a las tres regiones marcadas. Con 225 objetos, ¿se recuperaron fibras antes invisibles para el programa o se dividieron fibras largas? Para decidir, siga cada línea de un extremo al otro y compruebe si aparecieron conexiones a través del fondo.

La **cobertura geométrica** es el porcentaje de píxeles del esqueleto de la máscara que se encuentran a una distancia de hasta 2 px de una trayectoria aceptada. Al cambiar el método, cambia la máscara y, por tanto, la referencia. Dos trayectorias que intercambian su identidad en un cruce pueden tener una cobertura alta. Consulte `FiberUncoveredSkeleton` para localizar los tramos que conviene revisar. Los 2 px son una tolerancia de diagnóstico. No establecen una distancia mínima entre fibras.

## 3. Calibre una pila Z

Abra [demo/Fiber3D_demo.cppipe](../demo/Fiber3D_demo.cppipe) y cargue solo [demo/fiber_phantom.ome.tif](../demo/fiber_phantom.ome.tif). El volumen sintético contiene tres fibras. En la proyección XY, dos de ellas parecen cruzarse. En la vista XZ se aprecia que pasan a distintas profundidades.

![Proyección XY, trayectorias en XY y vista XZ del volumen sintético](../demo/phantom_views.png)

### Convierta la calibración una sola vez

Consulte los metadatos de la adquisición. Use la distancia entre planos consecutivos. En este ejemplo, cada píxel mide 0,25 µm en X e Y. La separación entre planos es de 0,80 µm. Divida cada dimensión por el tamaño del píxel en Y. Para Z, la razón es **0,80 ÷ 0,25 = 3,2**.

| Dónde | Qué introducir o comprobar en este ejemplo |
|---|---|
| **NamesAndTypes** | **Process as 3D? → Yes**. En **Relative pixel spacing**, use X = 1, Y = 1 y Z = 3.2. |
| **IdentifyFibers** | **Image dimensionality → 3D volume**. En **Y pixel size (µm)**, escriba `0.25`. El valor inicial de cero indica que falta la calibración. |
| `Image.csv` | Compruebe `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` y `Fiber3D_VoxelSizeZ_um`. Deben ser 0,25, 0,25 y 0,80 µm, respectivamente. |

Use un solo canal y un único instante por volumen. Si X e Y son diferentes, calcule X/Y en lugar de asumir que vale 1. Un error en el espaciado puede cambiar tanto la trayectoria elegida como la longitud calculada.

### Qué resultados esperar

En el ejemplo con **Sato + Otsu**, las longitudes son de aproximadamente **19,25, 20,50 y 23,68 µm**. El pipeline usa anchuras de 0,6 a 1,5 µm y una longitud mínima de 4 µm. Un módulo nuevo empieza con anchuras de 0,5 a 2 µm y una longitud mínima de 3 µm. En su muestra, ajuste estos valores a la estructura más pequeña que desee medir.

En **3D segmentation source**, pruebe [Sato + hysteresis](../demo/Fiber3D_hysteresis.cppipe) cuando desaparezca un tramo visible y [Sato + ridge hysteresis](../demo/Fiber3D_ridge.cppipe) cuando dos fibras se acerquen o una curva pierda intensidad. Revise los planos anteriores y posteriores a la interrupción. La tabla resume toda la pila. Los ejemplos 3D exportan las medidas. Añada **SaveImages** si quiere guardar el trazado. [Cómo citar los modos de histéresis](#cómo-citar-los-modos-de-histéresis).

Para trabajar con dos volúmenes reales de colágeno tipo I, use [demo/Fiber3D_gel_Rossen.cppipe](../demo/Fiber3D_gel_Rossen.cppipe) y los [dos archivos TIFF externos](../demo/gel_sources.json). La calibración es específica de estos archivos.

## 4. Use una región o una máscara

**Quiero medir las fibras dentro de cada región de tejido.** En **Analyze fibers in**, seleccione **Within objects** y elija los objetos que delimitan las regiones en **Select parent objects**. Estos objetos deben estar definidos antes de ejecutar IdentifyFibers y no pueden superponerse. Si una fibra atraviesa dos regiones, puede aportar un segmento a cada una. Para seguirla a lo largo del campo, use **Entire image**.

**Ya tengo una máscara binaria.** Mantenga la imagen en escala de grises como entrada para medir la intensidad y seleccione la máscara en el campo correspondiente. Compruebe que ambas imágenes tengan el mismo tamaño y estén alineadas.

| Modo | Qué ocurre con la máscara |
|---|---|
| **CellProfiler binary image** en 2D | La máscara define qué píxeles pertenecen al primer plano. El cierre morfológico y el filtro de área siguen activos. Use un radio de 0 y un área mínima de 1 px² para evitar estos dos cambios. Puede seguir consultando el realce de Sato. |
| **CellProfiler binary volume** en 3D | La máscara debe tener el mismo espaciado que la pila. El módulo omite el realce y no genera `FiberEnhanced`. La anchura máxima sigue ayudando a estimar la dirección en los puntos donde se encuentran las fibras. |

## 5. Corrija el problema que observa

Compare los mismos puntos antes y después de cada cambio. En **Show advanced settings?**, elija **Yes** para ver los controles adicionales. Al ocultarlos, se conservan los valores configurados.

| Qué observa | Primera prueba | Qué comprobar después |
|---|---|---|
| Una fibra termina a mitad de un tramo visible | Compare el realce con la imagen original. Pruebe la histéresis antes de reducir la longitud mínima. | ¿La trayectoria recuperada sigue la señal? ¿Alguna conexión atraviesa una región sin señal? |
| Dos fibras paralelas forman una franja ancha | Examine perfiles de intensidad perpendiculares a las fibras en varios puntos. En 2D, pruebe **Closing radius** con un valor de 0. | Si persisten dos picos, compare con el modo Ridge. Si solo hay un pico, registre la separación como incierta. |
| Dos colores recorren la misma fibra | Siga cada color hasta ambos extremos y, en 3D, examine los planos vecinos. | Un contacto breve puede ser un cruce. Un tramo largo compartido puede indicar que la fibra se trazó dos veces. |
| La línea es correcta, pero la región invade la fibra vecina | En 2D, ajuste **Direction guidance for object boundaries**. | El límite debe seguir la señal. Este ajuste conserva la trayectoria y la anchura estimada en la máscara. |
| Hay muchos puntos o tramos cortos | Para manchas aisladas en 2D, aumente el área mínima. Para trayectorias cortas, aumente la longitud mínima. | Compruebe si las ramas cortas que le interesan siguen presentes. |

### Controles avanzados

| Control y valor inicial | Cómo decidir |
|---|---|
| **Maximum crossing deflection** · 35° en 2D y 3D | Reduzca el ángulo si la línea salta de una fibra a otra en un cruce. Auméntelo si abandona una curva visible. Revise otro cruce después del ajuste. |
| **Number of enhancement scales** · 4 | Más escalas permiten evaluar mejor las anchuras intermedias y aumentan el tiempo de procesamiento. Con 1, solo la anchura mínima define la escala. |
| **Closing radius** · 1 px | Aumentar el radio rellena huecos pequeños y puede unir fibras vecinas. Reducirlo mantiene las separaciones. |
| **Minimum segmented area** · 10 px² | Elimina componentes pequeños antes del trazado. En esta etapa, una rama corta conectada a una red grande forma parte de la red. |
| **Minimum points for branch direction** · 5 | Más puntos suavizan las irregularidades. Con menos puntos, la línea sigue mejor las curvas cerradas, pero también es más sensible al ruido. La anchura local influye en el tamaño de la ventana. |
| **Direction guidance for object boundaries** · 1 | Aumentar el valor favorece la expansión perpendicular a la trayectoria. Reducirlo da más peso a la distancia y la intensidad. Con cero, la dirección deja de influir. |
| **Lower threshold bound** y **Upper threshold bound** · 0 y 1 | Elevar el límite inferior evita umbrales automáticos muy bajos. Reducir el superior limita los muy altos. Solo hay cambios si el valor calculado cae fuera del intervalo. |
| **Neighbor search radius** · 30 px | Aumentar el radio incluye más centroides y reduce el número de fibras aisladas. El radio solo afecta a las medidas de vecindad. |

Salvo el ángulo de desviación, los controles de esta tabla corresponden al análisis 2D.

## 6. Elija la medida que responde a su pregunta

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

## 7. Interprete la orientación y el alineamiento

Imagine dos grupos con el mismo número de fibras. Las de un grupo son horizontales y las del otro, verticales. El alineamiento global puede ser cercano a cero, aunque cada grupo esté bien organizado. Antes de concluir que se perdió la organización, examine la distribución de los ángulos.

**Fibras individuales en 2D.** `Fiber_Orientation` describe el eje principal de la trayectoria. La horizontal corresponde a 0°, la vertical a 90° y el eje Y crece hacia abajo. Como no hay un extremo que marque el inicio biológico de la fibra, 0° y 180° representan el mismo eje. `FiberSummary_AlignmentCoefficient` da el mismo peso a cada orientación válida. Su valor se aproxima a 1 cuando los ejes coinciden. Si las direcciones se anulan entre sí, la media axial y `FiberSummary_OrientationSD` quedan indefinidas.

**Imagen en 2D.** La transformada rápida de Fourier (FFT) estima la orientación a partir de la distribución de potencia de la señal original. La línea roja del gráfico marca la media axial ponderada. La barra más alta puede corresponder a otro ángulo. En las tres pruebas de la sección 2, `FiberFFT_Orientation` fue de 58,05° y `FiberFFT_Alignment` fue de 0,530. Cambió la segmentación, pero la FFT analizó la misma imagen.

La FFT está desactivada en un módulo nuevo y activada en los ejemplos 2D. El intervalo inicial es de 0,02 a 0,45 ciclos por píxel. Aumentar **FFT minimum frequency** reduce la contribución de las variaciones del fondo a gran escala. Reducir **FFT maximum frequency** excluye los detalles finos y parte del ruido. En **Within objects**, las medidas de cada región se exportan por separado. `FiberFFTReport` y `FiberFFTDistribution` siguen mostrando el campo completo. Los bordes de las máscaras pueden influir en la orientación.

**Trayectorias en 3D.** `Fiber3D_Azimuth_deg` indica la dirección del eje proyectado sobre el plano XY. `Fiber3D_Inclination_deg` mide la inclinación con signo respecto a ese plano. Una fibra paralela a Z tiene una inclinación de 90° y un acimut indefinido. Una sola dirección resume la trayectoria completa, incluso cuando se curva. Evite calcular la media aritmética de los acimutes.

## 8. Comprenda el procesamiento y documente el análisis

### Cómo se obtiene una medida a partir de la imagen

1. **Seleccionar la señal.** El módulo respeta la máscara de la zona válida y excluye los valores no finitos. En **Within objects**, procesa cada región por separado. Conserva la señal de entrada para medir la intensidad.
2. **Realzar y segmentar.** El filtro de Sato resalta estructuras alargadas en el intervalo de anchuras elegido. El umbral define la máscara. En 2D, el cierre morfológico y el filtro de área pueden modificar las conexiones entre ramas. Si proporciona una máscara, esta sustituye a la segmentación por umbral.
3. **Trazar las fibras.** En 2D, el trazado comienza en puntos donde la distancia al fondo alcanza un máximo local. A partir de ellos, las líneas avanzan en ambas direcciones por el interior de la máscara. En 3D, el módulo extrae las líneas centrales, organiza las ramas en un grafo y evalúa la continuidad según el espaciado físico entre vóxeles.
4. **Resolver los cruces.** La dirección local ayuda a elegir por dónde continuar en un cruce. En 2D, si dos trayectorias repiten un tramo largo, el módulo puede dividirlas para asignar ese tramo a una sola fibra. En el modo Ridge, el perfil de intensidad ayuda a distinguir dos crestas cercanas. Si la señal se satura o desaparece, puede quedar en duda la identidad de la fibra.
5. **Dividir y medir.** Tras el filtrado por longitud, las líneas aceptadas guían la división de la máscara. La distancia y los cambios de intensidad influyen en los límites. En 2D también interviene la dirección local. Si una rama corta se descarta, sus píxeles pueden quedar asignados a la región vecina cuando ambas están conectadas.

### Dos casos para revisar en la imagen original

**¿Por qué aparece una fibra débil y otra igual de tenue queda fuera?** En la histéresis direccional en 2D, el umbral más alto identifica posibles puntos de partida. El más bajo permite continuar el trazado por una zona de señal débil si la dirección es compatible. Un tramo unido a una fibra brillante puede entrar en la máscara mientras que una fibra aislada con la misma intensidad queda fuera. Revise ambos casos si el tratamiento modifica la intensidad del marcaje.

**¿Cómo se separan dos fibras curvas que se tocan?** Imagine una fibra en forma de U. Su centro geométrico puede quedar en el espacio vacío entre los dos brazos. Por eso, el módulo usa las líneas centrales completas para dividir la región. Si dos líneas parecen avanzar juntas, examine la intensidad de lado a lado en varios puntos. Un valle persistente entre dos picos respalda la interpretación de que hay dos fibras. Si la señal se satura, quizá resulte imposible distinguirlas.

### Antes de analizar el lote

Repita la inspección en campos representativos de cada grupo, incluidos los de señal más débil. Guarde el pipeline `.cppipe`, la calibración, el canal, los pasos de preprocesamiento y ejemplos de las superposiciones. Registre los casos ambiguos. Mantenga criterios de análisis comparables entre grupos.

Si las fibras del grupo tratado parecen más cortas, vuelva a las regiones de señal débil. Si una trayectoria termina donde disminuye la intensidad y otra empieza poco después, la fragmentación aún puede explicar el resultado. Revise esas interrupciones antes de atribuir el acortamiento al tratamiento.

### Cómo citar los modos de histéresis

Al describir el análisis, indique **IdentifyFibers 1.0**, la dimensión de la imagen y el nombre exacto de la opción. Los nombres que se indican a continuación identifican combinaciones de pasos propias del plugin.

El plugin aplica el criterio de **Otsu (1979)** a las respuestas positivas del filtro de Sato. Si hay respuestas por debajo del primer umbral, vuelve a aplicar Otsu a ese subconjunto para obtener el umbral inferior. **Canny (1986)** describió el uso de dos umbrales para seguir bordes. **Steger (1998, sección 3.1)** describió cómo enlazar puntos de una línea teniendo en cuenta la dirección local. Estos trabajos son antecedentes metodológicos. Las reglas de selección y conexión de las fibras son propias de IdentifyFibers.

- **Directional hysteresis** en 2D acepta tramos débiles conectados a una señal fuerte mediante pasos compatibles con la dirección local de la fibra.
- **Ridge hysteresis** en 2D también examina el perfil de intensidad de la imagen de entrada. Si aparece un valle entre dos crestas, el módulo limita el crecimiento de la máscara para evitar que se rellene el valle.
- **Sato + hysteresis** en 3D usa los 26 vecinos de cada vóxel para propagar la máscara sin exigir alineación local en esta etapa. **Sato + ridge hysteresis** también evalúa el contraste local y el espaciado físico al buscar tramos débiles o crestas vecinas.

### Referencias

IdentifyFibers 1.0 es una implementación independiente en Python que combina el realce de Sato con un método de trazado inspirado en FIRE (*Fiber Extraction*). El método original sirve de base para la estrategia de trazado. No se ha demostrado la equivalencia numérica con CT-FIRE.

- Stein AM, Vader DA, Jawerth LM, Weitz DA, Sander LM (2008). [An algorithm for extracting the network geometry of three-dimensional collagen gels](https://doi.org/10.1111/j.1365-2818.2008.02141.x). *Journal of Microscopy*, 232, 463–475.
- Sato Y et al. (1998). [Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images](https://doi.org/10.1016/S1361-8415%2898%2980009-1). *Medical Image Analysis*, 2, 143–168.
- Otsu N (1979). [A Threshold Selection Method from Gray-Level Histograms](https://doi.org/10.1109/TSMC.1979.4310076). *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62–66.
- Canny J (1986). [A Computational Approach to Edge Detection](https://doi.org/10.1109/TPAMI.1986.4767851). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 8(6), 679–698.
- Steger C (1998). [An Unbiased Detector of Curvilinear Structures](https://doi.org/10.1109/34.659930). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 20(2), 113–125.

[Validación y límites](../VALIDATION.md#resultados-y-límites) · [Créditos](../NOTICE.txt) · [Licencia de FIRE](../LICENSE_FIRE.txt)

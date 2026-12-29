# IdentifyFibers 2.0.0rc1

**Español** · [Português](manual.pt-BR.md) · [English](manual.en.md) · [Inicio](../README.es.md)

Quiere saber si las fibras se acortaron después de un tratamiento. En la imagen de la muestra tratada, la señal también es más débil. Si el programa pierde la señal a mitad de una fibra, puede contar dos fragmentos cortos. **¿Cómo distinguir un cambio en la muestra de un error de trazado?**

Elija una fibra aislada, un tramo de señal débil y un cruce. Marque dónde espera encontrar los extremos. Use esos mismos tres lugares para evaluar cada ajuste. Los nombres en inglés de este manual coinciden con los que aparecen en CellProfiler 4.2.8.

Seleccione el canal en escala de grises y revise la longitud mínima pertinente para su pregunta. En un módulo **IdentifyFibers** nuevo, **Estimate per image** mide anchuras aparentes y elige el intervalo de filtros. Los métodos iniciales son **Ridge hysteresis** en 2D y **Sato + ridge hysteresis** en 3D.

Esta versión aplica filtros de imagen, perfiles de intensidad y reglas geométricas. Funciona localmente con las bibliotecas de CellProfiler, sin modelos entrenados, instalaciones adicionales ni MATLAB. Puede recibir un mapa externo. Para evitar el aprendizaje automático en todas las etapas, utilice el canal original o una máscara obtenida mediante umbralización.

Probamos esta versión candidata con CellProfiler 4.2.8 en Linux. Quedan pendientes las pruebas nativas en Windows y macOS. Los pipelines de la versión 1.0.1 conservan su método y sus anchuras fijas. Guarde los cambios en otro archivo.

**Ir a** · [Primera prueba](#1-haga-la-primera-prueba) · [Umbral en 2D](#2-elija-la-escala-y-el-umbral-en-2d) · [Calibración 3D](#3-calibre-una-pila-z) · [Máscaras](#4-use-una-región-o-una-máscara) · [Solución de problemas](#5-corrija-el-problema-que-observa) · [Columnas del CSV](#6-elija-la-medida-que-responde-a-su-pregunta) · [Orientación](#7-interprete-la-orientación-y-el-alineamiento) · [Método y referencias](#8-comprenda-el-procesamiento-y-documente-el-análisis)

## 1. Haga la primera prueba

**Mário Costa Cruz y colaboradores · Microscopía para investigación** · [Privacidad](privacy.es.md)

**Cómo obtener y verificar el plugin.** En [GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases), elija `2.0.0rc1` para probar el análisis preliminar o `1.0.1` para reproducir la referencia anterior. En **Assets**, seleccione el archivo que termina en `-Plugin.zip`. Los paquetes **Source code** son copias automáticas del código. Los ejemplos siguientes usan la versión candidata 2.0.0rc1.

Antes de extraerlo, compare el SHA-256 del ZIP con la línea de la versión elegida. Si los valores difieren, detenga la instalación. El hash permite verificar la integridad del archivo. No es una firma digital.

```text
869174b5c966bdafb499049f7273ae3e294b42d492890eceb3fe97108a986bcd  IdentifyFibers-1.0.1-Plugin.zip
4ef60b824b621e9da5a90d7440de8fa4c7adb31a56de279a1305de6289a30002  IdentifyFibers-2.0.0rc1-Plugin.zip
```

Desde la carpeta del ZIP, ejecute uno de estos comandos. Cambie el nombre si usa la versión 1.0.1.

| Sistema | SHA-256 |
|---|---|
| macOS | `shasum -a 256 IdentifyFibers-2.0.0rc1-Plugin.zip` |
| Windows PowerShell | `Get-FileHash .\IdentifyFibers-2.0.0rc1-Plugin.zip -Algorithm SHA256` |
| Linux | `sha256sum IdentifyFibers-2.0.0rc1-Plugin.zip` |

**Empiece con tres fibras simuladas.** Al subir el umbral, la más tenue suele ser la primera en desaparecer. Siga cada una de un extremo al otro.

1. Extraiga el paquete. En **Preferences → Plugins Directory**, seleccione `active_plugins`. Mantenga `identifyfibers.py`, `estimatefiberwidths.py` y la carpeta completa `identifyfibers_engine` juntos. Retire las versiones antiguas y reinicie CellProfiler.
2. Abra [Run.cppipe](../examples/QuickStart/2D/Run.cppipe). En **Images**, añada solo [Field.tif](../examples/QuickStart/2D/input/Field.tif). Elija una carpeta de salida vacía.
3. Entre en **Test Mode**. Active el icono del ojo y pulse **Step** hasta ejecutar **IdentifyFibers**. Con **Parameter setup → Estimate per image** busque tres trayectorias, incluida la más tenue.
4. Salga del modo de prueba y pulse **Analyze Images**. En `Image.csv`, compruebe las columnas `FiberSetup_*`. En `Fibers.csv`, cada fila corresponde a un objeto.

### ¿De dónde sale el intervalo de anchuras?

Abra [Preview.cppipe](../examples/QuickStart/2D/Preview.cppipe) con [Field.tif](../examples/QuickStart/2D/input/Field.tif). **Measurement → EstimateFiberWidths** toma perfiles sin trazar fibras. Es opcional. **IdentifyFibers** ya realiza el muestreo si selecciona la estimación automática.

![Tres fibras con círculos en los puntos de muestreo y un gráfico de las anchuras aparentes](assets/preview2d.png)

Imagine una línea corta que cruza la fibra de un lado al otro. La intensidad aumenta, llega a un máximo y disminuye. La anchura a media altura (*full width at half maximum*, FWHM) es la distancia entre las dos posiciones a mitad de camino entre el fondo local y el pico. El desenfoque óptico, el marcaje y los haces influyen en esta medida.

Los 57 círculos representan 57 perfiles de las mismas tres fibras. La mediana fue de 7,24 px. El intervalo de 1 a 13 px permite buscar detalles finos y estructuras más anchas. El gráfico ordena los perfiles por anchura. El eje vertical indica la fracción acumulada. Busque la mediana en el 50 %.

### ¿Cuándo conviene usar un intervalo común?

Si un tratamiento cambia el grosor de las fibras, adaptar el intervalo a cada campo puede cambiar la población detectada. Haga una prueba con ambos grupos. Compruebe la fibra más fina, un haz y una zona de señal tenue. Elija el criterio antes del análisis final.

| En **Parameter setup** | Cuándo elegirlo |
|---|---|
| **Estimate per image** | Para explorar los datos. Cada ciclo empieza con un muestreo nuevo. Si falta señal, nunca se reutiliza la estimación de otro campo. |
| **Estimate from reference** | Para transferir el intervalo de un campo representativo. En **NamesAndTypes**, proporcione una referencia independiente en cada ciclo. Mantenga las mismas dimensiones, muestreo y condiciones de adquisición. La referencia usa su propia máscara. |
| **Fixed widths** | Para repetir un intervalo ya revisado. También permite introducir los límites manualmente. |

**Para guardar una estimación**, ejecute **IdentifyFibers** en **Test Mode** con una de las dos primeras opciones. Tras una estimación válida, seleccione de nuevo el módulo y pulse **Fix last estimate**. La opción cambia a **Fixed widths**. Guarde otra copia del pipeline. El botón transfiere los límites con toda su precisión y, cuando corresponda, el número de escalas 2D. Los umbrales automáticos siguen respondiendo a la señal de cada región. Revise **NamesAndTypes** si ya no necesita la referencia.

**EstimateFiberWidths** deja los demás módulos intactos. Para copiar los ajustes manualmente, elija el mismo detector y utilice los valores sin redondear de `Image.csv`. Consulte los [ocho ejemplos](../examples/QuickStart/README.md).

Para comprobar la compatibilidad, abra [Fiber2D_demo](../demo/Fiber2D_demo.cppipe) con [2B_D9_ROI2.tif](../tests/fixtures/2B_D9_ROI2.tif). El ejemplo con Otsu utiliza anchuras fijas y produjo 105 objetos en Linux. La imagen de colágeno de abajo muestra otro campo.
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

**Antes de procesar recortes pequeños**, pruebe una referencia con más fibras aisladas a la misma escala. Solo el 22,2 % de los 12.641 recortes de piel por generación de segundo armónico tuvo soporte. El solapamiento con el área anotada disminuyó con el ajuste automático. Examine los campos completos si están disponibles y evalúe la transferencia del intervalo a los recortes.

**Revise los bordes.** Dividimos tres imágenes de colágeno de UW–LOCI en recortes sin solapamiento. La estimación encontró suficientes perfiles en los 24 recortes de 128 × 128 px y en 54 de los 96 recortes de 64 × 64 px. Incluso al usar el intervalo del campo completo, la concordancia de los ejes con la anotación disminuyó en los recortes menores. Si una fibra atraviesa la región de interés, conserve el entorno durante el trazado. Documente cómo tratará los objetos que cruzan el borde.

Compruebe los círculos sobre varias fibras aisladas del canal analizado. Si predominan en haces o puntos brillantes, mida transversalmente algunas fibras aisladas. Si tienen entre 2 y 5 px de anchura, pruebe ese intervalo en **Fixed widths**.

![La anchura se mide de lado a lado. La trayectoria sigue la curva. Un cruce breve difiere de un tramo compartido](assets/geometry.es.svg)

### Cuatro ajustes que cambian el resultado

Elija **Fixed widths** para ver las anchuras. La tabla muestra sus valores iniciales en 2D. Con **Estimate per image**, el intervalo puede variar. Abra **Show advanced settings** para ajustar el factor de corrección y el número de escalas cuando corresponda. Las anchuras medidas pueden quedar fuera del intervalo de filtrado.

| Control | Valor inicial | Qué cambia al ajustarlo |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Al aumentarlo, las estructuras finas influyen menos. Al reducirlo, puede recuperarlas junto con el ruido. Por debajo de 1 px, la escala más fina del filtro sigue siendo la misma. |
| **Maximum expected fiber width** | 8 px | Al aumentarlo, se favorecen las estructuras anchas y pueden fusionarse fibras vecinas. Reducirlo ayuda a mantenerlas separadas, pero puede perder fibras gruesas. |
| **Threshold correction factor** | 1 | Al reducirlo, se incluyen tramos débiles y más fondo. Al aumentarlo, se excluye fondo y pueden acortarse los extremos. Examine ambos efectos. |
| **Minimum fiber length** | 15 px | Al aumentarlo, se descartan trayectorias cortas, incluidas ramas reales. Al reducirlo, se conservan fragmentos. En Coherence hysteresis también modifica la estimación del fondo. |

### Cuándo cambiar de método

Empiece con **Ridge hysteresis** en **Threshold method**. Compare con **Otsu** o **Li** si el fondo es uniforme. Si ve que la fibra atraviesa un tramo tenue, pruebe **Directional hysteresis**. El factor de corrección modifica los dos umbrales en los tres modos de histéresis en 2D. [Cómo citar los modos de histéresis](#cómo-citar-los-modos-de-histéresis).

[Oriented tracks](../examples/Tracks/README.md)

**¿Cambia el trazado de fibra en un cruce?** Abra **IRM_Oriented.cppipe**. Añada solo el TIFF ya invertido de **examples/IRM/input**. Ejecute **IRM_Coherence.cppipe** en el mismo campo y guarde los resultados en otra carpeta. Los controles en Linux producen 80 y 71 objetos, respectivamente, para 65 máscaras. Use los recuentos para verificar la instalación. Siga ambos extremos de un microtúbulo para evaluar su identidad.

Elija **Oriented tracks** en **Threshold method**. Mida el ancho perpendicular a una fibra aislada. Aumentar los anchos favorece fibras gruesas y puede unir vecinas. Aumentar **Minimum fiber length** también alarga el filtro y puede ocultar curvas. Redúzcalo para buscar fibras cortas y compruebe si aparecen fragmentos. **Maximum crossing deflection** limita los cambios de dirección. Auméntelo con cuidado si el trazado se detiene en las curvas. Cambie un valor cada vez y compruébelo en otras imágenes.

En **Show advanced settings**, active **Create a 2D tracing review image?**. Los puntos blancos indican centros compartidos. Cada píxel de región sigue asignado a un solo objeto. **Fiber_SharedCenterPixels** cuenta las posiciones distintas que cada eje aceptado comparte con otros. **FiberEvidence_CrowdedGroups** cuenta los grupos con más de 16 extremos en competencia donde se omitió la unión adicional. Un valor de cero no garantiza una identidad correcta.

**¿Ve muchos trayectos cortos en el fondo granular?** Pruebe **Coherence hysteresis** si hay filamentos brillantes y aislados. Siga una fibra corta y dos vecinas antes y después del cambio. Esta opción funcionó bien en las [imágenes invertidas de microtúbulos](../examples/IRM/README.md). En redes de colágeno y actina se perdieron numerosos tramos anotados. Un recuento menor puede deberse tanto a la eliminación del fondo como a la pérdida de fibras.

En este modo, **Minimum fiber length** también determina la escala para estimar el fondo y el intervalo para estimar la dirección. Al modificarlo, puede cambiar el contorno de una fibra que se conserva. Las intensidades proceden de la imagen de entrada. Si la invierte, las medidas reflejarán la señal invertida.

**Manual** aplica un umbral al realce normalizado de 0 a 1. Su valor inicial es 0,15. **Percentile** usa la posición en la distribución de los valores de realce y comienza en el percentil 75. Al aumentar estos valores, la selección se vuelve más restrictiva. Elegir el percentil 75 no significa que vaya a conservar el 75 % de las fibras.

### Un ejercicio con la misma imagen

Para reproducir la tabla, use [2B_D9_ROI2.tif](../tests/fixtures/2B_D9_ROI2.tif) con las anchuras fijas de los tres pipelines. El archivo `Field.tif` del primer ejemplo contiene fibras simuladas y produce otros valores. Compare [demo/Fiber2D_demo.cppipe](../demo/Fiber2D_demo.cppipe), [demo/Fiber2D_hysteresis.cppipe](../demo/Fiber2D_hysteresis.cppipe) y [demo/Fiber2D_ridge.cppipe](../demo/Fiber2D_ridge.cppipe) en carpetas de salida separadas.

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

### Cómo revisar un contacto en 2D

Cuando dos haces de colágeno se tocan, la máscara puede parecer correcta aunque el trazado de uno termine en el otro. Elija dos extremos antes del contacto y siga cada fibra hasta el lado opuesto. Compare la imagen original, las líneas centrales y las regiones. En una proyección pueden coincidir fibras situadas a distintas profundidades.

Ejecute **Ridge hysteresis** y guarde el resultado. En una copia del pipeline, seleccione **Threshold method → Ridge + contact check** sin modificar los demás parámetros. El plugin busca cuatro ramas y dos perfiles de intensidad distinguibles a lo largo del contacto. Cuando la evidencia lo permite, vuelve a trazar las fibras dentro de la máscara. Compruebe los extremos de nuevo. Los números de los objetos pueden cambiar entre análisis.

- **Fiber_ContactRefined** vale 1 si se rehízo la trayectoria. El valor 0 también se observa cuando no se pudo resolver el contacto.
- **Fiber_SharedCenterlineFraction** indica la fracción de píxeles distintos de la línea central que también recorre otra trayectoria aceptada dentro del mismo objeto parental. Un cruce real puede producir un valor positivo. Las fibras paralelas pueden intercambiar su identidad sin compartir píxeles.

Tanto **Ridge + contact check** como **Ridge + transverse support** exportan las dos columnas. Úselas para orientar la revisión. Eliminar todas las fibras marcadas puede descartar cruces reales. Registre el método y aplique los mismos criterios a todos los grupos.

Abra el [ejemplo de contacto](../examples/Contact/README.md) para comparar señales distinguibles con señales coincidentes.

### Cuándo un perfil transversal permite separar dos fibras

Siga dos fibras de colágeno que discurran en paralelo. Observe la imagen de entrada en sentido perpendicular al haz. ¿Ve dos máximos de intensidad con un descenso entre ambos? Si ese descenso persiste a lo largo del haz, pruebe [Ridge + transverse support](../demo/Fiber2D_transverse.cppipe) en **Threshold method** en una copia del pipeline. Mantenga el intervalo de anchuras, el factor de corrección y la longitud mínima. Compruebe que cada línea llegue a los extremos esperados y se mantenga dentro de su propio objeto.

Incluya en la revisión una fibra fina y tenue. El criterio que reconoce el valle también puede estrechar la máscara o eliminar la fibra de menor intensidad. En los campos de actina disminuyó la recuperación de ambas etiquetas. Si desea medir la fracción de tejido ocupada por fibras, evalúe la concordancia de área en regiones anotadas antes de elegir el modo.

En la imagen 2D incluida, **Ridge hysteresis** encuentra 225 objetos y la opción transversal encuentra 224. Dos recuentos similares pueden ocultar límites distintos. [Compare las regiones y las líneas centrales](../tools/COMPARE.md#español).

## 3. Calibre una pila Z

La estimación mide anchuras aparentes. Para convertir distancias en micrómetros, consulte los metadatos de adquisición. En el ejemplo siguiente, el lado de cada píxel XY mide 0,25 µm y la distancia entre planos es de 0,80 µm.

Abra [demo/Fiber3D_demo.cppipe](../demo/Fiber3D_demo.cppipe) y cargue solo [demo/fiber_phantom.ome.tif](../demo/fiber_phantom.ome.tif). El volumen sintético contiene tres fibras. En la proyección XY, dos de ellas parecen cruzarse. En la vista XZ se aprecia que pasan a distintas profundidades.

![Proyección XY, trayectorias en XY y vista XZ del volumen sintético](../demo/phantom_views.png)

### Convierta la calibración una sola vez

Consulte los metadatos de la adquisición. Use la distancia entre planos consecutivos. En este ejemplo, cada píxel mide 0,25 µm en X e Y. La separación entre planos es de 0,80 µm. Divida cada dimensión por el tamaño del píxel en Y. Para Z, la razón es **0,80 ÷ 0,25 = 3,2**.

| Dónde | Qué introducir o comprobar en este ejemplo |
|---|---|
| **NamesAndTypes** | **Process as 3D? → Yes**. En **Relative pixel spacing**, use X = 1, Y = 1 y Z = 3.2. |
| **IdentifyFibers** | **Image dimensionality → 3D volume**. En **Y pixel size (µm)**, escriba `0.25`. El valor inicial de cero indica que falta la calibración. |
| `Image.csv` | Compruebe `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` y `Fiber3D_VoxelSizeZ_um`. Deben ser 0,25, 0,25 y 0,80 µm, respectivamente. |

Use un canal y un tiempo por volumen. **Para píxeles rectangulares**, elija **Enter X and Z spacing directly? → Yes** e introduzca X, Y y Z en µm en el plugin y en la vista previa. En las pruebas, CellProfiler 4.2.8 pudo invertir el orden de X e Y al pasar los espaciados relativos a un módulo. La entrada directa solo afecta al módulo actual. Verifique la calibración de los demás módulos por separado.

**Mantenga la misma configuración de importación.** En un gel de colágeno la estimación con los valores enteros originales dio lugar a 50 trayectorias. Con la imagen convertida por CellProfiler obtuvimos 58. Al fijar cualquiera de los dos intervalos, las etiquetas coincidieron en ambas representaciones. El gel carecía de anotaciones individuales. Use el mismo pipeline, lector, canal y tratamiento de intensidad en la vista previa y en la medición.

En [QuickStart 3D](../examples/QuickStart/3D/Preview.cppipe), cargue solo [Field.ome.tif](../examples/QuickStart/3D/input/Field.ome.tif). X = 0,50 µm, Y = 0,25 µm y Z = 0,80 µm. La vista previa muestra un plano adquirido. Las estadísticas resumen 78 perfiles de los planos muestreados. Las dos fibras están a distintas profundidades. La inclinación y la resolución axial limitan la interpretación de la anchura.

![Plano adquirido con una fibra. Las estadísticas de la derecha resumen todos los planos muestreados](assets/preview3d.png)

### Qué resultados esperar

En `Fiber3D_demo` con **Sato + Otsu**, las tres longitudes son aproximadamente **19,25, 20,50 y 23,68 µm**. El ejemplo utiliza anchuras fijas de 0,6 a 1,5 µm y longitud mínima de 4 µm. Un módulo nuevo comienza con una longitud mínima de 3 µm. Revise este criterio según su pregunta biológica.

En **3D segmentation source**, pruebe [Sato + hysteresis](../demo/Fiber3D_hysteresis.cppipe) cuando desaparezca un tramo visible y [Sato + ridge hysteresis](../demo/Fiber3D_ridge.cppipe) cuando dos fibras se acerquen o una curva pierda intensidad. Revise los planos anteriores y posteriores a la interrupción. La tabla resume toda la pila. Los ejemplos 3D exportan las medidas. Añada **SaveImages** si quiere guardar el trazado. [Cómo citar los modos de histéresis](#cómo-citar-los-modos-de-histéresis).

Para trabajar con dos volúmenes reales de colágeno tipo I, use [demo/Fiber3D_gel_Rossen.cppipe](../demo/Fiber3D_gel_Rossen.cppipe) y los [dos archivos TIFF externos](../demo/gel_sources.json). La calibración es específica de estos archivos.

### ¿Continúa la curva cuando disminuye la señal?

Elija una fibra curva con ambos extremos visibles y una interrupción que parezca real. Abra [Sato + ridge hysteresis](../demo/Fiber3D_ridge.cppipe) y [Sato + continuity](../demo/Fiber3D_continuity.cppipe) con el mismo volumen. Sustituya la calibración del ejemplo por la de la adquisición. Cambie solo **3D segmentation source**. Avance y retroceda en Z. Un trayecto plausible sigue el arco entre los extremos sin desviarse hacia una fibra vecina más brillante.

Siga una rama en planos consecutivos. En **Sato + continuity**, dos fragmentos de una misma región pueden formar una sola trayectoria antes de aplicar el filtro de longitud. Cada extremo debe apuntar al otro y tener una única pareja compatible. La conexión requiere contraste local en vóxeles ya segmentados. La búsqueda alcanza como máximo la anchura máxima prevista, en unidades físicas. Al aumentar la anchura se amplía la búsqueda, por lo que conviene medir primero fibras aisladas. Una fibra vecina brillante o una unión pueden favorecer una conexión errónea. Compare la misma región con Ridge y examine ambos lados del encuentro.

En **Centerlines**, el blanco indica un vóxel visitado por al menos dos trayectos aceptados. **Shared center sites** cuenta cada uno de estos vóxeles una sola vez aunque coincidan tres trayectos. Si un único trayecto vuelve a la misma posición, el recuento no aumenta. Un punto blanco aislado puede indicar un cruce. Examine las secuencias de puntos blancos en los cortes adyacentes. Si dos fibras se han fusionado en un solo trayecto, puede que no haya puntos blancos.

**Fiber objects** sigue asignando cada vóxel a una sola región. El esqueleto guardado es binario. El indicador de la vista 3D no crea objetos, elimina vóxeles ni modifica las medidas exportadas. Para obtener las coordenadas y los identificadores en una imagen aislada, use la [herramienta de comparación](../tools/COMPARE.md#español).

## 4. Use una región o una máscara

En imágenes en escala de grises, el módulo estima un intervalo común para el campo y respeta la máscara y el área de los objetos seleccionados. En la extracción, cada región puede tener su propio umbral. Al proporcionar una máscara binaria o un mapa de probabilidades para la segmentación, se omite la estimación.

**Quiero medir las fibras dentro de cada región de tejido.** En **Analyze fibers in**, seleccione **Within objects** y elija los objetos que delimitan las regiones en **Select parent objects**. Estos objetos deben estar definidos antes de ejecutar IdentifyFibers y no pueden superponerse. Si una fibra atraviesa dos regiones, puede aportar un segmento a cada una. Para seguirla a lo largo del campo, use **Entire image**.

**Ya tengo una máscara binaria.** Mantenga la imagen en escala de grises como entrada para medir la intensidad y seleccione la máscara en el campo correspondiente. Compruebe que ambas imágenes tengan el mismo tamaño y estén alineadas.

| Modo | Qué ocurre con la máscara |
|---|---|
| **CellProfiler binary image** en 2D | La máscara define qué píxeles pertenecen al primer plano. El cierre morfológico y el filtro de área siguen activos. Use un radio de 0 y un área mínima de 1 px² para evitar estos dos cambios. Puede seguir consultando el realce de Sato. |
| **CellProfiler binary volume** en 3D | La máscara debe tener el mismo espaciado que la pila. El módulo omite el realce y no genera `FiberEnhanced`. La anchura máxima sigue ayudando a estimar la dirección en los puntos donde se encuentran las fibras. |

### Localice las fibras con un mapa y mida la señal original

**¿Para qué sirve el mapa de probabilidad?** El mapa aporta valores de 0 a 1 en la misma cuadrícula que la imagen. IdentifyFibers aplica el umbral al mapa y mide la intensidad en el canal original. El plugin no entrena ni ejecuta modelos predictivos. Si utilizó un modelo externo, descríbalo por separado.

Un clasificador puede reconocer una fibra tenue aunque su intensidad cambie a lo largo del trazado. Para conservar esta variación, elija el canal original en **Select the input fiber image**. Cargue otro canal con la probabilidad de que cada píxel o vóxel pertenezca a una fibra. Elija **Fiber probability map**, seleccione ese canal y defina **Minimum foreground probability**. Pruebe el [ejemplo en 2D o 3D](../examples/Workflow11/README.md#español).

Use valores finitos en escala de grises entre 0 y 1. Compruebe los valores tras la importación. El mapa debe tener valores finitos en toda la intersección de las máscaras de ambos canales, incluso fuera de los objetos parentales. Con un umbral de 0,5 se incluye una muestra de 0,5. El umbral debe ser mayor que 0 y puede llegar a 1. Aumentarlo puede separar fibras vecinas o interrumpir fibras tenues. Reducirlo puede recuperar extremos o unir estructuras cercanas. Elija el umbral en campos de calibración y manténgalo al comparar grupos. Evite usar identificadores de objetos como probabilidades. Para una máscara binaria, elija el modo binario.

Registre los canales antes de empezar. Compruebe un detalle cerca del borde y otro en el centro. Las dimensiones, el espaciado relativo y los metadatos de recorte permiten detectar algunos errores. Dos imágenes del mismo tamaño aún pueden estar desplazadas. El trazado utiliza la intersección de las máscaras. En 2D se desactiva el cierre, se mantienen el área y la longitud mínimas y se puede revisar el realce. En 3D se omite el realce. La transformada rápida de Fourier (FFT) global sigue usando la señal original y su máscara.

### Compruebe qué se midió

En **Show advanced settings?** active las opciones que respondan a su pregunta.

| Pregunta | Opción | Interpretación |
|---|---|---|
| ¿Dónde se interrumpió el trazado? | **Create a 2D tracing review image?** | Guarde `FiberReview` con SaveImages. El verde indica regiones aceptadas, el cian indica ejes y el blanco señala centros compartidos. El amarillo identifica trayectos cortos descartados, el magenta indica esqueleto sin cubrir y el gris muestra otros píxeles candidatos sin asignar. El color por sí solo no explica todas las interrupciones. |
| ¿Depende el objeto del umbral? | **Test sensitivity to the 2D threshold?** | Los métodos automáticos repiten el análisis con dos factores. Un factor de 1 con una variación del 5 % produce 0,95 y 1,05. Si los límites restringen ambas pruebas, compruebe que los umbrales efectivos cambiaron. |
| ¿Qué espacio hay entre las regiones? | **Measure space between accepted fibers?** | Examine juntos la ocupación, la fracción de fondo evaluable y la distancia. La pérdida de fibras tenues también puede aumentar la separación medida. |

Para cada región, `Fiber_StabilityScore` guarda el menor índice de Dice de las dos comparaciones. Dice es el doble del área común dividido por la suma de las áreas. Cada región debe ser la única mejor pareja de la otra. Si en una repetición falta la pareja o hay empate, el valor es cero y `Fiber_LengthRange_px` queda indefinido. En los demás casos, el intervalo es la diferencia entre la longitud máxima y la mínima del eje en los tres análisis. Un artefacto también puede alcanzar 1. Esta prueba mide la sensibilidad a un ajuste y añade dos ejecuciones. Evite usarla como único criterio para seleccionar fibras reales.

`FiberNetwork_OccupiedFraction` es la fracción del área o volumen válido que ocupan las regiones aceptadas. Para cada centro de fondo se busca el centro más cercano **dentro de una región aceptada** del mismo objeto parental, cuando corresponda. Su distancia entra en el promedio solo si es estrictamente menor que la distancia al primer centro excluido o exterior. `FiberNetwork_UncensoredVoidFraction` indica la fracción de fondo que cumple el criterio. `FiberNetwork_MeanVoidClearance_px` o `_um` agrupa los centros elegibles en píxeles o micrómetros. Si ninguno cumple el criterio, la media queda indefinida. La máscara y el campo de visión influyen en esta medida. No estima el diámetro de los poros.

**Durante el ajuste.** Test Mode puede reutilizar la respuesta de Sato si no cambian la señal, el dominio ni los parámetros del filtro. Cambie un ajuste cada vez y observe los mismos puntos. La memoria compartida admite hasta 64 MiB. Las respuestas más grandes se recalculan. Las etapas posteriores se ejecutan de nuevo.

## 5. Corrija el problema que observa

### ¿Se aceptó la estimación?

Se requieren al menos tres perfiles válidos. En 2D los perfiles de pico único deben superar en número a los de doble pico. Estos criterios protegen frente a muestreos escasos y fibras vecinas mal separadas. Una sola fibra puede aportar varios perfiles.

- **Fallback** indica que el módulo recurrió al intervalo estándar de 1 a 8 px en 2D o de 0,5 a 2 µm en 3D. Compruebe el canal y el contraste antes de aceptar el resultado.
- Si el intervalo estándar queda completamente fuera del muestreo lateral o del tamaño del volumen, el análisis se detiene. También se detiene si la referencia es insuficiente. Revise las unidades, elija otro campo o fije los límites.
- **Fix last estimate** aparece tras una estimación válida en el propio **IdentifyFibers** en **Test Mode**. Ejecute el módulo de nuevo si cambió algún parámetro. La vista previa solo exporta medidas.

Compare los mismos puntos antes y después de cada cambio. En **Show advanced settings?**, elija **Yes** para ver los controles adicionales. Al ocultarlos, se conservan los valores configurados.

| Qué observa | Primera prueba | Qué comprobar después |
|---|---|---|
| Una fibra termina a mitad de un tramo visible | Compare el realce con la imagen original. Pruebe la histéresis antes de reducir la longitud mínima. | ¿La trayectoria recuperada sigue la señal? ¿Alguna conexión atraviesa una región sin señal? |
| Dos fibras paralelas forman una franja ancha | Examine perfiles de intensidad perpendiculares a las fibras en varios puntos. En 2D, pruebe **Closing radius** con un valor de 0. | Si persisten dos picos, compare con el modo Ridge. Si solo hay un pico, registre la separación como incierta. |
| Dos colores recorren la misma fibra | Siga cada color hasta ambos extremos y, en 3D, examine los planos vecinos. | Un contacto breve puede ser un cruce. Un tramo largo compartido puede indicar que la fibra se trazó dos veces. |
| La línea es correcta, pero la región invade la fibra vecina | En 2D, ajuste **Direction guidance for object boundaries**. | El límite debe seguir la señal. Este ajuste conserva la trayectoria y la anchura estimada en la máscara. |
| Hay muchos puntos o tramos cortos | Para manchas aisladas en 2D, aumente el área mínima. Para trayectorias cortas, aumente la longitud mínima. | Compruebe si las ramas cortas que le interesan siguen presentes. |

**¿Cómo reducir el tiempo en 2D?** Si solo necesita la longitud y la anchura de cada fibra, desactive **Calculate image-based FFT orientation?** y retire los pasos de **SaveImages** que requieran las salidas de la FFT. Mantenga la opción activa para medir la orientación global. Las medidas se calculan de inmediato. Por lo general, los gráficos se dibujan al primer uso. Cuando la copia de la imagen y el espectro juntos superan los 64 MiB, el informe se dibuja de inmediato para liberar esos datos. Mida el tiempo de todo el flujo, incluida la escritura de archivos. Reducir la resolución puede hacer que dos fibras próximas sean indistinguibles. [Tiempos y pruebas](../VALIDATION.md#español)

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

### El recuento puede mantenerse aunque cambie la longitud

Abra **Paralelas** en el [comparador local](../examples/Checks/Inspect.html). Ambos paneles muestran dos objetos, pero una de las líneas termina antes. ¿Qué ocurriría al comparar la longitud media si este error afectara solo a las muestras tratadas?

Active **Show advanced settings?**. Utilice una copia del pipeline, mantenga el mismo campo y cambie una opción por vez. Si analiza **Within objects**, examine los límites del objeto padre. Una fibra que los atraviesa puede medirse por fragmentos. [Repita los ejemplos](../examples/Checks/README.md).

| Lo que observa | Opción que puede probar | Qué comprobar en la imagen original |
|---|---|---|
| Una trayectoria gira hacia el otro brazo de una X | **Reassess four-arm junctions?** | Siga cada brazo antes y después del contacto. Una Y puede ser una ramificación real. Revise los trazados con `Fiber_JunctionRefined` igual a 1. |
| Una de las paralelas termina antes | **Separate parallel ridges with a valley?** | Busque dos máximos separados por una banda oscura en varias secciones transversales. Una estructura hueca también puede producir este perfil. Revise `Fiber_ValleyRefined` igual a 1. |
| Hay señal débil entre extremos alineados | **Link tips across weak signal?** | Compruebe una interrupción real en el mismo campo. El desenfoque puede hacer que dos extremos parezcan continuos. Ordene por `Fiber_InferredLength`. |
| El contraste disminuye progresivamente en Z | **Compensate for contrast loss with depth?** | Compare planos superficiales y profundos con un control de marcaje uniforme si está disponible. La cantidad de fluoróforo también puede variar por razones biológicas. |

**¿Dónde aparecen los controles?** En 2D, las opciones de extremos y cruces requieren una imagen en escala de grises. La separación de paralelas requiere **Ridge hysteresis** o **Ridge + contact check**. En 3D, seleccione **Sato + ridge hysteresis** o **Sato + continuity**. Una opción activa sigue visible al ocultar los ajustes avanzados. Revise las opciones guardadas si cambia de método y luego vuelve al anterior.

**¿Qué longitud se mide?** En 2D, `Fiber_CenterlineLength` sigue todo el trazado. Si hay una unión, `Fiber_ObservedLength` suma los arcos observados y `Fiber_InferredLength` mide el conector en píxeles. Solo la longitud observada cuenta para el mínimo. Una unión puede dar el mismo identificador a dos regiones desconectadas sin añadir píxeles de señal entre ellas. Si el análisis requiere objetos conexos, mantenga esta opción desactivada. Para medir la longitud directamente respaldada por la señal, use la columna observada e informe por separado la fracción inferida.

**Anchura e intensidad.** Con la prueba de paralelas, `Fiber_AssignedWidthMean` estima la anchura dentro de la región exclusiva de cada objeto. Es el doble de la distancia media al exterior de la región en los píxeles del eje que pertenecen al objeto. La anchura de la máscara completa puede incluir a la fibra vecina. La intensidad se mide en los píxeles o vóxeles originales. Al cambiar el contorno puede cambiar la intensidad integrada.

**¿Cómo comprobar la compensación en Z?** La detección reduce la contribución de las regiones más brillantes hacia el extremo más tenue respaldado por los datos. También descuenta la deriva del fondo si es consistente y supera la variación del ruido. `Fiber3D_DepthLogSlopePerUm` es la pendiente del logaritmo del contraste por µm. Un valor negativo indica pérdida de señal al aumentar Z. Cero indica que el algoritmo se abstuvo. `Fiber3D_DepthBackgroundRange` indica la amplitud del desplazamiento aplicado al fondo en las unidades de intensidad de la imagen. Cada región comparte una estimación que se repite en las filas de sus objetos. Evite tratar esas filas como réplicas independientes.

Los indicadores registran decisiones del algoritmo. Revise ambos extremos y el trayecto intermedio para evaluar la identidad. Guarde el pipeline e indique las opciones activas aunque el recuento parezca correcto.

## 6. Elija la medida que responde a su pregunta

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

**[Compare 12 resultados en el mismo campo anotado](assets/Compare.html)**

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

## 7. Interprete la orientación y el alineamiento

Imagine dos grupos con el mismo número de fibras. Las de un grupo son horizontales y las del otro, verticales. El alineamiento global puede ser cercano a cero, aunque cada grupo esté bien organizado. Antes de concluir que se perdió la organización, examine la distribución de los ángulos.

**Fibras individuales en 2D.** `Fiber_Orientation` describe el eje principal de la trayectoria. La horizontal corresponde a 0°, la vertical a 90° y el eje Y crece hacia abajo. Como no hay un extremo que marque el inicio biológico de la fibra, 0° y 180° representan el mismo eje. `FiberSummary_AlignmentCoefficient` da el mismo peso a cada orientación válida. Su valor se aproxima a 1 cuando los ejes coinciden. Si las direcciones se anulan entre sí, la media axial y `FiberSummary_OrientationSD` quedan indefinidas.

**Imagen en 2D.** La transformada rápida de Fourier (FFT) estima la orientación a partir de la distribución de potencia de la señal original. La línea roja del gráfico marca la media axial ponderada. La barra más alta puede corresponder a otro ángulo. En las tres pruebas de la sección 2, `FiberFFT_Orientation` fue de 58,05° y `FiberFFT_Alignment` fue de 0,530. Cambió la segmentación, pero la FFT analizó la misma imagen.

La FFT está desactivada en un módulo nuevo y activada en los ejemplos 2D. El intervalo inicial es de 0,02 a 0,45 ciclos por píxel. Aumentar **FFT minimum frequency** reduce la contribución de las variaciones del fondo a gran escala. Reducir **FFT maximum frequency** excluye los detalles finos y parte del ruido. En **Within objects**, las medidas de cada región se exportan por separado. `FiberFFTReport` y `FiberFFTDistribution` siguen mostrando el campo completo. Los bordes de las máscaras pueden influir en la orientación.

**Trayectorias en 3D.** `Fiber3D_Azimuth_deg` indica la dirección del eje proyectado sobre el plano XY. `Fiber3D_Inclination_deg` mide la inclinación con signo respecto a ese plano. Una fibra paralela a Z tiene una inclinación de 90° y un acimut indefinido. Una sola dirección resume la trayectoria completa, incluso cuando se curva. Evite calcular la media aritmética de los acimutes.

## 8. Comprenda el procesamiento y documente el análisis

### Cómo se elige la escala

En 2D el módulo examina crestas brillantes en ambos ejes de la cuadrícula. Evalúa los flancos, el contraste y el soporte a lo largo de la fibra. Corrige la inclinación local al medir el perfil transversal. En 3D selecciona puntos en los planos XY adquiridos, estima la dirección local en coordenadas físicas y mide la anchura lateral perpendicular a la dirección proyectada. Agrupa los perfiles válidos del volumen sin interpolar planos nuevos en Z.

Para un eje casi paralelo a Z no hay una dirección lateral preferente. Con píxeles cuadrados se requieren dos anchuras válidas, una en X y otra en Y, y se utiliza su media geométrica. Si el muestreo lateral es desigual, se elige la dirección mejor muestreada. En volúmenes densos, el muestreo cubre la distribución de contrastes para evitar que los primeros planos dominen la estimación.

Cada detector interpreta la anchura aparente de manera distinta. **Ridge** mantiene el límite inferior en 1 px. El superior es el tercer cuartil multiplicado por √(2/ln 2), redondeado hacia arriba. Esta regla aproxima la respuesta de una cresta gaussiana tras transformar el contraste mediante la raíz cuadrada. **Coherence** y **Oriented tracks** usan la mediana como centro geométrico, con un mínimo de 1 px. Cuando corresponda, se proponen hasta cuatro escalas 2D.

En 3D, si el intervalo intercuartílico toca el intervalo de 0,5 a 2 µm, el algoritmo conserva ese intervalo y lo amplía para incluir los cuartiles. En caso contrario, procura cubrir los cuartiles y el intervalo entre la mitad y el doble de la mediana. La mayor dimensión lateral del píxel limita la escala mínima cuando hay soporte. El intervalo orienta al detector. El diámetro físico requeriría información adicional sobre la adquisición y la estructura.

**Oriented tracks · 2D**

Se aplican filtros gaussianos alargados en distintos ángulos. El detector conserva varios máximos angulares por píxel, enlaza vecinos recíprocos y busca el conjunto de enlaces compatibles de mayor peso en cada grupo pequeño. En empates exactos conserva solo los enlaces comunes a todas las soluciones óptimas. Comprueba los extremos y el contraste transversal en la señal normalizada. Un valle visible puede separar fibras paralelas. El método no estima la función de dispersión del microscopio ni recupera detalles por debajo de la resolución.


### Cómo se obtienen las medidas en los modos con Sato

1. **Seleccionar la señal.** El módulo respeta la máscara de la zona válida y excluye los valores no finitos. En **Within objects**, procesa cada región por separado. Conserva la señal de entrada para medir la intensidad.
2. **Realzar y segmentar.** El filtro de Sato resalta estructuras alargadas en el intervalo de anchuras elegido. El umbral define la máscara. En 2D, el cierre morfológico y el filtro de área pueden modificar las conexiones entre ramas. Si proporciona una máscara, esta sustituye a la segmentación por umbral.
3. **Trazar las fibras.** En 2D, el trazado comienza en puntos donde la distancia al fondo alcanza un máximo local. A partir de ellos, las líneas avanzan en ambas direcciones por el interior de la máscara. En 3D, el módulo extrae las líneas centrales, organiza las ramas en un grafo y evalúa la continuidad según el espaciado físico entre vóxeles. En algunas reconexiones y en el trazado alternativo en 3D, el algoritmo de Dijkstra busca el camino de menor coste dentro de la máscara permitida. El coste de cada paso es su longitud multiplicada por el coste medio de sus extremos. En 3D, la longitud tiene en cuenta el espaciado de cada eje. En caso de empate, se sigue un orden fijo que puede diferir del de versiones anteriores. Revise la línea central en las bifurcaciones simétricas.
4. **Resolver los cruces.** En las uniones de ángulo pequeño, el modo Ridge examina los extremos y busca un valle persistente entre dos máximos de intensidad. Si el valle persiste, intenta mantener cada trayectoria en su lado. Cuando desaparece, la geometría, el brillo y la profundidad pueden sugerir un cruce. Compruebe los planos adyacentes. En curvas en U con un extremo truncado se prueban otras orientaciones de la misma máscara. Solo se acepta una alternativa si conserva la trayectoria anterior y cubre la máscara dentro del ancho previsto.
5. **Dividir y medir.** Tras el filtrado por longitud, las líneas aceptadas guían la división de la máscara. La distancia y los cambios de intensidad influyen en los límites. En 2D también interviene la dirección local. Si una rama corta se descarta, sus píxeles pueden quedar asignados a la región vecina cuando ambas están conectadas.

### Dos casos para revisar en la imagen original

**¿Por qué aparece una fibra débil y otra igual de tenue queda fuera?** En la histéresis direccional en 2D, el umbral más alto identifica posibles puntos de partida. El más bajo permite continuar el trazado por una zona de señal débil si la dirección es compatible. Un tramo unido a una fibra brillante puede entrar en la máscara mientras que una fibra aislada con la misma intensidad queda fuera. Revise ambos casos si el tratamiento modifica la intensidad del marcaje.

**¿Cómo se separan dos fibras curvas que se tocan?** Imagine una fibra en forma de U. Su centro geométrico puede quedar en el espacio vacío entre los dos brazos. Por eso, el módulo usa las líneas centrales completas para dividir la región. Si dos líneas parecen avanzar juntas, examine la intensidad de lado a lado en varios puntos. Un valle persistente entre dos picos respalda la interpretación de que hay dos fibras. Si la señal se satura, quizá resulte imposible distinguirlas.

### Antes de analizar el lote

Registre el origen del intervalo, sus límites, la calibración y la frecuencia de retorno a valores estándar. En una comparación entre tratamientos, examine también el efecto de un intervalo común. Si la conclusión depende de la elección de escala, informe de esa sensibilidad.

Repita la inspección en campos representativos de cada grupo, incluidos los de señal más débil. Guarde el pipeline `.cppipe`, la calibración, el canal, los pasos de preprocesamiento y ejemplos de las superposiciones. Registre los casos ambiguos. Mantenga criterios de análisis comparables entre grupos.

Si las fibras del grupo tratado parecen más cortas, vuelva a las regiones de señal débil. Si una trayectoria termina donde disminuye la intensidad y otra empieza poco después, la fragmentación aún puede explicar el resultado. Revise esas interrupciones antes de atribuir el acortamiento al tratamiento.

### Cómo citar los modos de histéresis

Al describir el análisis, indique **IdentifyFibers 2.0.0rc1**, la dimensión de la imagen y el nombre exacto de la opción. Los nombres que se indican a continuación identifican combinaciones de pasos propias del plugin.

Mário Costa Cruz y colaboradores. *IdentifyFibers* (2.0.0rc1). [CITATION.cff](../CITATION.cff).

En 2D, para Ridge y Directional hysteresis, el plugin aplica el criterio de **Otsu (1979)** a las respuestas positivas del filtro de Sato. Si hay respuestas por debajo del primer umbral, vuelve a aplicar Otsu a ese subconjunto para obtener el umbral inferior. **Canny (1986)** describió el uso de dos umbrales para seguir bordes. **Steger (1998, sección 3.1)** describió cómo enlazar puntos de una línea teniendo en cuenta la dirección local. Estos trabajos son antecedentes metodológicos. Las reglas de selección y conexión de las fibras son propias de IdentifyFibers.

- **Ridge + transverse support** combina la máscara inicial de crestas con una estimación de la dirección local y la curvatura transversal de la intensidad. El trazado utiliza los componentes respaldados por la señal. Un valle persistente puede separar dos crestas.
- **Sato + continuity** conserva la máscara de soporte de Ridge. Al evaluar una interrupción, emplea el espaciado físico entre vóxeles para estimar la dirección de la curva. Para los pares candidatos, predice las posiciones de los picos a partir de secciones alternas y comprueba en la señal original si existen dos máximos en las secciones intermedias. Es una comprobación interna del algoritmo.
- **Coherence hysteresis** en 2D pondera el realce de Sato por el contraste local y la anisotropía del tensor de estructura de los gradientes. Otsu divide la respuesta combinada en el área de análisis. Una división por encima de este valor selecciona las semillas. Otra división por debajo del umbral de las semillas determina el límite de propagación cuando los valores varían. El módulo expande las regiones conectadas a las semillas y compara el centro con los lados a lo largo del trayecto. Esta combinación se desarrolló para IdentifyFibers.
- **Directional hysteresis** en 2D acepta tramos débiles conectados a una señal fuerte mediante pasos compatibles con la dirección local de la fibra.
- **Ridge hysteresis** en 2D también examina el perfil de intensidad de la imagen de entrada. Si aparece un valle entre dos crestas, el módulo limita el crecimiento de la máscara para evitar que se rellene el valle.
- **Sato + hysteresis** en 3D usa los 26 vecinos de cada vóxel para propagar la máscara sin exigir alineación local en esta etapa. **Sato + ridge hysteresis** también evalúa el contraste local y el espaciado físico al buscar tramos débiles o crestas vecinas.

### Referencias

IdentifyFibers 2.0.0rc1 es una implementación independiente en Python que combina el realce de Sato con un método de trazado inspirado en FIRE (*Fiber Extraction*). El método original sirve de base para la estrategia de trazado. No se ha demostrado la equivalencia numérica con CT-FIRE.

- Stein AM, Vader DA, Jawerth LM, Weitz DA, Sander LM (2008). [An algorithm for extracting the network geometry of three-dimensional collagen gels](https://doi.org/10.1111/j.1365-2818.2008.02141.x). *Journal of Microscopy*, 232, 463–475.
- Sato Y et al. (1998). [Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images](https://doi.org/10.1016/S1361-8415%2898%2980009-1). *Medical Image Analysis*, 2, 143–168.
- Otsu N (1979). [A Threshold Selection Method from Gray-Level Histograms](https://doi.org/10.1109/TSMC.1979.4310076). *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62–66.
- Canny J (1986). [A Computational Approach to Edge Detection](https://doi.org/10.1109/TPAMI.1986.4767851). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 8(6), 679–698.
- Steger C (1998). [An Unbiased Detector of Curvilinear Structures](https://doi.org/10.1109/34.659930). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 20(2), 113–125.

[Validación y límites](../VALIDATION.md#español) · [Créditos](../NOTICE.txt) · [Licencia de FIRE](../LICENSE_FIRE.txt)

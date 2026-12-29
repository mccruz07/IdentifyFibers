# Elija la escala y el umbral en 2D

[PT](pt-2d.md) · **ES** · [EN](en-2d.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/2d/)

**Antes de procesar recortes pequeños**, pruebe una referencia con más fibras aisladas a la misma escala. Solo el 22,2 % de los 12.641 recortes de piel por generación de segundo armónico tuvo soporte. El solapamiento con el área anotada disminuyó con el ajuste automático. Examine los campos completos si están disponibles y evalúe la transferencia del intervalo a los recortes.

**Revise los bordes.** Dividimos tres imágenes de colágeno de UW–LOCI en recortes sin solapamiento. La estimación encontró suficientes perfiles en los 24 recortes de 128 × 128 px y en 54 de los 96 recortes de 64 × 64 px. Incluso al usar el intervalo del campo completo, la concordancia de los ejes con la anotación disminuyó en los recortes menores. Si una fibra atraviesa la región de interés, conserve el entorno durante el trazado. Documente cómo tratará los objetos que cruzan el borde.

Compruebe los círculos sobre varias fibras aisladas del canal analizado. Si predominan en haces o puntos brillantes, mida transversalmente algunas fibras aisladas. Si tienen entre 2 y 5 px de anchura, pruebe ese intervalo en **Fixed widths**.

![La anchura se mide de lado a lado. La trayectoria sigue la curva. Un cruce breve difiere de un tramo compartido](../assets/geometry.es.svg)

**[Compare los trazados](es-compare.md)**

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

[Oriented tracks](../../examples/Tracks/README.md)

**¿Cambia el trazado de fibra en un cruce?** Abra **IRM_Oriented.cppipe**. Añada solo el TIFF ya invertido de **examples/IRM/input**. Ejecute **IRM_Coherence.cppipe** en el mismo campo y guarde los resultados en otra carpeta. Los controles en Linux producen 80 y 71 objetos, respectivamente, para 65 máscaras. Use los recuentos para verificar la instalación. Siga ambos extremos de un microtúbulo para evaluar su identidad.

Elija **Oriented tracks** en **Threshold method**. Mida el ancho perpendicular a una fibra aislada. Aumentar los anchos favorece fibras gruesas y puede unir vecinas. Aumentar **Minimum fiber length** también alarga el filtro y puede ocultar curvas. Redúzcalo para buscar fibras cortas y compruebe si aparecen fragmentos. **Maximum crossing deflection** limita los cambios de dirección. Auméntelo con cuidado si el trazado se detiene en las curvas. Cambie un valor cada vez y compruébelo en otras imágenes.

En **Show advanced settings**, active **Create a 2D tracing review image?**. Los puntos blancos indican centros compartidos. Cada píxel de región sigue asignado a un solo objeto. **Fiber_SharedCenterPixels** cuenta las posiciones distintas que cada eje aceptado comparte con otros. **FiberEvidence_CrowdedGroups** cuenta los grupos con más de 16 extremos en competencia donde se omitió la unión adicional. Un valor de cero no garantiza una identidad correcta.

**¿Ve muchos trayectos cortos en el fondo granular?** Pruebe **Coherence hysteresis** si hay filamentos brillantes y aislados. Siga una fibra corta y dos vecinas antes y después del cambio. Esta opción funcionó bien en las [imágenes invertidas de microtúbulos](../../examples/IRM/README.md). En redes de colágeno y actina se perdieron numerosos tramos anotados. Un recuento menor puede deberse tanto a la eliminación del fondo como a la pérdida de fibras.

En este modo, **Minimum fiber length** también determina la escala para estimar el fondo y el intervalo para estimar la dirección. Al modificarlo, puede cambiar el contorno de una fibra que se conserva. Las intensidades proceden de la imagen de entrada. Si la invierte, las medidas reflejarán la señal invertida.

**Manual** aplica un umbral al realce normalizado de 0 a 1. Su valor inicial es 0,15. **Percentile** usa la posición en la distribución de los valores de realce y comienza en el percentil 75. Al aumentar estos valores, la selección se vuelve más restrictiva. Elegir el percentil 75 no significa que vaya a conservar el 75 % de las fibras.

### Cómo revisar un contacto en 2D

Cuando dos haces de colágeno se tocan, la máscara puede parecer correcta aunque el trazado de uno termine en el otro. Elija dos extremos antes del contacto y siga cada fibra hasta el lado opuesto. Compare la imagen original, las líneas centrales y las regiones. En una proyección pueden coincidir fibras situadas a distintas profundidades.

Ejecute **Ridge hysteresis** y guarde el resultado. En una copia del pipeline, seleccione **Threshold method → Ridge + contact check** sin modificar los demás parámetros. El plugin busca cuatro ramas y dos perfiles de intensidad distinguibles a lo largo del contacto. Cuando la evidencia lo permite, vuelve a trazar las fibras dentro de la máscara. Compruebe los extremos de nuevo. Los números de los objetos pueden cambiar entre análisis.

- **Fiber_ContactRefined** vale 1 si se rehízo la trayectoria. El valor 0 también se observa cuando no se pudo resolver el contacto.
- **Fiber_SharedCenterlineFraction** indica la fracción de píxeles distintos de la línea central que también recorre otra trayectoria aceptada dentro del mismo objeto parental. Un cruce real puede producir un valor positivo. Las fibras paralelas pueden intercambiar su identidad sin compartir píxeles.

Tanto **Ridge + contact check** como **Ridge + transverse support** exportan las dos columnas. Úselas para orientar la revisión. Eliminar todas las fibras marcadas puede descartar cruces reales. Registre el método y aplique los mismos criterios a todos los grupos.

Abra el [ejemplo de contacto](../../examples/Contact/README.md) para comparar señales distinguibles con señales coincidentes.

### Cuándo un perfil transversal permite separar dos fibras

Siga dos fibras de colágeno que discurran en paralelo. Observe la imagen de entrada en sentido perpendicular al haz. ¿Ve dos máximos de intensidad con un descenso entre ambos? Si ese descenso persiste a lo largo del haz, pruebe [Ridge + transverse support](../../demo/Fiber2D_transverse.cppipe) en **Threshold method** en una copia del pipeline. Mantenga el intervalo de anchuras, el factor de corrección y la longitud mínima. Compruebe que cada línea llegue a los extremos esperados y se mantenga dentro de su propio objeto.

Incluya en la revisión una fibra fina y tenue. El criterio que reconoce el valle también puede estrechar la máscara o eliminar la fibra de menor intensidad. En los campos de actina disminuyó la recuperación de ambas etiquetas. Si desea medir la fracción de tejido ocupada por fibras, evalúe la concordancia de área en regiones anotadas antes de elegir el modo.

En la imagen 2D incluida, **Ridge hysteresis** encuentra 225 objetos y la opción transversal encuentra 224. Dos recuentos similares pueden ocultar límites distintos. [Compare las regiones y las líneas centrales](../../tools/COMPARE.md#español).

---

[Análisis previo](es-preanalysis.md) · [Comparar métodos →](es-compare.md)

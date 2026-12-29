# Análisis previo

[PT](pt-preanalysis.md) · **ES** · [EN](en-preanalysis.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/preanalysis/)

IdentifyFibers estima la anchura aparente a partir de perfiles transversales. Revise los puntos de muestreo antes de aplicar el mismo intervalo a todo el lote.

### ¿De dónde sale el intervalo de anchuras?

Abra [Preview.cppipe](../../examples/QuickStart/2D/Preview.cppipe) con [Field.tif](../../examples/QuickStart/2D/input/Field.tif). **Measurement → EstimateFiberWidths** toma perfiles sin trazar fibras. Es opcional. **IdentifyFibers** ya realiza el muestreo si selecciona la estimación automática.

![Tres fibras con círculos en los puntos de muestreo y un gráfico de las anchuras aparentes](../assets/preview2d.png)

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

**EstimateFiberWidths** deja los demás módulos intactos. Para copiar los ajustes manualmente, elija el mismo detector y utilice los valores sin redondear de `Image.csv`. Consulte los [ocho ejemplos](../../examples/QuickStart/README.md).

Si hay pocos perfiles, revise `FiberSetup_Fallback` en `Image.csv`. Un valor de 1 indica que el módulo usó el intervalo de reserva. Compruebe el canal y la región antes de aceptar la medición.

### Vista previa de un volumen con dos fibras simuladas

Use solo el volumen que figura a continuación con el pipeline de vista previa 3D. En este archivo X = 0,50 µm, Y = 0,25 µm y Z = 0,80 µm. Mantenga la entrada directa de los tres valores. En otras imágenes, use las dimensiones de sus vóxeles.

[Preview.cppipe](../../examples/QuickStart/3D/Preview.cppipe) · [Field.ome.tif](../../examples/QuickStart/3D/input/Field.ome.tif)

![Vista previa de un volumen con dos fibras simuladas](../assets/preview3d.png)

---

[Primeros pasos](es-start.md) · [Segmentación 2D →](es-2d.md)

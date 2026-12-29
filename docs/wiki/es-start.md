# Haga la primera prueba

[PT](pt-start.md) · **ES** · [EN](en-start.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/start/) · [Descargar plugin](../downloads/IdentifyFibers-2.0.0rc1-Plugin.zip)

**Empiece con tres fibras simuladas.** Al subir el umbral, la más tenue suele ser la primera en desaparecer. Siga cada una de un extremo al otro.

1. Extraiga el paquete. En **Preferences → Plugins Directory**, seleccione `active_plugins`. Mantenga `identifyfibers.py`, `estimatefiberwidths.py` y la carpeta completa `identifyfibers_engine` juntos. Retire las versiones antiguas y reinicie CellProfiler.
2. Abra [Run.cppipe](../../examples/QuickStart/2D/Run.cppipe). En **Images**, añada solo [Field.tif](../../examples/QuickStart/2D/input/Field.tif). Elija una carpeta de salida vacía.
3. Entre en **Test Mode**. Active el icono del ojo y pulse **Step** hasta ejecutar **IdentifyFibers**. Con **Parameter setup → Estimate per image** busque tres trayectorias, incluida la más tenue.
4. Salga del modo de prueba y pulse **Analyze Images**. En `Image.csv`, compruebe las columnas `FiberSetup_*`. En `Fibers.csv`, cada fila corresponde a un objeto.

**[EstimateFiberWidths · ¿Cómo eligió el plugin este intervalo?](es-preanalysis.md)**

Para comprobar la compatibilidad, abra [Fiber2D_demo](../../demo/Fiber2D_demo.cppipe) con [2B_D9_ROI2.tif](../../tests/fixtures/2B_D9_ROI2.tif). El ejemplo con Otsu utiliza anchuras fijas y produjo 105 objetos en Linux. La imagen de colágeno de abajo muestra otro campo.
Para crear su propio pipeline, añada **Object Processing → IdentifyFibers** después de definir el canal en **NamesAndTypes**. Seleccione un canal en escala de grises con fibras claras sobre un fondo oscuro. Añada **ExportToSpreadsheet** para generar tablas y **SaveImages** para guardar las imágenes que le interesen.

### Examine la imagen antes de mirar el recuento

![Panel de CellProfiler con la imagen original, el realce, las regiones, las líneas centrales y las medidas](../assets/representative.png)

*Ejemplo visual de otro campo.* La captura muestra 79 objetos con anchuras esperadas de 1 a 4 px. El archivo de demostración anterior usa otra imagen.

| Panel | Pregunta |
|---|---|
| **Input fiber image** | ¿Dónde empieza y termina la fibra? ¿Hay un espacio oscuro entre las fibras vecinas? |
| **Sato enhancement** | ¿El realce conserva el tramo débil? ¿Dos fibras cercanas se ven ahora como una sola franja? |
| **Centerlines** | Después del cruce, ¿la línea de color llega al extremo correcto? |
| **Fiber regions** | ¿La región sigue la línea central o incluye parte de la fibra vecina? |

Aunque la línea central sea correcta, la región puede estar mal delimitada. Esto afecta a la intensidad atribuida a la fibra, incluso cuando la longitud es correcta. El recuento del panel abarca toda el área analizada, incluidas las zonas que quedan fuera de la vista ampliada.

---

[Vista general](es-home.md) · [Análisis previo →](es-preanalysis.md)

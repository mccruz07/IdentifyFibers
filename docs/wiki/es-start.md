# Primeros pasos

[Vista general](es-home.md)　/　[Português](pt-start.md) · **Español** · [English](en-start.md)

Quiere saber si las fibras se acortaron después de un tratamiento. En la imagen de la muestra tratada, la señal también es más débil. Si el programa pierde la señal a mitad de una fibra, puede contar dos fragmentos cortos. **¿Cómo distinguir un cambio en la muestra de un error de trazado?**

Elija una fibra aislada, un tramo de señal débil y un cruce. Marque dónde espera encontrar los extremos. Use esos mismos tres lugares para evaluar cada ajuste. Los nombres en inglés de este manual coinciden con los que aparecen en CellProfiler 4.2.8.

1. Descomprima el paquete. En las preferencias de CellProfiler, seleccione `active_plugins` como carpeta de plugins. Mantenga juntos el archivo `identifyfibers.py` y la carpeta `identifyfibers_engine`. Reinicie el programa.
2. Abra [demo/Fiber2D_demo.cppipe](../../demo/Fiber2D_demo.cppipe). En **Images**, añada solo [tests/fixtures/2B_D9_ROI2.tif](../../tests/fixtures/2B_D9_ROI2.tif). Elija una carpeta de salida vacía.
3. Entre en **Test Mode**. Active la visualización del módulo **IdentifyFibers** y avance con **Step** hasta ver el resultado. Compare los tres lugares que eligió.
4. Salga del modo de prueba y use **Analyze Images**. Abra `Image.csv` para ver el resumen y `Fibers.csv` para examinar cada trayectoria. En este ejemplo, el resultado esperado es de **105 objetos** con una longitud media de **45,502 px**.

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

[Vista general](es-home.md) · [Segmentación 2D](es-2d.md)

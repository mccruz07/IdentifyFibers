# Corrija el problema que observa

[PT](pt-troubleshoot.md) · **ES** · [EN](en-troubleshoot.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/troubleshoot/)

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

**¿Cómo reducir el tiempo en 2D?** Si solo necesita la longitud y la anchura de cada fibra, desactive **Calculate image-based FFT orientation?** y retire los pasos de **SaveImages** que requieran las salidas de la FFT. Mantenga la opción activa para medir la orientación global. Las medidas se calculan de inmediato. Por lo general, los gráficos se dibujan al primer uso. Cuando la copia de la imagen y el espectro juntos superan los 64 MiB, el informe se dibuja de inmediato para liberar esos datos. Mida el tiempo de todo el flujo, incluida la escritura de archivos. Reducir la resolución puede hacer que dos fibras próximas sean indistinguibles. [Tiempos y pruebas](../../VALIDATION.md#español)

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

Abra **Paralelas** en el [comparador local](../../examples/Checks/Inspect.html). Ambos paneles muestran dos objetos, pero una de las líneas termina antes. ¿Qué ocurriría al comparar la longitud media si este error afectara solo a las muestras tratadas?

Active **Show advanced settings?**. Utilice una copia del pipeline, mantenga el mismo campo y cambie una opción por vez. Si analiza **Within objects**, examine los límites del objeto padre. Una fibra que los atraviesa puede medirse por fragmentos. [Repita los ejemplos](../../examples/Checks/README.md).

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

---

[Regiones y máscaras](es-masks.md) · [Medidas y CSV →](es-metrics.md)

# Use una región o una máscara

[PT](pt-masks.md) · **ES** · [EN](en-masks.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/masks/)

En imágenes en escala de grises, el módulo estima un intervalo común para el campo y respeta la máscara y el área de los objetos seleccionados. En la extracción, cada región puede tener su propio umbral. Al proporcionar una máscara binaria o un mapa de probabilidades para la segmentación, se omite la estimación.

**Quiero medir las fibras dentro de cada región de tejido.** En **Analyze fibers in**, seleccione **Within objects** y elija los objetos que delimitan las regiones en **Select parent objects**. Estos objetos deben estar definidos antes de ejecutar IdentifyFibers y no pueden superponerse. Si una fibra atraviesa dos regiones, puede aportar un segmento a cada una. Para seguirla a lo largo del campo, use **Entire image**.

**Ya tengo una máscara binaria.** Mantenga la imagen en escala de grises como entrada para medir la intensidad y seleccione la máscara en el campo correspondiente. Compruebe que ambas imágenes tengan el mismo tamaño y estén alineadas.

| Modo | Qué ocurre con la máscara |
|---|---|
| **CellProfiler binary image** en 2D | La máscara define qué píxeles pertenecen al primer plano. El cierre morfológico y el filtro de área siguen activos. Use un radio de 0 y un área mínima de 1 px² para evitar estos dos cambios. Puede seguir consultando el realce de Sato. |
| **CellProfiler binary volume** en 3D | La máscara debe tener el mismo espaciado que la pila. El módulo omite el realce y no genera `FiberEnhanced`. La anchura máxima sigue ayudando a estimar la dirección en los puntos donde se encuentran las fibras. |

### Localice las fibras con un mapa y mida la señal original

**¿Para qué sirve el mapa de probabilidad?** El mapa aporta valores de 0 a 1 en la misma cuadrícula que la imagen. IdentifyFibers aplica el umbral al mapa y mide la intensidad en el canal original. El plugin no entrena ni ejecuta modelos predictivos. Si utilizó un modelo externo, descríbalo por separado.

Un clasificador puede reconocer una fibra tenue aunque su intensidad cambie a lo largo del trazado. Para conservar esta variación, elija el canal original en **Select the input fiber image**. Cargue otro canal con la probabilidad de que cada píxel o vóxel pertenezca a una fibra. Elija **Fiber probability map**, seleccione ese canal y defina **Minimum foreground probability**. Pruebe el [ejemplo en 2D o 3D](../../examples/Workflow11/README.md#español).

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

---

[Calibración 3D](es-3d.md) · [Solución de problemas →](es-troubleshoot.md)

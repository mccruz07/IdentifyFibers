# Interprete la orientación y el alineamiento

[PT](pt-orientation.md) · **ES** · [EN](en-orientation.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/orientation/)

Imagine dos grupos con el mismo número de fibras. Las de un grupo son horizontales y las del otro, verticales. El alineamiento global puede ser cercano a cero, aunque cada grupo esté bien organizado. Antes de concluir que se perdió la organización, examine la distribución de los ángulos.

**Fibras individuales en 2D.** `Fiber_Orientation` describe el eje principal de la trayectoria. La horizontal corresponde a 0°, la vertical a 90° y el eje Y crece hacia abajo. Como no hay un extremo que marque el inicio biológico de la fibra, 0° y 180° representan el mismo eje. `FiberSummary_AlignmentCoefficient` da el mismo peso a cada orientación válida. Su valor se aproxima a 1 cuando los ejes coinciden. Si las direcciones se anulan entre sí, la media axial y `FiberSummary_OrientationSD` quedan indefinidas.

**Imagen en 2D.** La transformada rápida de Fourier (FFT) estima la orientación a partir de la distribución de potencia de la señal original. La línea roja del gráfico marca la media axial ponderada. La barra más alta puede corresponder a otro ángulo. En las tres pruebas de la sección 2, `FiberFFT_Orientation` fue de 58,05° y `FiberFFT_Alignment` fue de 0,530. Cambió la segmentación, pero la FFT analizó la misma imagen.

La FFT está desactivada en un módulo nuevo y activada en los ejemplos 2D. El intervalo inicial es de 0,02 a 0,45 ciclos por píxel. Aumentar **FFT minimum frequency** reduce la contribución de las variaciones del fondo a gran escala. Reducir **FFT maximum frequency** excluye los detalles finos y parte del ruido. En **Within objects**, las medidas de cada región se exportan por separado. `FiberFFTReport` y `FiberFFTDistribution` siguen mostrando el campo completo. Los bordes de las máscaras pueden influir en la orientación.

**Trayectorias en 3D.** `Fiber3D_Azimuth_deg` indica la dirección del eje proyectado sobre el plano XY. `Fiber3D_Inclination_deg` mide la inclinación con signo respecto a ese plano. Una fibra paralela a Z tiene una inclinación de 90° y un acimut indefinido. Una sola dirección resume la trayectoria completa, incluso cuando se curva. Evite calcular la media aritmética de los acimutes.

---

[Medidas y CSV](es-metrics.md) · [Procesamiento →](es-methods.md)

# Segmentación 2D

[Vista general](es-home.md)　/　[Português](pt-2d.md) · **Español** · [English](en-2d.md)

En la imagen original, mida la anchura de varias fibras aisladas en dirección perpendicular al eje de cada una. Si las fibras que le interesan tienen entre 2 y 5 px de grosor, pruebe ese intervalo. Usar la anchura del haz completo puede dificultar la separación de las fibras que lo componen.

![La anchura se mide de lado a lado. La trayectoria sigue la curva. Un cruce breve difiere de un tramo compartido](../assets/geometry.es.svg)

### Empiece con cuatro ajustes

Estos son los valores predeterminados de un módulo nuevo. Los parámetros de anchura orientan el realce. La anchura medida de una fibra puede quedar fuera de ese intervalo.

| Control | Valor inicial | Qué cambia al ajustarlo |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Al aumentarlo, las estructuras finas influyen menos. Al reducirlo, puede recuperarlas junto con el ruido. Por debajo de 1 px, la escala más fina del filtro sigue siendo la misma. |
| **Maximum expected fiber width** | 8 px | Al aumentarlo, se favorecen las estructuras anchas y pueden fusionarse fibras vecinas. Reducirlo ayuda a mantenerlas separadas, pero puede perder fibras gruesas. |
| **Threshold correction factor** | 1 | Al reducirlo, se incluyen tramos débiles y más fondo. Al aumentarlo, se excluye fondo y pueden acortarse los extremos. Examine ambos efectos. |
| **Minimum fiber length** | 15 px | Al aumentarlo, se descartan trayectorias cortas, incluidas ramas reales. Al reducirlo, se conservan fragmentos. Este filtro se aplica después del trazado. |

### Cuándo cambiar de método

Empiece con **Otsu** en **Threshold method**. Si la máscara incluye el fondo, compare el resultado con **Li**. Si ve que la fibra atraviesa un tramo débil, pruebe **Directional hysteresis**. Si hay dos crestas de intensidad cercanas o una curva que pierde señal, compare con **Ridge hysteresis**. En ambos modos de histéresis, una zona brillante puede servir de punto de partida para seguir tramos más débiles. El factor de corrección actúa sobre ambos umbrales. [Cómo citar los modos de histéresis](es-cite.md).

**Manual** aplica un umbral al realce normalizado de 0 a 1. Su valor inicial es 0,15. **Percentile** usa la posición en la distribución de los valores de realce y comienza en el percentil 75. Al aumentar estos valores, la selección se vuelve más restrictiva. Elegir el percentil 75 no significa que vaya a conservar el 75 % de las fibras.

[Primeros pasos](es-start.md) · [Vista general](es-home.md) · [Comparar métodos](es-compare.md)

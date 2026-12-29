# Comprenda el procesamiento y documente el análisis

[PT](pt-methods.md) · **ES** · [EN](en-methods.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/methods/)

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



**[Cómo citar](es-cite.md)**

---

[Orientación y FFT](es-orientation.md) · [Cómo citar →](es-cite.md)

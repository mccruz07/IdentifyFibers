# Procesamiento

[Vista general](es-home.md)　/　[Português](pt-methods.md) · **Español** · [English](en-methods.md)

### Cómo se obtiene una medida a partir de la imagen

1. **Seleccionar la señal.** El módulo respeta la máscara de la zona válida y excluye los valores no finitos. En **Within objects**, procesa cada región por separado. Conserva la señal de entrada para medir la intensidad.
2. **Realzar y segmentar.** El filtro de Sato resalta estructuras alargadas en el intervalo de anchuras elegido. El umbral define la máscara. En 2D, el cierre morfológico y el filtro de área pueden modificar las conexiones entre ramas. Si proporciona una máscara, esta sustituye a la segmentación por umbral.
3. **Trazar las fibras.** En 2D, el trazado comienza en puntos donde la distancia al fondo alcanza un máximo local. A partir de ellos, las líneas avanzan en ambas direcciones por el interior de la máscara. En 3D, el módulo extrae las líneas centrales, organiza las ramas en un grafo y evalúa la continuidad según el espaciado físico entre vóxeles.
4. **Resolver los cruces.** La dirección local ayuda a elegir por dónde continuar en un cruce. En 2D, si dos trayectorias repiten un tramo largo, el módulo puede dividirlas para asignar ese tramo a una sola fibra. En el modo Ridge, el perfil de intensidad ayuda a distinguir dos crestas cercanas. Si la señal se satura o desaparece, puede quedar en duda la identidad de la fibra.
5. **Dividir y medir.** Tras el filtrado por longitud, las líneas aceptadas guían la división de la máscara. La distancia y los cambios de intensidad influyen en los límites. En 2D también interviene la dirección local. Si una rama corta se descarta, sus píxeles pueden quedar asignados a la región vecina cuando ambas están conectadas.

### Dos casos para revisar en la imagen original

**¿Por qué aparece una fibra débil y otra igual de tenue queda fuera?** En la histéresis direccional en 2D, el umbral más alto identifica posibles puntos de partida. El más bajo permite continuar el trazado por una zona de señal débil si la dirección es compatible. Un tramo unido a una fibra brillante puede entrar en la máscara mientras que una fibra aislada con la misma intensidad queda fuera. Revise ambos casos si el tratamiento modifica la intensidad del marcaje.

**¿Cómo se separan dos fibras curvas que se tocan?** Imagine una fibra en forma de U. Su centro geométrico puede quedar en el espacio vacío entre los dos brazos. Por eso, el módulo usa las líneas centrales completas para dividir la región. Si dos líneas parecen avanzar juntas, examine la intensidad de lado a lado en varios puntos. Un valle persistente entre dos picos respalda la interpretación de que hay dos fibras. Si la señal se satura, quizá resulte imposible distinguirlas.

### Antes de analizar el lote

Repita la inspección en campos representativos de cada grupo, incluidos los de señal más débil. Guarde el pipeline `.cppipe`, la calibración, el canal, los pasos de preprocesamiento y ejemplos de las superposiciones. Registre los casos ambiguos. Mantenga criterios de análisis comparables entre grupos.

Si las fibras del grupo tratado parecen más cortas, vuelva a las regiones de señal débil. Si una trayectoria termina donde disminuye la intensidad y otra empieza poco después, la fragmentación aún puede explicar el resultado. Revise esas interrupciones antes de atribuir el acortamiento al tratamiento.

[Orientación y FFT](es-orientation.md) · [Vista general](es-home.md) · [Cómo citar](es-cite.md)

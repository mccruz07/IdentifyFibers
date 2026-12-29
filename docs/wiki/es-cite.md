# Cómo citar los modos de histéresis

[PT](pt-cite.md) · **ES** · [EN](en-cite.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/cite/)

Al describir el análisis, indique **IdentifyFibers 2.0.0rc1**, la dimensión de la imagen y el nombre exacto de la opción. Los nombres que se indican a continuación identifican combinaciones de pasos propias del plugin.

Mário Costa Cruz y colaboradores. *IdentifyFibers* (2.0.0rc1). [CITATION.cff](../../CITATION.cff).

En 2D, para Ridge y Directional hysteresis, el plugin aplica el criterio de **Otsu (1979)** a las respuestas positivas del filtro de Sato. Si hay respuestas por debajo del primer umbral, vuelve a aplicar Otsu a ese subconjunto para obtener el umbral inferior. **Canny (1986)** describió el uso de dos umbrales para seguir bordes. **Steger (1998, sección 3.1)** describió cómo enlazar puntos de una línea teniendo en cuenta la dirección local. Estos trabajos son antecedentes metodológicos. Las reglas de selección y conexión de las fibras son propias de IdentifyFibers.

- **Ridge + transverse support** combina la máscara inicial de crestas con una estimación de la dirección local y la curvatura transversal de la intensidad. El trazado utiliza los componentes respaldados por la señal. Un valle persistente puede separar dos crestas.
- **Sato + continuity** conserva la máscara de soporte de Ridge. Al evaluar una interrupción, emplea el espaciado físico entre vóxeles para estimar la dirección de la curva. Para los pares candidatos, predice las posiciones de los picos a partir de secciones alternas y comprueba en la señal original si existen dos máximos en las secciones intermedias. Es una comprobación interna del algoritmo.
- **Coherence hysteresis** en 2D pondera el realce de Sato por el contraste local y la anisotropía del tensor de estructura de los gradientes. Otsu divide la respuesta combinada en el área de análisis. Una división por encima de este valor selecciona las semillas. Otra división por debajo del umbral de las semillas determina el límite de propagación cuando los valores varían. El módulo expande las regiones conectadas a las semillas y compara el centro con los lados a lo largo del trayecto. Esta combinación se desarrolló para IdentifyFibers.
- **Directional hysteresis** en 2D acepta tramos débiles conectados a una señal fuerte mediante pasos compatibles con la dirección local de la fibra.
- **Ridge hysteresis** en 2D también examina el perfil de intensidad de la imagen de entrada. Si aparece un valle entre dos crestas, el módulo limita el crecimiento de la máscara para evitar que se rellene el valle.
- **Sato + hysteresis** en 3D usa los 26 vecinos de cada vóxel para propagar la máscara sin exigir alineación local en esta etapa. **Sato + ridge hysteresis** también evalúa el contraste local y el espaciado físico al buscar tramos débiles o crestas vecinas.

### Referencias

IdentifyFibers 2.0.0rc1 es una implementación independiente en Python que combina el realce de Sato con un método de trazado inspirado en FIRE (*Fiber Extraction*). El método original sirve de base para la estrategia de trazado. No se ha demostrado la equivalencia numérica con CT-FIRE.

- Stein AM, Vader DA, Jawerth LM, Weitz DA, Sander LM (2008). [An algorithm for extracting the network geometry of three-dimensional collagen gels](https://doi.org/10.1111/j.1365-2818.2008.02141.x). *Journal of Microscopy*, 232, 463–475.
- Sato Y et al. (1998). [Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images](https://doi.org/10.1016/S1361-8415%2898%2980009-1). *Medical Image Analysis*, 2, 143–168.
- Otsu N (1979). [A Threshold Selection Method from Gray-Level Histograms](https://doi.org/10.1109/TSMC.1979.4310076). *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62–66.
- Canny J (1986). [A Computational Approach to Edge Detection](https://doi.org/10.1109/TPAMI.1986.4767851). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 8(6), 679–698.
- Steger C (1998). [An Unbiased Detector of Curvilinear Structures](https://doi.org/10.1109/34.659930). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 20(2), 113–125.

[Validación y límites](../../VALIDATION.md#español) · [Créditos](../../NOTICE.txt) · [Licencia de FIRE](../../LICENSE_FIRE.txt)


### Qué incluir en los métodos

Registre las versiones del plugin y de CellProfiler, el canal, la dimensión, el espaciado, el detector y la longitud mínima. Indique el origen de las anchuras, el intervalo aplicado y cuántas imágenes usaron el intervalo de reserva. Guarde el pipeline con los archivos CSV.

---

[Procesamiento](es-methods.md) · [Privacidad →](es-privacy.md)

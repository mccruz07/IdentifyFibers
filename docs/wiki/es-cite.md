# Cómo citar

[Vista general](es-home.md)　/　[Português](pt-cite.md) · **Español** · [English](en-cite.md)

Al describir el análisis, indique **IdentifyFibers 1.0**, la dimensión de la imagen y el nombre exacto de la opción. Los nombres que se indican a continuación identifican combinaciones de pasos propias del plugin.

El plugin aplica el criterio de **Otsu (1979)** a las respuestas positivas del filtro de Sato. Si hay respuestas por debajo del primer umbral, vuelve a aplicar Otsu a ese subconjunto para obtener el umbral inferior. **Canny (1986)** describió el uso de dos umbrales para seguir bordes. **Steger (1998, sección 3.1)** describió cómo enlazar puntos de una línea teniendo en cuenta la dirección local. Estos trabajos son antecedentes metodológicos. Las reglas de selección y conexión de las fibras son propias de IdentifyFibers.

- **Directional hysteresis** en 2D acepta tramos débiles conectados a una señal fuerte mediante pasos compatibles con la dirección local de la fibra.
- **Ridge hysteresis** en 2D también examina el perfil de intensidad de la imagen de entrada. Si aparece un valle entre dos crestas, el módulo limita el crecimiento de la máscara para evitar que se rellene el valle.
- **Sato + hysteresis** en 3D usa los 26 vecinos de cada vóxel para propagar la máscara sin exigir alineación local en esta etapa. **Sato + ridge hysteresis** también evalúa el contraste local y el espaciado físico al buscar tramos débiles o crestas vecinas.

### Referencias

IdentifyFibers 1.0 es una implementación independiente en Python que combina el realce de Sato con un método de trazado inspirado en FIRE (*Fiber Extraction*). El método original sirve de base para la estrategia de trazado. No se ha demostrado la equivalencia numérica con CT-FIRE.

- Stein AM, Vader DA, Jawerth LM, Weitz DA, Sander LM (2008). [An algorithm for extracting the network geometry of three-dimensional collagen gels](https://doi.org/10.1111/j.1365-2818.2008.02141.x). *Journal of Microscopy*, 232, 463–475.
- Sato Y et al. (1998). [Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images](https://doi.org/10.1016/S1361-8415%2898%2980009-1). *Medical Image Analysis*, 2, 143–168.
- Otsu N (1979). [A Threshold Selection Method from Gray-Level Histograms](https://doi.org/10.1109/TSMC.1979.4310076). *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62–66.
- Canny J (1986). [A Computational Approach to Edge Detection](https://doi.org/10.1109/TPAMI.1986.4767851). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 8(6), 679–698.
- Steger C (1998). [An Unbiased Detector of Curvilinear Structures](https://doi.org/10.1109/34.659930). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 20(2), 113–125.

[Validación y límites](../../VALIDATION.md#resultados-y-límites) · [Créditos](../../NOTICE.txt) · [Licencia de FIRE](../../LICENSE_FIRE.txt)

[Procesamiento](es-methods.md) · [Vista general](es-home.md)

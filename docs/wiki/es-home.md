# Vista general

[PT](pt-home.md) · **ES** · [EN](en-home.md)

[Vista general](es-home.md) · [Manual interactivo](https://mccruz07.github.io/IdentifyFibers/es/) · [Versiones en GitHub](https://github.com/mccruz07/IdentifyFibers/releases)

Quiere saber si las fibras se acortaron después de un tratamiento. En la imagen de la muestra tratada, la señal también es más débil. Si el programa pierde la señal a mitad de una fibra, puede contar dos fragmentos cortos. **¿Cómo distinguir un cambio en la muestra de un error de trazado?**

Elija una fibra aislada, un tramo de señal débil y un cruce. Marque dónde espera encontrar los extremos. Use esos mismos tres lugares para evaluar cada ajuste. Los nombres en inglés de este manual coinciden con los que aparecen en CellProfiler 4.2.8.

Seleccione el canal en escala de grises y revise la longitud mínima pertinente para su pregunta. En un módulo **IdentifyFibers** nuevo, **Estimate per image** mide anchuras aparentes y elige el intervalo de filtros. Los métodos iniciales son **Ridge hysteresis** en 2D y **Sato + ridge hysteresis** en 3D.

Esta versión aplica filtros de imagen, perfiles de intensidad y reglas geométricas. Funciona localmente con las bibliotecas de CellProfiler, sin modelos entrenados, instalaciones adicionales ni MATLAB. Puede recibir un mapa externo. Para evitar el aprendizaje automático en todas las etapas, utilice el canal original o una máscara obtenida mediante umbralización.

Probamos esta versión candidata con CellProfiler 4.2.8 en Linux. Quedan pendientes las pruebas nativas en Windows y macOS. Los pipelines de la versión 1.0.1 conservan su método y sus anchuras fijas. Guarde los cambios en otro archivo.



- [Primeros pasos](es-start.md)
- [Análisis previo](es-preanalysis.md)
- [Segmentación 2D](es-2d.md)
- [Comparar métodos](es-compare.md)
- [Calibración 3D](es-3d.md)
- [Regiones y máscaras](es-masks.md)
- [Solución de problemas](es-troubleshoot.md)
- [Medidas y CSV](es-metrics.md)
- [Orientación y FFT](es-orientation.md)
- [Procesamiento](es-methods.md)
- [Cómo citar](es-cite.md)
- [Privacidad](es-privacy.md)

---

[Privacidad](es-privacy.md) · [Primeros pasos →](es-start.md)

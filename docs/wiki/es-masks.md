# Regiones y máscaras

[Vista general](es-home.md)　/　[Português](pt-masks.md) · **Español** · [English](en-masks.md)

**Quiero medir las fibras dentro de cada región de tejido.** En **Analyze fibers in**, seleccione **Within objects** y elija los objetos que delimitan las regiones en **Select parent objects**. Estos objetos deben estar definidos antes de ejecutar IdentifyFibers y no pueden superponerse. Si una fibra atraviesa dos regiones, puede aportar un segmento a cada una. Para seguirla a lo largo del campo, use **Entire image**.

**Ya tengo una máscara binaria.** Mantenga la imagen en escala de grises como entrada para medir la intensidad y seleccione la máscara en el campo correspondiente. Compruebe que ambas imágenes tengan el mismo tamaño y estén alineadas.

| Modo | Qué ocurre con la máscara |
|---|---|
| **CellProfiler binary image** en 2D | La máscara define qué píxeles pertenecen al primer plano. El cierre morfológico y el filtro de área siguen activos. Use un radio de 0 y un área mínima de 1 px² para evitar estos dos cambios. Puede seguir consultando el realce de Sato. |
| **CellProfiler binary volume** en 3D | La máscara debe tener el mismo espaciado que la pila. El módulo omite el realce y no genera `FiberEnhanced`. La anchura máxima sigue ayudando a estimar la dirección en los puntos donde se encuentran las fibras. |

[Calibración 3D](es-3d.md) · [Vista general](es-home.md) · [Solución de problemas](es-troubleshoot.md)

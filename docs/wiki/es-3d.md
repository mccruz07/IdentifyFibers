# Calibración 3D

[Vista general](es-home.md)　/　[Português](pt-3d.md) · **Español** · [English](en-3d.md)

Abra [demo/Fiber3D_demo.cppipe](../../demo/Fiber3D_demo.cppipe) y cargue solo [demo/fiber_phantom.ome.tif](../../demo/fiber_phantom.ome.tif). El volumen sintético contiene tres fibras. En la proyección XY, dos de ellas parecen cruzarse. En la vista XZ se aprecia que pasan a distintas profundidades.

![Proyección XY, trayectorias en XY y vista XZ del volumen sintético](../../demo/phantom_views.png)

### Convierta la calibración una sola vez

Consulte los metadatos de la adquisición. Use la distancia entre planos consecutivos. En este ejemplo, cada píxel mide 0,25 µm en X e Y. La separación entre planos es de 0,80 µm. Divida cada dimensión por el tamaño del píxel en Y. Para Z, la razón es **0,80 ÷ 0,25 = 3,2**.

| Dónde | Qué introducir o comprobar en este ejemplo |
|---|---|
| **NamesAndTypes** | **Process as 3D? → Yes**. En **Relative pixel spacing**, use X = 1, Y = 1 y Z = 3.2. |
| **IdentifyFibers** | **Image dimensionality → 3D volume**. En **Y pixel size (µm)**, escriba `0.25`. El valor inicial de cero indica que falta la calibración. |
| `Image.csv` | Compruebe `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` y `Fiber3D_VoxelSizeZ_um`. Deben ser 0,25, 0,25 y 0,80 µm, respectivamente. |

Use un solo canal y un único instante por volumen. Si X e Y son diferentes, calcule X/Y en lugar de asumir que vale 1. Un error en el espaciado puede cambiar tanto la trayectoria elegida como la longitud calculada.

### Qué resultados esperar

En el ejemplo con **Sato + Otsu**, las longitudes son de aproximadamente **19,25, 20,50 y 23,68 µm**. El pipeline usa anchuras de 0,6 a 1,5 µm y una longitud mínima de 4 µm. Un módulo nuevo empieza con anchuras de 0,5 a 2 µm y una longitud mínima de 3 µm. En su muestra, ajuste estos valores a la estructura más pequeña que desee medir.

En **3D segmentation source**, pruebe [Sato + hysteresis](../../demo/Fiber3D_hysteresis.cppipe) cuando desaparezca un tramo visible y [Sato + ridge hysteresis](../../demo/Fiber3D_ridge.cppipe) cuando dos fibras se acerquen o una curva pierda intensidad. Revise los planos anteriores y posteriores a la interrupción. La tabla resume toda la pila. Los ejemplos 3D exportan las medidas. Añada **SaveImages** si quiere guardar el trazado. [Cómo citar los modos de histéresis](es-cite.md).

Para trabajar con dos volúmenes reales de colágeno tipo I, use [demo/Fiber3D_gel_Rossen.cppipe](../../demo/Fiber3D_gel_Rossen.cppipe) y los [dos archivos TIFF externos](../../demo/gel_sources.json). La calibración es específica de estos archivos.

[Comparar métodos](es-compare.md) · [Vista general](es-home.md) · [Regiones y máscaras](es-masks.md)

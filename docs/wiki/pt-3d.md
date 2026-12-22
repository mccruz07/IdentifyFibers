# Calibração 3D

[Visão geral](pt-home.md)　/　**Português** · [Español](es-3d.md) · [English](en-3d.md)

Abra [demo/Fiber3D_demo.cppipe](../../demo/Fiber3D_demo.cppipe) e carregue apenas [demo/fiber_phantom.ome.tif](../../demo/fiber_phantom.ome.tif). O volume sintético contém três fibras. Na projeção XY, duas delas parecem se cruzar. Na vista XZ, você consegue ver que passam em profundidades diferentes.

![Projeção XY, trajetórias em XY e vista XZ do volume sintético](../../demo/phantom_views.png)

### Converta a calibração uma vez

Consulte os metadados da aquisição. Use a distância entre os planos sucessivos. Neste exemplo, cada pixel mede 0,25 µm em X e Y e os planos estão separados por 0,80 µm. Divida cada dimensão pelo tamanho de Y. Para Z, a razão é **0,80 ÷ 0,25 = 3,2**.

| Onde | O que informar para este exemplo |
|---|---|
| **NamesAndTypes** | **Process as 3D? → Yes**. Em **Relative pixel spacing**, use X = 1, Y = 1 e Z = 3.2. |
| **IdentifyFibers** | **Image dimensionality → 3D volume**. Em **Y pixel size (µm)**, digite `0.25`. O valor inicial zero indica que falta a calibração. |
| `Image.csv` | Confira `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` e `Fiber3D_VoxelSizeZ_um`. Devem ser 0,25, 0,25 e 0,80 µm, respectivamente. |

Use um canal e um instante por volume. Se X e Y forem diferentes, calcule X/Y em vez de assumir 1. Um erro de espaçamento pode mudar tanto o caminho escolhido quanto o comprimento calculado.

### O que você deve encontrar

No exemplo com **Sato + Otsu**, os comprimentos são aproximadamente **19,25, 20,50 e 23,68 µm**. O pipeline usa larguras de 0,6 a 1,5 µm e comprimento mínimo de 4 µm. Um módulo novo começa com larguras de 0,5 a 2 µm e comprimento mínimo de 3 µm. Em sua amostra, ajuste esses valores à menor estrutura que deseja medir.

Em **3D segmentation source**, compare [Sato + hysteresis](../../demo/Fiber3D_hysteresis.cppipe) quando um trecho visível desaparece e [Sato + ridge hysteresis](../../demo/Fiber3D_ridge.cppipe) quando duas fibras se aproximam ou uma curva perde intensidade. Percorra os planos anteriores e posteriores à falha. A tabela resume a pilha inteira. Os exemplos 3D exportam medições. Acrescente **SaveImages** se quiser salvar o traçado. [Como citar os modos de histerese](pt-cite.md).

Para trabalhar com dois volumes reais de colágeno tipo I, use [demo/Fiber3D_gel_Rossen.cppipe](../../demo/Fiber3D_gel_Rossen.cppipe) e os [dois TIFFs externos](../../demo/gel_sources.json). A calibração é específica desses arquivos.

[Comparar métodos](pt-compare.md) · [Visão geral](pt-home.md) · [Regiões e máscaras](pt-masks.md)

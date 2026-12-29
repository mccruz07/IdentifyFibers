# IdentifyFibers · 2.0.0rc1

[Português](#português) · [English](#english) · [Español](#español)

| Pipeline | Entrada · Input | Objetos · Objects |
| --- | --- | ---: |
| [2D · Probability](2D/Probability.cppipe) | [2D/input](2D/input) | 2 |
| [2D · Sensitivity](2D/Sensitivity.cppipe) | [2D/input](2D/input) | 2 |
| [3D · Probability](3D/Probability.cppipe) | [3D/input](3D/input) | 2 |

## Português

Abra um pipeline no CellProfiler 4.2.8. Em **Images**, arraste os dois TIFFs da pasta de entrada correspondente. Escolha uma pasta de saída vazia para cada execução. Use **Analyze Images** para gravar as tabelas. As imagens são simulações com duas fibras de intensidades diferentes. Não é preciso instalar um classificador.

**Probability.** O canal `FiberScore` identifica as fibras. A intensidade vem de `FiberSignal`. Com corte 0,5, confira se os dois objetos têm intensidades médias próximas de 0,255 e 0,672. A primeira fibra é mais escura que o corte aplicado ao outro canal. Esse é o controle que permite perceber uma troca de canais. O corte de probabilidade não atua sobre o sinal original.

**Sensitivity.** No exemplo 2D, os dois objetos permanecem iguais nas variações de 5%. Confira em `Fibers.csv` o escore 1 e a amplitude 0 px. Veja a imagem RGB gravada com o sufixo `_Review`. As medidas de espaço ficam em `Image.csv`. Estes arquivos verificam o funcionamento do plugin. Para avaliar fibras biológicas, confira campos anotados. [Manual](../../docs/manual.pt-BR.md)

## English

Open one pipeline in CellProfiler 4.2.8. Drag both TIFFs from the matching input folder into **Images**. Choose a fresh output folder for each run. Use **Analyze Images** to write the tables. The simulated fibers differ in brightness. No classifier installation is required.

**Probability.** The `FiberScore` channel locates the fibers. Intensity comes from `FiberSignal`. With the probability cutoff at 0.5, expect two mean intensities near 0.255 and 0.672. The first fiber is dimmer than the cutoff used on the other channel. This check helps detect a channel mix-up. The cutoff does not apply to the original signal.

**Sensitivity.** Both 2D regions stay unchanged under the 5% perturbations. Check for scores of 1 and ranges of 0 px in `Fibers.csv`. Open the RGB image ending in `_Review`. The space measurements appear in `Image.csv`. These examples verify operation. Assess biological performance on annotated fields. [Manual](../../docs/manual.en.md)

## Español

Abra un pipeline en CellProfiler 4.2.8. Arrastre los dos TIFF de la carpeta correspondiente a **Images**. Use una carpeta de salida vacía para cada ejecución. Seleccione **Analyze Images** para guardar las tablas. Las fibras simuladas tienen intensidades distintas. No se necesita instalar un clasificador.

**Probability.** El canal `FiberScore` localiza las fibras. La intensidad procede de `FiberSignal`. Con un umbral de probabilidad de 0,5, las dos intensidades medias deben aproximarse a 0,255 y 0,672. La primera fibra es más tenue que el umbral aplicado al otro canal. Este control permite detectar un intercambio de canales. El umbral no se aplica a la señal original.

**Sensitivity.** Las dos regiones 2D se mantienen al variar el factor un 5 %. En `Fibers.csv`, compruebe que los índices valen 1 y los intervalos son de 0 px. Abra la imagen RGB con sufijo `_Review`. Las medidas del espacio aparecen en `Image.csv`. Estos archivos verifican el funcionamiento. Evalúe el rendimiento biológico con campos anotados. [Manual](../../docs/manual.es.md)

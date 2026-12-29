# IdentifyFibers 2.0.0rc1 · 4 comparisons

[Português](#português) · [English](#english) · [Español](#español) · [Inspect.html](Inspect.html)

| Imagem · Image · Imagen | Referência · Off | Opção ativa · On | Objetos · Objects |
|---|---|---|---:|
| [Crossings.tif](2D/input/Crossings.tif) | [Reference](2D/Reference.cppipe) | [Junctions](2D/Junctions.cppipe) | 37 → 32 |
| [Neighbors.tif](2D/input/Neighbors.tif) | [Reference](2D/Reference.cppipe) | [Valleys](2D/Valleys.cppipe) | 2 → 2 |
| [Tips.tif](2D/input/Tips.tif) | [Otsu](2D/Otsu.cppipe) | [Gaps](2D/Gaps.cppipe) | 10 → 7 |
| [Depth.ome.tif](3D/input/Depth.ome.tif) | [Continuity](3D/Continuity.cppipe) | [Depth](3D/Depth.cppipe) | 4 → 2 |

## Português

Extraia o ZIP antes de abrir o [comparador](Inspect.html) no navegador. Ele funciona sem internet. Cada painel usa a imagem sintética e as trajetórias produzidas pela RC10. A seleção de um objeto é independente nos dois painéis. Uma cor semelhante em duas execuções não comprova a correspondência dos objetos.

Para repetir, carregue o pipeline da coluna de referência no CellProfiler 4.2.8. Arraste apenas a imagem da mesma linha para **Images**. Escolha uma pasta vazia para as saídas e execute. Repita com o segundo pipeline em outra pasta. Para executar o conjunto 2D de uma vez, use as três imagens de `2D/input` e separe as medições por `ImageNumber`.

- **Cruzamentos.** Compare as pontas nas 16 regiões. Chegar a 32 objetos ainda permite trocas entre braços de um X.
- **Paralelas.** O eixo mais curto passou de 65,11 para 100,15 px, comparando o menor comprimento em cada painel. As duas curvas percorrem 84 px na horizontal.
- **Sinal fraco.** Os dois pares superiores permanecem separados. Nos outros três, confira os conectores inferidos de 10, 10 e 8 px. O controle sem sinal ocupa a primeira linha.
- **Profundidade.** Compare as projeções YZ e XZ. O volume usa 0,25 µm em XY e 0,75 µm em Z. No eixo Z, a intensidade do emissor diminui 40 vezes entre as extremidades. Esta é uma simulação de atenuação.

Depois dos testes isolados, use [Combined](2D/Combined.cppipe) para verificar a interação dos três controles com Ridge. O método de limiar difere de Otsu. [Manual em português](../../docs/manual.pt-BR.md)

## English

Extract the ZIP and open the [viewer](Inspect.html) in a browser. It works offline. Each panel displays the synthetic signal and the actual RC10 paths. Object selection is independent in the two panels. A color does not track an identity across runs.

In CellProfiler 4.2.8, load the reference pipeline and add only the image in that row to **Images**. Run into an empty folder. Repeat with the other pipeline in a separate folder. To run the complete 2D set, add the three images in `2D/input` and group the results by `ImageNumber`.

- **Crossings.** Inspect the endpoints in all 16 tiles. Even 32 objects could include a switch between the arms of an X.
- **Parallel fibers.** The shorter path in each panel measures 65.11 and 100.15 px, respectively. Both curves span 84 px horizontally.
- **Weak signal.** The top two pairs remain separate. Inspect the three inferred lengths of 10, 10 and 8 px. The top row contains a true break.
- **Depth.** Compare YZ and XZ projections. Sampling is 0.25 µm in XY and 0.75 µm in Z. The simulated emitter fades 40-fold from one end to the other.

Use [Combined](2D/Combined.cppipe) to test all three 2D options together with Ridge after testing each individually. The threshold method differs from Otsu. [English manual](../../docs/manual.en.md)

## Español

Extraiga el ZIP y abra el [comparador](Inspect.html) en el navegador. Funciona sin conexión. Los paneles muestran la señal sintética y los trazados de la RC10. La selección de objetos es independiente en cada panel. Un mismo color en dos ejecuciones no demuestra que se trate del mismo objeto.

En CellProfiler 4.2.8, cargue el pipeline de referencia y añada solo la imagen de la misma fila a **Images**. Elija una carpeta de salida vacía. Repita con el otro pipeline en otra carpeta. Para analizar el conjunto 2D, use las tres imágenes de `2D/input` y separe las medidas por `ImageNumber`.

- **Cruces.** Revise los extremos en los 16 cuadros. Incluso con 32 objetos puede haber intercambios entre los brazos de una X.
- **Paralelas.** La trayectoria más corta de cada panel mide 65,11 y 100,15 px, respectivamente. Las dos curvas abarcan 84 px en horizontal.
- **Señal débil.** Los dos pares superiores permanecen separados. Revise las longitudes inferidas de 10, 10 y 8 px. La primera fila contiene una interrupción real.
- **Profundidad.** Compare las proyecciones YZ y XZ. El muestreo es de 0,25 µm en XY y 0,75 µm en Z. La intensidad simulada disminuye 40 veces entre los extremos.

Después de probar cada opción por separado, use [Combined](2D/Combined.cppipe) para comprobar la interacción de los tres ajustes con Ridge. El método de umbral difiere de Otsu. [Manual en español](../../docs/manual.es.md)

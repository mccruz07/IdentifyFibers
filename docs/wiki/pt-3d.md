# Calibre uma pilha Z

**PT** · [ES](es-3d.md) · [EN](en-3d.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/3d/)

A pré-análise estima larguras aparentes. Para converter as distâncias em micrômetros, consulte os metadados da aquisição. No exemplo a seguir, o lado do pixel em XY mede 0,25 µm e a distância entre planos mede 0,80 µm.

Abra [demo/Fiber3D_demo.cppipe](../../demo/Fiber3D_demo.cppipe) e carregue apenas [demo/fiber_phantom.ome.tif](../../demo/fiber_phantom.ome.tif). O volume sintético contém três fibras. Na projeção XY, duas delas parecem se cruzar. Na vista XZ, você consegue ver que passam em profundidades diferentes.

![Projeção XY, trajetórias em XY e vista XZ do volume sintético](../../demo/phantom_views.png)

### Converta a calibração uma vez

Consulte os metadados da aquisição. Use a distância entre os planos sucessivos. Neste exemplo, cada pixel mede 0,25 µm em X e Y e os planos estão separados por 0,80 µm. Divida cada dimensão pelo tamanho de Y. Para Z, a razão é **0,80 ÷ 0,25 = 3,2**.

| Onde | O que informar para este exemplo |
|---|---|
| **NamesAndTypes** | **Process as 3D? → Yes**. Em **Relative pixel spacing**, use X = 1, Y = 1 e Z = 3.2. |
| **IdentifyFibers** | **Image dimensionality → 3D volume**. Em **Y pixel size (µm)**, digite `0.25`. O valor inicial zero indica que falta a calibração. |
| `Image.csv` | Confira `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` e `Fiber3D_VoxelSizeZ_um`. Devem ser 0,25, 0,25 e 0,80 µm, respectivamente. |

Use um canal e um tempo por volume. **Se os pixels forem retangulares**, escolha **Enter X and Z spacing directly? → Yes** no plugin e informe X, Y e Z em µm também na prévia. Em nossos testes, o CellProfiler 4.2.8 pôde inverter a ordem de X e Y ao repassar as razões de espaçamento. A entrada direta vale apenas para este módulo. Confira a calibração usada por cada módulo do pipeline.

**Mantenha a mesma forma de importação.** Em um gel de colágeno, a estimativa com os valores inteiros originais levou a 50 trajetórias. Com a imagem convertida pelo CellProfiler, obtivemos 58. Cada faixa, quando fixada, produziu os mesmos rótulos nas duas representações. O gel não tinha anotação individual. Faça a prévia no mesmo pipeline em que pretende medir e preserve o modo de leitura, o canal e o tratamento de intensidade.

No [QuickStart 3D](../../examples/QuickStart/3D/Preview.cppipe), adicione só [Field.ome.tif](../../examples/QuickStart/3D/input/Field.ome.tif). X = 0,50 µm, Y = 0,25 µm e Z = 0,80 µm. A prévia mostra um plano adquirido. As estatísticas reúnem os 78 perfis dos planos amostrados. Há duas fibras em profundidades distintas. As inclinações e a resolução axial limitam a interpretação da largura.

![Plano adquirido com uma fibra em destaque. A estatística à direita considera todo o volume](../assets/preview3d.png)

### O que você deve encontrar

Com **Sato + Otsu** em `Fiber3D_demo`, os três comprimentos são aproximadamente **19,25, 20,50 e 23,68 µm**. O exemplo usa larguras fixas de 0,6 a 1,5 µm e comprimento mínimo de 4 µm. Em um módulo novo, o comprimento mínimo inicial é 3 µm. Revise esse critério de acordo com a pergunta biológica.

Em **3D segmentation source**, compare [Sato + hysteresis](../../demo/Fiber3D_hysteresis.cppipe) quando um trecho visível desaparece e [Sato + ridge hysteresis](../../demo/Fiber3D_ridge.cppipe) quando duas fibras se aproximam ou uma curva perde intensidade. Percorra os planos anteriores e posteriores à falha. A tabela resume a pilha inteira. Os exemplos 3D exportam medições. Acrescente **SaveImages** se quiser salvar o traçado. [Como citar os modos de histerese](#como-citar-os-modos-de-histerese).

Para trabalhar com dois volumes reais de colágeno tipo I, use [demo/Fiber3D_gel_Rossen.cppipe](../../demo/Fiber3D_gel_Rossen.cppipe) e os [dois TIFFs externos](../../demo/gel_sources.json). A calibração é específica desses arquivos.

### A curva continua quando o sinal diminui?

Escolha uma curva com as duas extremidades visíveis e uma interrupção que pareça verdadeira. Abra [Sato + ridge hysteresis](../../demo/Fiber3D_ridge.cppipe) e [Sato + continuity](../../demo/Fiber3D_continuity.cppipe) no mesmo volume. Substitua a calibração dos exemplos pela da aquisição. Em **3D segmentation source**, mude apenas a opção de segmentação. Avance e recue em Z. Uma linha convincente mantém a direção das pontas, acompanha o arco e não migra para a vizinha mais brilhante.

Acompanhe um ramo em planos consecutivos. Em **Sato + continuity**, dois fragmentos da mesma região podem formar um único trajeto antes do filtro de comprimento. Cada ponta precisa apontar para a outra e ter apenas uma parceira compatível. A ligação exige contraste local nos voxels já segmentados. A busca alcança no máximo a largura máxima esperada, em unidades físicas. Como o aumento da largura também amplia a busca, meça primeiro fibras isoladas. Uma vizinha brilhante ou uma junção pode favorecer uma ligação incorreta. Compare a mesma região em Ridge e examine os dois lados do encontro.

No painel **Centerlines**, branco marca um voxel visitado por dois ou mais trajetos aceitos. A linha **Shared center sites** conta cada voxel uma vez, mesmo se três trajetos passarem ali. Se um único trajeto retornar ao mesmo voxel, esse retorno não aumenta a contagem. Um ponto branco isolado pode indicar um cruzamento. Uma sequência de pontos brancos merece inspeção nas fatias adjacentes. A ausência de branco também ocorre quando duas fibras acabam reunidas em um único trajeto.

O painel **Fiber objects** continua atribuindo cada voxel a uma única região. A imagem de esqueleto salva é binária. A marca branca existe somente na visualização 3D e não cria objetos, exclui voxels ou altera os CSVs. Para obter as coordenadas e os IDs a partir de uma imagem isolada, use a [ferramenta de comparação](../../tools/COMPARE.md#português).

---

[Comparar métodos](pt-compare.md) · [Regiões e máscaras →](pt-masks.md)

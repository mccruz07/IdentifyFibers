# Escolha a medida para sua pergunta

**PT** · [ES](es-metrics.md) · [EN](en-metrics.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/metrics/)

### Confira a pré-análise em Image.csv

Na prévia, procure `FiberSurvey_Supported`. O valor 1 indica suporte. Na extração, procure `FiberSetup_*`. Os sufixos `_px` e `_um` distinguem pixels e micrômetros. Mais de uma instância pode acrescentar um identificador às colunas.

| Campo após `FiberSetup_` | Interpretação |
|---|---|
| `Source` | 0 para largura fixa, 1 para estimativa por imagem e 2 para referência. |
| `Applied` e `Fallback` | 1 indica que a estimativa foi aplicada ou que houve retorno ao padrão, respectivamente. Com faixa fixa ambos são 0. |
| `Profiles` e `DoublePeaks` | Número de perfis aceitos e, em 2D, de perfis com dois picos. |
| `Q25FWHM`, `MedianFWHM` e `Q75FWHM` | Quartis e mediana dos perfis amostrados. A origem é a referência se `Source = 2`. |
| `MinWidth`, `MaxWidth` e `Scales` | Faixa e número de escalas usados. Zero escalas indica **Oriented tracks**. |
| `MinimumLength` | Comprimento mínimo definido no pipeline. |
| `ThresholdRegions`, `MedianLowCut` e `MedianHighCut` | Número de regiões com limiares registrados e medianas dos cortes inferior e superior no sinal processado. |

No modo fixo, ative **Export setup measurements for fixed widths?** em **Show advanced settings** para conferir a faixa. As larguras dos perfis ficam ausentes, pois o módulo não mediu novos perfis.

No guia interativo, abra **Medidas e CSV** e escolha `Image.csv`. O navegador lê a tabela localmente. Comece pelo exemplo de 66 campos de microtúbulos. Separe os casos de retorno ao padrão e compare as medianas aceitas com as imagens. A distribuição compara campos com a mesma amostragem, sem inferir diferenças biológicas.

Com três ou mais campos aceitos de larguras diferentes, os cartões localizam medições estreitas, centrais e largas. A faixa central vem de um campo observado, o inferior dos dois centrais quando há um número par de campos. A escolha não leva em conta o grupo experimental.

**[Compare 12 resultados na mesma imagem anotada](../assets/Compare.html)**

Alterne entre os três detectores e as quatro origens da faixa de largura. Aumente a imagem sobre uma extremidade ou um cruzamento. Os dois painéis se deslocam juntos. O visor usa resultados já calculados para o campo IRM_000. Você pode abrir o arquivo localmente no navegador.

**Experimente com os três cartões.** No CSV de exemplo, procure as imagens 40, 22 e 45. O Ridge propôs 1–4, 1–5 e 1–8 px, respectivamente. Aplicamos cada faixa aos mesmos 63 campos restantes e contamos, ao todo, 4.186, 5.181 e 8.196 objetos. A escolha da faixa por si só mudou a contagem. Use esses três campos como pontos de inspeção. Antes de fixar a faixa, verifique em campos de cada grupo se ela preserva as pontas e separa as vizinhas.

Com o nome padrão **Fibers**, cada linha de `Fibers.csv` descreve um objeto e cada linha de `Image.csv` resume uma imagem ou um volume. Use `ImageNumber` e `ObjectNumber` juntos para localizar uma fibra. O número do objeto pode mudar entre execuções.

| Pergunta | Coluna 2D | Coluna 3D |
|---|---|---|
| Quantos objetos foram aceitos? | `Count_Fibers` | `Count_Fibers` |
| Quanto mede o caminho ao longo da fibra? | `Fiber_CenterlineLength` em px | `Fiber3D_PathLength_um` em µm |
| Qual é a distância reta entre as pontas? | `Fiber_EndToEndLength` em px | `Fiber3D_EndToEnd_um` em µm |
| Quanto a trajetória se aproxima de uma reta? | `Fiber_Straightness` | `Fiber3D_Straightness` |
| Qual é a largura aparente média? | `Fiber_WidthMean` em px | `Fiber3D_ApparentWidth_um` em µm |
| Qual é a intensidade média da região? | `Fiber_IntensityMean` | `Fiber3D_IntensityMean` |
| Quanto sinal foi atribuído à região? | `Fiber_IntensityIntegrated` | `Fiber3D_IntensityIntegrated` |

### Como conferir um caso duvidoso

**Duas trajetórias passam pela mesma região?** Em `Fibers.csv`, filtre `Fiber_ComponentPathCount` (2D) ou `Fiber3D_ComponentPathCount` (3D) por valores maiores que 1. O número indica quantos trajetos aceitos compartilham aquele componente conectado da máscara, incluindo o atual. Em 2D, se o trajeto fornece marcadores a mais de um componente, aparece o maior grupo. Volte à imagem original e siga cada braço até a outra extremidade. Em uma rede densa, muitos objetos podem receber o mesmo valor. O filtro serve para localizar encontros. Não exclua essas linhas automaticamente. Um valor de 1 também pode corresponder a um feixe que o microscópio não separou.

**A máscara perdeu sinal?** Confira `FiberQC_AssignedContrastPercent` em `Image.csv` (2D). Para fibras brilhantes, somamos o sinal que excede a mediana de cada região e calculamos a porcentagem desse total que ficou nos objetos. Cada pixel entra uma única vez. Um campo sem contraste produz um valor ausente. Ruído e sinal difuso também entram na soma. Compare configurações na mesma imagem. A cobertura do esqueleto pode chegar a 100% mesmo quando a máscara perdeu uma fibra inteira.

**O centro é mais claro do que as duas laterais?** Em 2D, no modo Coherence hysteresis, `Fiber_FlankSupportFraction` informa a fração dos pontos do trajeto em que há amostras válidas no centro e nas duas faixas laterais. Um valor de 1 indica que foi possível avaliar os dois lados ao longo de todo o trajeto. Uma máscara estreita pode deixar poucos perfis utilizáveis. Inspecione esses objetos antes de incluí-los. Essa fração descreve a amostragem e não estima a probabilidade de acerto.

**Dois ramos se separam e voltam a se encontrar?** Em 3D, `Fiber3D_RejoiningPathCount` conta os parceiros distintos para os quais as duas pontas de um trajeto aberto estão no outro, com pelo menos um ponto fora dele. Cada parceiro registra o par. Confira planos Z consecutivos para distinguir uma alça de uma falha na máscara. O indicador preserva os dois trajetos. O valor zero não descarta outros tipos de sobreposição.

**Está comparando versões?** Em uma junção 3D com duas direções igualmente plausíveis, esta versão calcula a diferença entre os índices dos voxels antes de aplicar a calibração. A escolha do ramo pode mudar. Use a mesma versão e calibração em todos os grupos e confira os planos originais.

**Faltou uma fibra paralela de sinal fraco?** Em 2D, com Ridge hysteresis e reconstrução de cruzamentos, `Fiber_RidgePairWarning` vale 1 quando os perfis transversais mostram duas cristas persistentes e faltam pontos de suporte para traçar as duas. Inspecione o objeto e os vizinhos na imagem original. O valor 0 inclui métodos e regiões onde a verificação não foi executada. Uma interrupção verdadeira também pode gerar esse aviso. Evite somar uma fibra à contagem com base nele. Diminuir o limiar pode unir os lados de uma lacuna.

**A fibra foi cortada?** O valor 1 em `Fiber_TouchesAnalysisEdge` (2D) ou `Fiber3D_TouchesAnalysisEdge` (3D) indica que a região atribuída toca o limite da imagem, uma amostra excluída ou o limite do objeto que delimita a análise. O contato ocorre por uma aresta do pixel ou uma face do voxel. Uma fibra pode acompanhar a borda sem ter sido cortada. Inspecione as pontas e compare a distribuição dos comprimentos com e sem os objetos sinalizados. O plugin mantém os dois grupos.

Para montar uma lista de inspeção, coloque uma cópia de `Fibers.csv` na raiz do repositório completo e execute `python tools/review_objects.py Fibers.csv review.csv`. Exporte as colunas de controle e o comprimento da trajetória. A lista mantém todos os identificadores e coloca os objetos sinalizados no início de cada imagem. Uma trajetória sem aviso ainda pode conter um erro.

**Onde a fibra termina?** Use `Fiber3D_PathLength_um` para o comprimento da linha central. Em **Sato + ridge hysteresis**, compare com `Fiber3D_HalfHeightLength_um`. Essa medida estima a distância ao longo do traçado até o ponto em que o contraste cai à metade do nível interno de cada ponta. É útil para fontes com sinal relativamente uniforme e término abrupto. Uma ponta arredondada pode parecer mais longa. Se o perfil for ambíguo, cortado ou muito fraco, a estimativa pode ficar ausente. Registre quantos valores faltaram. Os resumos e o filtro de comprimento continuam usando a linha central.

**Comprimento.** No exemplo 2D com Otsu, `FiberSummary_MeanCenterlineLength` vale 45,502 px e `FiberSummary_MeanLength` vale 46,693 px. O segundo resume `Fiber_Length`, o eixo maior da região. Para medir uma curva, use a primeira coluna. Se os pixels forem quadrados, multiplique a trajetória em px pelo tamanho do pixel em µm. Em 3D, `Fiber3D_VoxelPathLength_um` acompanha os passos entre voxels. `Fiber3D_PathLength_um` acompanha a curva suavizada.

**Forma e largura.** A retidão divide a distância entre pontas pelo comprimento da trajetória. Quanto mais perto de 1, mais reta a fibra. Em 2D, `Fiber_Tortuosity` é a razão inversa quando definida. `Fiber_CurvatureMean` e `Fiber_CurvatureMaximum` medem mudanças de direção por unidade de comprimento. São sensíveis à amostragem. A largura deriva da distância ao fundo da máscara antes da divisão em regiões. Cruzamentos, desfoque e feixes podem aumentá-la.

**Intensidade e tamanho da região.** Cada pixel ou voxel atribuído pertence a um objeto. A intensidade integrada soma o sinal de entrada nesses pontos. Compare aquisições com exposição, ganho e amostragem compatíveis. Para medir área em 2D, aplique **MeasureObjectSizeShape** a **Fibers**. Em 3D, consulte `Fiber3D_Volume_um3`.

**Vizinhança em 2D.** `Fiber_NearestCentroidDistance` mede a distância ao centroide mais próximo na mesma região, mesmo fora do raio. `Fiber_Isolated` indica ausência de vizinhos dentro do raio. `Fiber_NeighborAlignment` resume a semelhança de orientação com esses vizinhos.

**Os trajetos são iguais, mas a intensidade mudou?** Verifique a escala de leitura e compare os limites entre as regiões. Em 25 pilhas de 8 bits, a leitura pelo CellProfiler preservou os caminhos do motor executado com inteiros. Em 11 delas, alguns voxels passaram de um objeto a outro. Um voxel pesa mais na soma de uma região pequena. Mantenha a mesma forma de importação ao comparar os grupos.

### Resumos e imagens de saída

- Para comprimento total, use `FiberSummary_TotalCenterlineLength` em 2D e `FiberSummary_TotalPathLength_um` em 3D. Com **Within objects**, veja também `Children_Fibers_Count` na tabela das regiões e `Parent_` seguido do nome da região na tabela das fibras.
- Em 3D, `FiberSummary_MeanObjectIntensity` dá o mesmo peso a cada fibra. `FiberSummary_TotalIntegratedIntensity` soma o sinal de todas as regiões atribuídas. `FiberSummary_TotalVolume_um3` soma os volumes. Sem fibras, os totais são zero e as médias e medianas ficam indefinidas (`NaN`).
- Examine `Fiber3D_TouchesImageEdge` e `Fiber3D_FallbackTrace`. O primeiro indica contato com a borda da aquisição. O segundo identifica uma rota alternativa. Confira essas trajetórias antes de interpretar comprimentos extremos.
- Em 2D, `FiberSkeleton` inclui trajetórias anteriores ao filtro de comprimento. Em 3D, mostra as linhas centrais aceitas. O exemplo 2D salva essa imagem. Para guardar também o realce, o diagnóstico ou o relatório, configure **SaveImages** para cada saída.
- Escolha nomes diferentes para os objetos e imagens de saída de cada módulo IdentifyFibers, inclusive nas opções ocultas. A primeira instância mantém os nomes anteriores das colunas. Nas seguintes, os resumos de imagem e de objetos parentais, o controle de qualidade e a FFT recebem o sufixo do objeto, por exemplo `_Actina`. Os nomes 3D personalizados continuam identificando os resumos. Módulos desativados entram na ordem. Confira as colunas usadas nas etapas seguintes ao atualizar, reordenar ou remover módulos.



[Conferir o lote](https://mccruz07.github.io/IdentifyFibers/pt/metrics/#survey)

---

[Solução de problemas](pt-troubleshoot.md) · [Orientação e FFT →](pt-orientation.md)

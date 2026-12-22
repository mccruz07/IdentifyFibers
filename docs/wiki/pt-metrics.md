# Medidas e CSV

[Visão geral](pt-home.md)　/　**Português** · [Español](es-metrics.md) · [English](en-metrics.md)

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

**Comprimento.** No exemplo 2D com Otsu, `FiberSummary_MeanCenterlineLength` vale 45,502 px e `FiberSummary_MeanLength` vale 46,693 px. O segundo resume `Fiber_Length`, o eixo maior da região. Para medir uma curva, use a primeira coluna. Se os pixels forem quadrados, multiplique a trajetória em px pelo tamanho do pixel em µm. Em 3D, `Fiber3D_VoxelPathLength_um` acompanha os passos entre voxels. `Fiber3D_PathLength_um` acompanha a curva suavizada.

**Forma e largura.** A retidão divide a distância entre pontas pelo comprimento da trajetória. Quanto mais perto de 1, mais reta a fibra. Em 2D, `Fiber_Tortuosity` é a razão inversa quando definida. `Fiber_CurvatureMean` e `Fiber_CurvatureMaximum` medem mudanças de direção por unidade de comprimento. São sensíveis à amostragem. A largura deriva da distância ao fundo da máscara antes da divisão em regiões. Cruzamentos, desfoque e feixes podem aumentá-la.

**Intensidade e tamanho da região.** Cada pixel ou voxel atribuído pertence a um objeto. A intensidade integrada soma o sinal de entrada nesses pontos. Compare aquisições com exposição, ganho e amostragem compatíveis. Para medir área em 2D, aplique **MeasureObjectSizeShape** a **Fibers**. Em 3D, consulte `Fiber3D_Volume_um3`.

**Vizinhança em 2D.** `Fiber_NearestCentroidDistance` mede a distância ao centroide mais próximo na mesma região, mesmo fora do raio. `Fiber_Isolated` indica ausência de vizinhos dentro do raio. `Fiber_NeighborAlignment` resume a semelhança de orientação com esses vizinhos.

### Resumos e imagens de saída

- Para comprimento total, use `FiberSummary_TotalCenterlineLength` em 2D e `FiberSummary_TotalPathLength_um` em 3D. Com **Within objects**, veja também `Children_Fibers_Count` na tabela das regiões e `Parent_` seguido do nome da região na tabela das fibras.
- Em 3D, `FiberSummary_MeanObjectIntensity` dá o mesmo peso a cada fibra. `FiberSummary_TotalIntegratedIntensity` soma o sinal de todas as regiões atribuídas. `FiberSummary_TotalVolume_um3` soma os volumes. Sem fibras, os totais são zero e as médias e medianas ficam indefinidas (`NaN`).
- Examine `Fiber3D_TouchesImageEdge` e `Fiber3D_FallbackTrace`. O primeiro indica contato com a borda da aquisição. O segundo identifica uma rota alternativa. Confira essas trajetórias antes de interpretar comprimentos extremos.
- Em 2D, `FiberSkeleton` inclui trajetórias anteriores ao filtro de comprimento. Em 3D, mostra as linhas centrais aceitas. O exemplo 2D salva essa imagem. Para guardar também o realce, o diagnóstico ou o relatório, configure **SaveImages** para cada saída.
- Compare métodos 2D em execuções separadas. Dois módulos no mesmo pipeline podem gravar resumos nas mesmas colunas. Em 3D, nomes personalizados de objetos aparecem como sufixos nos resumos. Use nomes distintos para objetos e imagens.

[Solução de problemas](pt-troubleshoot.md) · [Visão geral](pt-home.md) · [Orientação e FFT](pt-orientation.md)

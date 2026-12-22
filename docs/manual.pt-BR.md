# IdentifyFibers 1.0

**Português** · [English](manual.en.md) · [Español](manual.es.md) · [Início](../README.pt-BR.md)

Você quer saber se as fibras ficaram mais curtas depois de um tratamento. Na imagem tratada, a marcação também está mais fraca. Se o programa perder o sinal no meio de uma fibra, ele pode contar dois fragmentos curtos. **Como distinguir uma alteração na amostra de uma falha no traçado?**

Escolha uma fibra isolada, um trecho fraco e um cruzamento. Marque onde você espera encontrar as extremidades. Use esses mesmos três locais para avaliar cada ajuste. Os nomes em inglês neste manual são os que aparecem no CellProfiler 4.2.8.

**Ir direto para** · [Primeiro teste](#1-faça-o-primeiro-teste) · [Limiar em 2D](#2-escolha-a-escala-e-o-limiar-em-2d) · [Calibração 3D](#3-calibre-uma-pilha-z) · [Máscaras](#4-use-uma-região-ou-uma-máscara) · [Solução de problemas](#5-corrija-o-problema-que-você-vê) · [Colunas do CSV](#6-escolha-a-medida-para-sua-pergunta) · [Orientação](#7-interprete-a-orientação-e-o-alinhamento) · [Método e referências](#8-entenda-o-processamento-e-registre-a-análise)

## 1. Faça o primeiro teste

1. Extraia o pacote. Nas preferências do CellProfiler, selecione `active_plugins` como pasta de plugins. Mantenha `identifyfibers.py` e a pasta `identifyfibers_engine` juntos. Reinicie o programa.
2. Abra [demo/Fiber2D_demo.cppipe](../demo/Fiber2D_demo.cppipe). Em **Images**, adicione apenas [tests/fixtures/2B_D9_ROI2.tif](../tests/fixtures/2B_D9_ROI2.tif). Escolha uma pasta de saída vazia.
3. Entre em **Test Mode**. Ative a exibição do módulo **IdentifyFibers** e avance com **Step** até ver o resultado. Compare os três locais que você escolheu.
4. Saia do modo de teste e use **Analyze Images**. Abra `Image.csv` para ver o resumo e `Fibers.csv` para examinar cada trajetória. Neste exemplo, espere **105 objetos** e comprimento médio de **45,502 px**.

Para montar seu próprio pipeline, adicione **Object Processing → IdentifyFibers** depois de definir o canal em **NamesAndTypes**. Selecione um canal em tons de cinza com fibras claras sobre fundo escuro. Acrescente **ExportToSpreadsheet** para gerar tabelas e **SaveImages** para salvar as imagens que desejar.

### Leia a imagem antes de olhar a contagem

![Painel do CellProfiler com a imagem original, o realce, as regiões, as linhas centrais e as medidas](assets/representative.png)

*Exemplo visual de outro campo.* A captura mostra 79 objetos com larguras esperadas de 1 a 4 px. O arquivo de demonstração acima usa outra imagem.

| Painel | Pergunta a fazer |
|---|---|
| **Input fiber image** | Onde a fibra começa e termina? Existe um intervalo escuro entre as vizinhas? |
| **Sato enhancement** | O realce mantém o trecho fraco? Duas fibras próximas viraram uma faixa única? |
| **Centerlines** | A linha colorida chega à ponta certa depois do cruzamento? |
| **Fiber regions** | A região acompanha a linha central ou inclui parte da vizinha? |

Uma linha central correta pode ter uma região mal delimitada. Isso afeta a intensidade atribuída à fibra, mesmo que o comprimento esteja correto. A contagem do painel considera toda a área analisada, inclusive o que está fora do zoom.

## 2. Escolha a escala e o limiar em 2D

Na imagem original, meça a largura perpendicularmente ao eixo de várias fibras isoladas. Se as fibras de interesse têm de 2 a 5 px de espessura, experimente esse intervalo. Medir a largura do feixe inteiro pode dificultar a separação das fibras que o compõem.

![A largura é medida de um lado ao outro. A trajetória segue a curva. Um cruzamento curto difere de um trecho compartilhado](assets/geometry.pt-BR.svg)

### Comece com quatro ajustes

Os valores abaixo são os padrões de um módulo novo. Os parâmetros de largura orientam o realce. Uma fibra pode ter largura medida fora desse intervalo.

| Controle | Padrão | O que muda quando você ajusta |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Aumentar reduz a influência das estruturas finas. Diminuir pode recuperá-las, junto com ruído. Abaixo de 1 px, a escala mais fina do filtro permanece igual. |
| **Maximum expected fiber width** | 8 px | Aumentar favorece estruturas largas e pode fundir vizinhas. Diminuir ajuda a preservar a separação, mas pode perder fibras grossas. |
| **Threshold correction factor** | 1 | Diminuir inclui trechos fracos e mais fundo. Aumentar exclui fundo e pode encurtar as pontas. Examine os dois efeitos. |
| **Minimum fiber length** | 15 px | Aumentar elimina trajetórias curtas, inclusive ramos reais. Diminuir retém fragmentos. Esse filtro é aplicado depois do traçado. |

### Quando trocar o método

Comece com **Otsu** em **Threshold method**. Se o fundo entrar na máscara, compare com **Li**. Se você vê a fibra atravessar um trecho fraco, experimente **Directional hysteresis**. Se houver duas cristas próximas ou uma curva que perde sinal, compare com **Ridge hysteresis**. Nos dois modos de histerese, uma região forte pode sustentar a inclusão de sinal mais fraco. O fator de correção atua nos dois limiares. [Como citar os modos de histerese](#como-citar-os-modos-de-histerese).

**Manual** usa um corte no realce normalizado de 0 a 1, inicialmente 0,15. **Percentile** usa a posição na distribuição do realce, inicialmente o percentil 75. Valores maiores tornam a seleção mais restritiva. O percentil 75 não significa que 75% das fibras serão mantidas.

### Um exercício com a mesma imagem

Use a imagem do primeiro teste. Compare [demo/Fiber2D_demo.cppipe](../demo/Fiber2D_demo.cppipe), [demo/Fiber2D_hysteresis.cppipe](../demo/Fiber2D_hysteresis.cppipe) e [demo/Fiber2D_ridge.cppipe](../demo/Fiber2D_ridge.cppipe) em pastas de saída separadas.

| Método | Objetos | Comprimento médio | Cobertura |
|---|---:|---:|---:|
| Otsu | 105 | 45,502 px | 77,6% |
| Directional hysteresis | 221 | 48,094 px | 81,2% |
| Ridge hysteresis | 225 | 36,112 px | 65,7% |

**Siga a faixa que desce da esquerda para a direita.** Onde o traçado de Otsu se interrompe, há sinal na imagem original? Amplie a figura e compare o caminho que cada método seguiu.

![Compare o traçado da fibra diagonal nos três métodos de limiarização](assets/compare.png)

*Os quatro painéis mostram o mesmo recorte. As cores distinguem trajetórias dentro de cada painel e podem mudar de um método para outro. A tabela resume o campo inteiro.*

Qual método você escolheria? Volte às três regiões marcadas. Com 225 objetos, você pode ter recuperado fibras que antes passavam despercebidas ou dividido fibras longas. Para decidir, siga cada linha entre as extremidades e observe se surgiram conexões através do fundo.

**Cobertura geométrica** é a porcentagem dos pixels do esqueleto da máscara que ficam a até 2 px de uma trajetória aceita. A máscara muda com o método, portanto a referência também muda. Duas trajetórias que trocam de identidade em um cruzamento podem ter cobertura alta. Veja `FiberUncoveredSkeleton` para localizar trechos a revisar. Os 2 px são uma tolerância de diagnóstico. Não definem uma distância mínima entre fibras.

## 3. Calibre uma pilha Z

Abra [demo/Fiber3D_demo.cppipe](../demo/Fiber3D_demo.cppipe) e carregue apenas [demo/fiber_phantom.ome.tif](../demo/fiber_phantom.ome.tif). O volume sintético contém três fibras. Na projeção XY, duas delas parecem se cruzar. Na vista XZ, você consegue ver que passam em profundidades diferentes.

![Projeção XY, trajetórias em XY e vista XZ do volume sintético](../demo/phantom_views.png)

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

Em **3D segmentation source**, compare [Sato + hysteresis](../demo/Fiber3D_hysteresis.cppipe) quando um trecho visível desaparece e [Sato + ridge hysteresis](../demo/Fiber3D_ridge.cppipe) quando duas fibras se aproximam ou uma curva perde intensidade. Percorra os planos anteriores e posteriores à falha. A tabela resume a pilha inteira. Os exemplos 3D exportam medições. Acrescente **SaveImages** se quiser salvar o traçado. [Como citar os modos de histerese](#como-citar-os-modos-de-histerese).

Para trabalhar com dois volumes reais de colágeno tipo I, use [demo/Fiber3D_gel_Rossen.cppipe](../demo/Fiber3D_gel_Rossen.cppipe) e os [dois TIFFs externos](../demo/gel_sources.json). A calibração é específica desses arquivos.

## 4. Use uma região ou uma máscara

**Quero medir as fibras dentro de cada região de tecido.** Em **Analyze fibers in**, selecione **Within objects** e escolha os objetos que delimitam as regiões em **Select parent objects**. Eles precisam estar definidos antes do IdentifyFibers e não podem se sobrepor. Uma fibra que atravessa duas regiões pode contribuir com um segmento em cada uma. Para seguir a fibra pelo campo, use **Entire image**.

**Já tenho uma máscara binária.** Mantenha a imagem em tons de cinza como entrada para medir a intensidade e forneça a máscara no campo separado. Confira se as imagens têm o mesmo tamanho e estão alinhadas.

| Modo | O que acontece com a máscara |
|---|---|
| **CellProfiler binary image** em 2D | A máscara define o primeiro plano. O fechamento e o filtro de área continuam ativos. Use raio 0 e área mínima 1 px² para evitar essas duas alterações. O realce Sato continua disponível para inspeção. |
| **CellProfiler binary volume** em 3D | A máscara precisa ter o mesmo espaçamento da pilha. O módulo pula o realce e não produz `FiberEnhanced`. A largura máxima ainda ajuda a estimar a direção nos encontros entre fibras. |

## 5. Corrija o problema que você vê

Compare os mesmos pontos antes e depois de cada mudança. Em **Show advanced settings?**, escolha **Yes** para ver os controles adicionais. Ao escondê-los, você mantém os valores configurados.

| O que você vê | Primeiro teste | O que conferir em seguida |
|---|---|---|
| Uma fibra termina no meio de um trecho visível | Compare o realce com a imagem original. Teste a histerese antes de reduzir o comprimento mínimo. | A trajetória recuperada segue o sinal? Alguma ligação atravessou uma região sem sinal? |
| Duas paralelas formam uma faixa larga | Examine perfis de intensidade perpendiculares às fibras em vários pontos. Em 2D, teste **Closing radius** em 0. | Se dois picos persistem, compare o modo Ridge. Se só há um pico, registre a separação como incerta. |
| Duas cores percorrem a mesma fibra | Siga cada uma até as duas pontas e, em 3D, percorra os planos vizinhos. | Um encontro breve pode ser um cruzamento. Um trecho longo compartilhado pode indicar duplicação. |
| A linha está certa, mas a região invade a vizinha | Em 2D, ajuste **Direction guidance for object boundaries**. | A fronteira deve acompanhar o sinal. Esse ajuste preserva a trajetória e a largura estimada na máscara. |
| Há muitos pontos ou trechos curtos | Para manchas isoladas em 2D, aumente a área mínima. Para trajetórias curtas, aumente o comprimento mínimo. | Confira se os ramos curtos de interesse continuam presentes. |

### Controles avançados

| Controle e padrão | Como decidir |
|---|---|
| **Maximum crossing deflection** · 35° em 2D e 3D | Reduza se a linha troca de fibra num cruzamento. Aumente se ela abandona uma curva visível. Reveja outro cruzamento após o ajuste. |
| **Number of enhancement scales** · 4 | Mais escalas amostram melhor as larguras intermediárias e aumentam o tempo. Com 1, só a largura mínima define a escala. |
| **Closing radius** · 1 px | Aumentar preenche pequenas lacunas e pode unir vizinhas. Diminuir preserva separações. |
| **Minimum segmented area** · 10 px² | Elimina componentes pequenos antes do traçado. Um ramo curto ligado a uma rede grande pertence à rede nessa etapa. |
| **Minimum points for branch direction** · 5 | Mais pontos suavizam irregularidades. Menos pontos acompanham melhor curvas fechadas e também o ruído. A largura local influencia a janela. |
| **Direction guidance for object boundaries** · 1 | Aumentar favorece a expansão perpendicular à trajetória. Diminuir dá mais peso à distância e à intensidade. Zero desativa a contribuição da direção. |
| **Lower threshold bound** e **Upper threshold bound** · 0 e 1 | Elevar o piso impede limiares automáticos muito baixos. Reduzir o teto limita os muito altos. Só há efeito se o valor ficar fora desses limites. |
| **Neighbor search radius** · 30 px | Aumentar inclui mais centroides e reduz o número de fibras isoladas. O raio só afeta as medidas de vizinhança. |

Com exceção do ângulo de desvio, os controles dessa tabela são do fluxo 2D.

## 6. Escolha a medida para sua pergunta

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

## 7. Interprete a orientação e o alinhamento

Imagine duas populações do mesmo tamanho. Uma é horizontal e a outra é vertical. O alinhamento global pode ficar próximo de zero, embora cada população seja bem organizada. Antes de concluir que houve perda de organização, examine a distribuição dos ângulos.

**Fibras individuais em 2D.** `Fiber_Orientation` descreve o eixo principal da trajetória. A horizontal corresponde a 0°, a vertical a 90° e o eixo Y cresce para baixo. Como uma fibra não tem uma ponta inicial biológica definida, 0° e 180° representam o mesmo eixo. `FiberSummary_AlignmentCoefficient` dá o mesmo peso a cada orientação válida. O valor se aproxima de 1 quando os eixos concordam. Se as direções se anularem, a média axial e `FiberSummary_OrientationSD` ficam indefinidas.

**Imagem em 2D.** A transformada rápida de Fourier (FFT) estima a orientação a partir da distribuição de potência do sinal original. A linha vermelha do gráfico marca a média axial ponderada. A barra mais alta pode estar em outro ângulo. Nos três testes da seção 2, `FiberFFT_Orientation` foi 58,05° e `FiberFFT_Alignment` foi 0,530. A segmentação mudou, mas a imagem analisada pela FFT permaneceu a mesma.

A FFT começa desligada em um módulo novo e está ligada nos exemplos 2D. A faixa inicial é 0,02 a 0,45 ciclos por pixel. Aumentar **FFT minimum frequency** reduz a contribuição de variações largas de fundo. Reduzir **FFT maximum frequency** exclui detalhes finos e parte do ruído. Em **Within objects**, as medidas por região são exportadas separadamente. `FiberFFTReport` e `FiberFFTDistribution` continuam mostrando o campo inteiro. Bordas de máscaras podem influenciar a orientação.

**Trajetórias em 3D.** `Fiber3D_Azimuth_deg` indica a direção do eixo projetado em XY. `Fiber3D_Inclination_deg` mede a inclinação com sinal em relação a esse plano. Uma fibra paralela a Z tem inclinação de 90° e azimute indefinido. Uma única direção resume a trajetória inteira, mesmo quando ela faz uma curva. Evite calcular a média aritmética dos azimutes.

## 8. Entenda o processamento e registre a análise

### Como a imagem vira uma medida

1. **Selecionar o sinal.** O módulo considera a máscara válida e exclui valores não finitos. Em **Within objects**, processa cada região separadamente. Conserva o sinal de entrada para medir intensidade.
2. **Realçar e segmentar.** O filtro de Sato destaca estruturas alongadas nas larguras escolhidas. O limiar define a máscara. Em 2D, o fechamento e o filtro de área podem modificar a conexão entre os ramos. Uma máscara fornecida pelo usuário substitui a limiarização.
3. **Traçar os caminhos.** Em 2D, máximos de distância ao fundo fornecem pontos de partida. As trajetórias avançam nas duas direções, seguindo o interior da máscara. Em 3D, o módulo extrai linhas centrais, organiza os ramos em um grafo e avalia a continuidade usando o espaçamento físico entre voxels.
4. **Resolver encontros.** A direção local ajuda a escolher a continuação em um cruzamento. Em 2D, trajetórias que repetem um trecho longo podem ser divididas para atribuir esse trecho a uma única fibra. No modo Ridge, o perfil de intensidade ajuda a distinguir duas cristas próximas. Sinal saturado ou ausente pode deixar a identidade indeterminada.
5. **Dividir e medir.** Depois de filtrar por comprimento, as linhas aceitas orientam a divisão da máscara. A distância e as mudanças de intensidade influenciam a fronteira. Em 2D, a direção local também contribui. Um ramo curto rejeitado pode deixar pixels atribuídos à região vizinha se ambos estiverem conectados.

### Dois casos para conferir na imagem original

**Por que uma fibra fraca aparece e outra, igualmente fraca, fica de fora?** Na histerese direcional em 2D, o limiar mais alto identifica possíveis pontos de partida. O mais baixo permite continuar o traçado pelo sinal fraco quando a direção é compatível. Um trecho ligado a uma fibra brilhante pode entrar na máscara enquanto uma fibra isolada com o mesmo brilho fica de fora. Confira as duas situações se o tratamento alterar a intensidade da marcação.

**Como dividir duas fibras curvas que se tocam?** Imagine uma fibra em U. Seu centro geométrico pode cair no espaço vazio entre os braços. Por isso, o módulo usa as linhas centrais inteiras para dividir a região. Se duas linhas parecem seguir juntas, examine a intensidade de lado a lado em vários pontos. Um vale persistente entre dois picos favorece a interpretação de duas fibras. Se o sinal saturar, talvez não seja possível distingui-las.

### Antes de analisar o lote

Repita a inspeção em campos representativos de cada grupo, incluindo os de menor sinal. Salve o pipeline `.cppipe`, a calibração, o canal, o pré-processamento e exemplos das sobreposições. Registre os casos ambíguos. Mantenha os critérios de análise comparáveis entre os grupos.

Se o grupo tratado parecer ter fibras mais curtas, volte às regiões de sinal fraco. Se uma trajetória termina onde a intensidade cai e outra começa logo adiante, a fragmentação ainda pode explicar o resultado. Verifique essas interrupções antes de atribuir o encurtamento ao tratamento.

### Como citar os modos de histerese

Ao descrever a análise, informe **IdentifyFibers 1.0**, a dimensão da imagem e o nome exato da opção. Os nomes abaixo identificam combinações de etapas específicas deste plugin.

O plugin aplica o critério de **Otsu (1979)** às respostas positivas do filtro de Sato. Quando há respostas abaixo do primeiro corte, aplica Otsu novamente a esse subconjunto para obter o limiar inferior. **Canny (1986)** descreveu o uso de dois limiares para acompanhar bordas. **Steger (1998, seção 3.1)** descreveu como ligar pontos de uma linha considerando a direção local. Esses trabalhos são antecedentes metodológicos. As regras de seleção e ligação das fibras são próprias do IdentifyFibers.

- **Directional hysteresis** em 2D aceita trechos fracos conectados a um sinal forte por passos compatíveis com a direção local da fibra.
- **Ridge hysteresis** em 2D também examina o perfil de intensidade da imagem de entrada. Se há um vale entre duas cristas, o módulo restringe o crescimento da máscara para evitar que esse vale seja preenchido.
- **Sato + hysteresis** em 3D usa os 26 vizinhos de cada voxel para propagar a máscara, sem exigir alinhamento local nessa etapa. **Sato + ridge hysteresis** também avalia o contraste local e o espaçamento físico ao procurar trechos fracos ou cristas vizinhas.

### Referências

O IdentifyFibers 1.0 é uma implementação independente em Python que combina o realce de Sato com o rastreamento inspirado no FIRE (*Fiber Extraction*). O método original fundamenta a estratégia de rastreamento. A equivalência numérica com o CT-FIRE não foi estabelecida.

- Stein AM, Vader DA, Jawerth LM, Weitz DA, Sander LM (2008). [An algorithm for extracting the network geometry of three-dimensional collagen gels](https://doi.org/10.1111/j.1365-2818.2008.02141.x). *Journal of Microscopy*, 232, 463–475.
- Sato Y et al. (1998). [Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images](https://doi.org/10.1016/S1361-8415%2898%2980009-1). *Medical Image Analysis*, 2, 143–168.
- Otsu N (1979). [A Threshold Selection Method from Gray-Level Histograms](https://doi.org/10.1109/TSMC.1979.4310076). *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62–66.
- Canny J (1986). [A Computational Approach to Edge Detection](https://doi.org/10.1109/TPAMI.1986.4767851). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 8(6), 679–698.
- Steger C (1998). [An Unbiased Detector of Curvilinear Structures](https://doi.org/10.1109/34.659930). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 20(2), 113–125.

[Validação e limites](../VALIDATION.md#resultados-e-limites) · [Créditos](../NOTICE.txt) · [Licença do FIRE](../LICENSE_FIRE.txt)

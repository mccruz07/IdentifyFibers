# Como a escolha da largura afeta a identificação de fibras

**IdentifyFibers 2.0.0rc1 · CellProfiler 4.2.8 · 29 de dezembro de 2026**

[Comparação interativa](docs/assets/Compare.html) · No pacote completo, consulte `docs/manual.pt-BR.md` e `examples/QuickStart/README.md`.

## A pergunta que motivou a pré-análise

Uma mesma fibra pode ocupar poucos pixels em um campo e formar uma faixa larga em outro. Além da estrutura da amostra, influem nessa diferença a resolução óptica, a marcação, a dimensão do pixel e a proximidade de outras fibras. Quando a escala de detecção é pequena, detalhes de uma estrutura espessa podem gerar trajetórias separadas. Uma escala ampla pode reunir fibras vizinhas. Em ambos os casos, a contagem muda mesmo quando analisamos exatamente a mesma amostra.

Perguntamos se seria possível usar o perfil transversal do sinal para sugerir as escalas de detecção antes de traçar as fibras. Avaliamos separadamente a capacidade de medir a largura aparente, a concordância das trajetórias com as anotações e a reprodução da análise por outro usuário. Cada uma dessas perguntas exige um controle diferente.

**Decisão de uso.** Para explorar um campo novo, sugerimos iniciar com **Estimate per image**. Para comparar grupos, inspecione amostras de cada grupo e avalie uma faixa comum antes de definir o protocolo. Se a própria espessura for o desfecho, a adaptação da faixa a cada imagem pode mudar a população de fibras que entra na análise.

## Como funciona

Em imagens em tons de cinza, amostramos perfis de intensidade que atravessam estruturas alongadas. Estimamos a distância entre os dois pontos em que o sinal atinge metade do contraste entre o fundo local e o pico. Essa é a largura à meia altura (*full width at half maximum*, FWHM). Ela inclui o efeito do microscópio. Uma fibra pode contribuir com vários perfis e duas fibras sem separação óptica podem formar um único pico.

Em 2D, verificamos a continuidade em seções vizinhas, corrigimos a orientação da medida e identificamos perfis com dois picos. Os quartis dos perfis aceitos orientam a faixa. No Ridge, conservamos a escala fina e derivamos o limite superior a partir do quartil superior e da resposta do filtro a uma crista gaussiana. Em Coherence e Oriented tracks, preservamos a mediana como média geométrica dos limites, respeitando a amostragem mínima. O número de escalas em 2D é ajustado quando o detector o utiliza. Os algoritmos e seus limites estão em `active_plugins/identifyfibers_engine/preanalysis.py` no pacote completo.

Em 3D, consideramos os passos físicos Z, Y e X e a direção espacial do sinal. Medimos um perfil lateral perpendicular à projeção da trajetória. Para uma orientação aproximadamente axial com pixels laterais quadrados, utilizamos a média geométrica de dois perfis resolvidos. Quando a metade central da distribuição intercepta a faixa de 0,5 a 2 µm, ampliamos os limites necessários para incluir os quartis. Quando está fora dessa faixa, recentralizamos o intervalo na largura observada, respeitando o passo lateral. Essa regra foi revista durante os testes com imagens neuronais.

Exigimos pelo menos três perfis aceitos. Em 2D, se os perfis rejeitados por duplo pico forem tão numerosos quanto os aceitos ou mais numerosos, a proposta também fica sem suporte. Nessas situações, a configuração retorna a 1–8 px e quatro escalas em 2D ou 0,5–2 µm em 3D. O módulo registra `FiberSetup_Fallback`. Um volume fisicamente incompatível com a faixa de reserva pode exigir a definição explícita dos limites. Máscaras binárias e mapas externos de segmentação dispensam a pré-análise.

O módulo **EstimateFiberWidths** permite inspecionar os locais amostrados e os quartis sem executar o traçado. **IdentifyFibers** também estima as larguras diretamente. O pesquisador define o canal, a calibração, o detector e o menor comprimento de interesse. Em cada campo, o método de limiarização selecionado continua a determinar os cortes de intensidade. A pré-análise usa o sinal disponível no pipeline, sem treinamento e sem consultar as anotações.

## Em quais imagens a estimativa foi útil?

### Microtúbulos identificados individualmente

Em 66 campos de microscopia de reflexão por interferência (IRM), com 1.572 máscaras individuais, pareamos cada previsão com no máximo uma máscara, maximizando a soma dos coeficientes de Dice dos pares. Dividimos essa soma pela média das contagens de previsões e referências. O índice individual diminui quando sobram previsões ou referências sem par. Para o Dice da união, agrupamos os pixels de todas as instâncias antes do cálculo. Cada campo teve o mesmo peso.

**Tabela 1.** Resultados em IRM com larguras fixas de 1–8 px ou estimadas por imagem. O comprimento mínimo foi de 15 px. A última coluna conta os campos com aumento, redução ou empate no Dice individual.

| Detector | Objetos, fixa → estimada | Dice individual | Dice da união | Aumento / redução / empate |
|---|---:|---:|---:|---:|
| Ridge hysteresis | 8.593 → 6.041 | 0,1910 → 0,2368 | 0,3191 → 0,3628 | 57 / 3 / 6 |
| Coherence hysteresis | 1.715 → 1.785 | 0,5479 → 0,5487 | 0,6354 → 0,6378 | 33 / 28 / 5 |
| Oriented tracks | 1.763 → 1.721 | 0,5661 → 0,5712 | 0,6585 → 0,6571 | 31 / 30 / 5 |

A pré-análise encontrou suporte em 61 campos. Em Ridge, o número de objetos sem interseção com as referências caiu de 6.705 para 4.210. Entretanto, as referências sem cobertura aumentaram de 107 para 114. Com Oriented tracks, o Dice individual médio aumentou, enquanto o Dice da união diminuiu. A distinção importa quando o objetivo passa da área marcada para a identidade de uma fibra.

### Uma imagem pode determinar a faixa de todo o lote?

Usamos cada um dos 61 campos com estimativa aceita como referência para os outros 65. Em três detectores, obtivemos 11.895 combinações ordenadas. Reaproveitamos as saídas quando a mesma imagem recebeu configurações numéricas idênticas, totalizando 8.259 extrações. A referência foi excluída do seu próprio conjunto de avaliação. Essas combinações reutilizam os mesmos campos.

**Tabela 2.** Variação da média do Dice individual entre as 61 referências. Em cada comparação utilizamos os mesmos 65 destinos para os dois métodos.

| Detector | Menor e maior média | Referência superou 1–8 px | Referência superou a estimativa por imagem |
|---|---:|---:|---:|
| Ridge | 0,1929 a 0,2864 | 60/61 | 33/61 |
| Coherence | 0,5018 a 0,5577 | 35/61 | 32/61 |
| Oriented tracks | 0,5595 a 0,5762 | 55/61 | 18/61 |

Para reproduzir uma escolha possível sem consultar anotações, ordenamos os campos pela mediana da FWHM. Os cartões do guia localizam as imagens 40, 22 e 45, representando a menor mediana, a central e a maior. Retiramos essas três imagens e aplicamos cada faixa aos mesmos 63 campos, que reuniam 1.537 máscaras.

**Tabela 3.** Dice individual médio nos 63 campos comuns.

| Detector | Fixa original | Por imagem | Imagem 40 | Imagem 22 | Imagem 45 |
|---|---:|---:|---:|---:|---:|
| Ridge | 0,1958 | 0,2417 | 0,2893 | 0,2575 | 0,1958 |
| Coherence | 0,5541 | 0,5572 | 0,5154 | 0,5609 | 0,5194 |
| Oriented tracks | 0,5653 | 0,5702 | 0,5619 | 0,5694 | 0,5689 |

Em Ridge, as três referências levaram a 4.186, 5.181 e 8.196 objetos. A faixa mais estreita favoreceu o Dice de Ridge e reduziu o de Coherence. O [visor interativo](docs/assets/Compare.html) mostra o que acontece em um dos campos. Use as três referências para inspecionar a sensibilidade do método. Escolher a melhor delas pelas próprias anotações que servem à avaliação superestimaria a capacidade de generalização.

### Colágeno e efeito do recorte

A anotação em 12.641 recortes de pele por geração de segundo harmônico (SHG) delimita áreas de sinal. Em 2.801 recortes de 64 × 64 px (22,2%) encontramos perfis suficientes. Nos demais, as saídas coincidiram com a configuração fixa. Com Ridge, o Dice calculado sobre a soma das áreas caiu de 0,4142 para 0,3983. Nos 2.728 recortes em que a estimativa efetivamente mudou a configuração, a precisão aumentou de 0,8656 para 0,8826 e a sensibilidade caiu de 0,3042 para 0,2431.

Para avaliar o efeito da redução do campo de visão, recortamos três imagens de colágeno da UW–LOCI e os 66 campos de IRM em blocos sem sobreposição. Comparamos a faixa fixa, a estimativa no recorte e a faixa do respectivo campo inteiro. Reunimos os resultados na grade original, conservando identificadores distintos nas bordas. Mantivemos a resolução e as anotações originais. O recorte também altera o contexto do filtro, os limiares locais de cada execução e a extensão disponível para o traçado.

**Tabela 4.** Concordância após o recorte. Para o colágeno usamos a média harmônica da precisão e da sensibilidade dos eixos (F1), com tolerância de 2 px. Para IRM usamos o Dice individual. As duas medidas respondem a perguntas distintas.

| Material e detector | Campo | Com suporte | Fixa | Estimada local | Estimada no campo inteiro |
|---|---|---:|---:|---:|---:|
| Colágeno, Ridge | Inteiro | 3/3 | 0,7598 | 0,7509 | 0,7509 |
| Colágeno, Ridge | 128 × 128 | 24/24 | 0,7354 | 0,7515 | 0,7502 |
| Colágeno, Ridge | 64 × 64 | 54/96 | 0,7041 | 0,6749 | 0,6644 |
| IRM, Oriented tracks | Inteiro | 61/66 | 0,5661 | 0,5712 | 0,5712 |
| IRM, Oriented tracks | 128 × 128 | 417/1.056 | 0,4978 | 0,4950 | 0,4987 |
| IRM, Oriented tracks | 64 × 64 | 554/4.224 | 0,4384 | 0,4344 | 0,4407 |

Mesmo com a faixa do campo inteiro, o recorte de 64 × 64 px reduziu a concordância nos dois exemplos. Nos microtúbulos, a transferência ajudou mais o Ridge, cujo Dice passou de 0,1760 com ajuste local para 0,2069 com o ajuste do campo inteiro. É recomendável manter o entorno ao traçar fibras que atravessam uma região de interesse. Os campos da UW–LOCI são distintos dos recortes de pele. O experimento não isola a causa da perda observada em SHG.

### Outros conjuntos 2D

No conjunto da córnea, com 207 campos de 43 participantes, o Dice médio de área passou de 0,3631 para 0,3963 com Ridge e de 0,5924 para 0,5829 com Oriented tracks. Nos dez campos de actina, o Dice médio de Ridge passou de 0,2922 para 0,2934. A área prevista continuou cerca de quatro vezes maior que a anotada. Nas 20 imagens da retina, o Dice agregado de Ridge passou de 0,5991 para 0,5989. Nas 109 imagens de criomicroscopia eletrônica, só 16 forneceram estimativas aceitas. Nesse último protocolo, a faixa histórica baseada na dimensão nominal da estrutura superou a automática, embora ambas apresentassem baixa concordância com as curvas de referência.

Os sete conjuntos 2D totalizaram 13.056 campos ou recortes, com 26.689 comparações pareadas entre faixas fixas e estimadas. Os detectores e protocolos reaproveitam imagens. O conjunto de pele representa a maior parte dos recortes. Os escores de área, eixos e instâncias foram mantidos separados.

## O que muda nos volumes?

### Trajetórias neuronais e géis de colágeno

Em nove pilhas de projeções olfativas de drosófila e 16 blocos de axônios neocorticais de camundongo do DIADEM, avaliamos 1.375 ramos anotados. A cobertura mede a fração do comprimento anotado a até 1 µm de qualquer trajetória prevista. Para avaliar continuidade, consideramos em cada ramo o maior intervalo ininterrupto coberto por um mesmo identificador. Somamos as extensões e dividimos pelo comprimento de referência. As anotações são parciais, de modo que uma trajetória distante da árvore marcada pode representar uma estrutura sem anotação.

**Tabela 5.** Cobertura e continuidade de ramos em 25 entradas. A faixa fixa foi de 0,5 a 2 µm.

| Detector | Cobertura fixa → estimada | Continuidade fixa → estimada |
|---|---:|---:|
| Sato + ridge hysteresis | 57,853% → 57,836% | 21,730% → 21,726% |
| Sato + continuity | 58,96% → 58,95% | 22,061% → 22,066% |

Os 1.130 perfis aceitos deram suporte à estimativa em todos os campos. Em 23, as larguras ficaram dentro do intervalo padrão e a configuração permaneceu igual. Nos dois campos em que o limite superior aumentou, a continuidade de Ridge subiu em um e diminuiu no outro. Esses dados participaram do desenvolvimento da regra. **Não observamos ganho geral na identificação de trajetórias 3D.**

Nas três séries de fibras trepadeiras do cerebelo, a distância entre planos estava disponível em unidades relativas. Dos 80 blocos, 24 forneceram perfis suficientes e 20 deles continham trechos anotados de comprimento positivo. A cobertura e a continuidade diminuíram nas três séries à tolerância de 8,8 unidades laterais. A cobertura parcial da árvore, o contexto limitado nas bordas e a ausência de calibração absoluta restringem essa comparação. Em dez recortes de criotomografia eletrônica, nove foram rejeitados por incompatibilidade entre o tamanho físico do campo e a faixa de reserva. No outro, os dois modos terminaram sem trajetos. No exemplo ViterBrain a estimativa conservou a faixa do controle.

### Por que registrar a importação e a faixa utilizada?

Em 118 entradas 3D, repetimos a pré-análise refletindo cada eixo, trocando X e Y com seus respectivos passos e reduzindo a intensidade à metade. Nas 590 comparações, a condição de suporte foi mantida. Em um gel de colágeno sem anotação, a mediana variou até 0,48%. Pequenas diferenças na faixa podem afetar a máscara quando o sinal está próximo do limiar.

Para avaliar o efeito da conversão de intensidade, comparamos o motor com a entrada original em inteiros de oito bits e com a matriz em ponto flutuante fornecida pelo CellProfiler. No gel de colágeno a 37 °C, encontramos 69 perfis na primeira leitura e 64 na segunda. A faixa estimada passou de 0,115594–0,462375 µm para 0,120077–0,480309 µm. Aplicamos cada faixa às duas matrizes. Com a primeira, ambas produziram os mesmos 50 trajetos. Com a segunda, ambas produziram os mesmos 58. Neste exemplo, a troca da faixa explica a diferença na contagem. A ausência de anotação individual impede determinar qual contagem representa melhor a amostra.

Nos dois arquivos TIFF de gel, executados pelos próprios leitores do CellProfiler, o resultado por imagem foi de 26 trajetos a 23 °C e 58 a 37 °C. Com a referência de 23 °C obtivemos 26 e 61. Com a de 37 °C, 29 e 58. Usar a imagem de referência em cada ciclo ou salvar previamente os limites produziu tabelas de objetos idênticas para a mesma faixa. Estes são controles técnicos com dois arquivos. Não permitem concluir que a temperatura tenha alterado uma propriedade do colágeno.

## O que conseguimos medir em condições conhecidas?

Em 384 imagens simuladas com oito larguras, 12 orientações e quatro relações entre o pico e o ruído, a estimativa 2D encontrou suporte em todos os casos. O erro relativo absoluto mediano foi de 14,0% para uma largura verdadeira de 1,5 px e de 2,3% para 3 px. A disponibilidade de perfis não compensa uma amostragem insuficiente.

Em quatro grades 3D com orientações variadas, 87 de 96 tubos simulados permitiram estimar a largura. Entre esses 87, o erro relativo absoluto mediano foi de 0,88%. Nenhuma das 96 manchas nem das 96 lâminas simuladas sustentou a estimativa. Esse é um teste da pré-análise. Uma imagem sem suporte ainda pode gerar objetos quando se utiliza a configuração de reserva.

Atribuímos aos mesmos 31 volumes sintéticos três calibrações, multiplicando todos os passos espaciais e o comprimento mínimo por 0,25, 1 ou 4. Não interpolamos os dados. A faixa fixa de 0,5–2 µm produziu a contagem de referência em 66 das 93 condições. A faixa estimada produziu a contagem de referência em 89. Na escala original, os dois modos acertaram as 31 contagens. O ganho simulado ocorreu nas mudanças de escala e não se reproduziu como melhora da continuidade no conjunto neuronal.

## Tempo e reprodução do trabalho

Medimos três repetições com o módulo em um espaço de trabalho do CellProfiler 4.2.8 no Linux, Python 3.8.18, com a transformada de Fourier desligada, sem exibição ou escrita em disco. Alternamos a ordem dos modos automático e fixo. Aplicamos no modo fixo exatamente a faixa indicada pela pré-análise. Comparamos os rótulos e os comprimentos por objeto e obtivemos igualdade nas três cargas. A prévia foi cronometrada em separado. O tempo automático já inclui a pré-análise.

**Tabela 6.** Mediana do tempo do módulo, em segundos. Os mosaicos medem carga computacional e repetem o mesmo sinal.

| Entrada | Somente prévia | Extração automática | Extração com faixa fixada | Objetos |
|---|---:|---:|---:|---:|
| Campo de colágeno, 512 × 512 | 0,056 | 0,570 | 0,469 | 220 |
| Mosaico 4 × 4, 2.048 × 2.048 | 0,598 | 7,883 | 7,243 | 3.642 |
| Volume sintético, 23 × 336 × 336 | 0,368 | 2,661 | 2,206 | 18 |

Testamos o aplicativo pela linha de comando em dois ambientes Linux. Em cada um, os 23 controles anteriores reproduziram os resultados arquivados da versão 1.0.1. Os oito novos pipelines testaram a prévia, o ajuste por imagem, a faixa fixada e a referência em 2D e 3D. A execução com Python 3.8.18 bloqueou a importação de `skimage.graph` para reproduzir uma restrição do pacote para Mac. Essa simulação não testa os executáveis nativos de macOS e Windows.

Em cada ambiente executamos ainda 393 ciclos de IRM, correspondentes a 66 campos com estimativa por imagem e 65 que receberam a faixa do primeiro campo, em três detectores. As exportações de objetos e os esqueletos coincidiram. Em Python 3.8 conferimos o comprimento da linha central, a distância entre pontas e a intensidade integrada em 19.268 objetos contra o motor.

Em uma segunda verificação, acionamos o evento **Fix last estimate** no ambiente de teste sem janela e salvamos o pipeline. Comparamos o processamento de 63 destinos, três referências e três detectores com o fornecimento da referência em cada ciclo. Nos 567 pares por ambiente, as tabelas de objetos e os esqueletos coincidiram. Esses testes verificam a persistência dos parâmetros e a execução em lote. A experiência de clicar e editar o módulo na interface gráfica ainda precisa ser conferida nas instalações de mesa.

## Conclusão e próximos controles

A pré-análise reduz o trabalho de escolher uma escala inicial. A inspeção dos perfis permite reconhecer onde essa escala foi estimada e quando se usou uma alternativa. Um perfil bem medido pode, entretanto, representar várias fibras próximas. A identificação individual exige que a trajetória e a região sejam comparadas com a imagem de origem, sobretudo em cruzamentos, extremidades de baixo contraste e feixes paralelos.

Antes de usar a versão para comparar tratamentos, sugerimos escolher campos piloto de todos os grupos, verificar as trajetórias com o mesmo procedimento de importação, definir a faixa e o comprimento mínimo e guardar o pipeline junto com `Image.csv`. Para testar generalização, será necessário reservar aquisições independentes, obtidas em condições conhecidas, e anotar trajetórias individuais incluindo regiões de sobreposição. Até esse controle, esta distribuição permanece uma candidata para testes.

Os três manuais apresentam o método e as referências. O suplemento de validação contém as tabelas citadas, os programas, as fontes em `real2d/FONTES.md` e `real3d/REPRODUZIR.md` e os controles de execução. As orientações de instalação e as limitações de plataforma constam de `VALIDATION.md`.

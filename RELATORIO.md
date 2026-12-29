# IdentifyFibers 1.0.1rc12 · Quando dois eixos passam pelo mesmo pixel

28 de dezembro de 2026 · Estudo de desenvolvimento · CellProfiler 4.2.8 · Revisão 18 dos parâmetros

**Oriented tracks** é uma opção em **Threshold method** para imagens 2D com filamentos claros. O resultado mais consistente desta rodada foi a delimitação dos nervos da córnea. Nos microtúbulos, o ganho médio na identificação individual foi menor e variou entre campos. Para imagens densas de colágeno, os dados favorecem os modos anteriores. Mantivemos **Ridge hysteresis** como padrão.

> **Proveniência dos resultados.** O texto abaixo registra os ensaios da RC12. A versão 1.0.1 preserva os cálculos. Os testes repetidos na versão de referência estão descritos em [VALIDATION.md](VALIDATION.md#português). Os tempos são da avaliação anterior e dependem do equipamento.

## Pergunta e desenho

Na imagem de um cruzamento, um pixel pode conter informação sobre dois trajetos. Quando o detector guarda apenas a intensidade mais alta, parte dessa informação direcional se perde antes da decisão sobre a identidade. Investigamos se manter várias direções candidatas na mesma posição ajudaria a conservar cada trajetória. O ensaio principal usou 66 campos de microscopia de reflexão por interferência (IRM), com 1.572 máscaras individuais de microtúbulos reconstituídos. A avaliação complementar incluiu referências de área, eixos, ramos ou pontos, conforme a aquisição.

Durante o desenvolvimento usamos os campos 000 a 021 para explorar a normalização do sinal, a escala angular, a exigência de contraste, os critérios de ligação e os contornos. Os campos 022 a 065 ficaram reservados para comparar o algoritmo congelado com os modos existentes. O projeto já havia estudado os 66 campos em versões anteriores. Essa separação reduz o ajuste ao painel desta rodada, mas ainda precisamos de uma aquisição independente para avaliar generalização. O conjunto de córnea foi analisado após o congelamento. A comparação adicional de quatro métodos na córnea foi exploratória.

## Como funciona a nova opção

O canal de entrada é normalizado no domínio válido de cada objeto pai. O detector trabalha com a raiz quadrada desse sinal. A largura nominal em pixels, W, é a média geométrica dos limites de largura, com piso de um pixel em cada limite. A largura à meia altura do filtro transversal é W. O desvio padrão longitudinal é o maior entre W e o comprimento mínimo em pixels dividido por √12, o desvio padrão de uma haste uniforme com esse comprimento.

Calculamos médias gaussianas alongadas em uma grade de orientações axiais. A resposta de fundo é isotrópica. O espaçamento angular é definido pelos desvios transversal e longitudinal, com no mínimo oito direções. O processamento em blocos inclui quatro desvios padrão de margem e um pixel para procurar máximos. Todos os blocos usam os mesmos limiares e um único grafo. A imagem de realce exibe o máximo sobre as orientações. O rastreamento retém também os demais máximos angulares locais. Esta opção usa os filtros direcionais no lugar do realce de Sato e do rastreamento padrão inspirado no FIRE.

No mapa dos máximos normalizado, estimamos uma escala robusta a partir do desvio absoluto mediano e combinamos o corte universal com duas divisões de Otsu. O limiar de semente é o maior entre o primeiro corte de Otsu e a mediana acrescida da escala robusta multiplicada por √(2 ln N), sendo N o número de pixels válidos. Para o limiar inferior, usamos o maior entre a metade deste último valor e o corte de Otsu na classe inferior. Aplicamos o fator de correção e os limites do usuário. A correlação espacial do sinal impede interpretar esse procedimento como teste de significância.

Após a interpolação parabólica de posição e direção, candidatos vizinhos formam trechos quando a preferência é recíproca. Avaliamos as pontas que se enfrentam usando a deflexão, a distância e o desvio transversal. Dentro de cada grupo de competição, buscamos a combinação de ligações com maior soma de pesos. Cada ponta participa de no máximo uma ligação. Em empates exatos mantemos as ligações comuns às soluções ótimas. Grupos de mais de 16 pontas conservam os trechos encontrados e ficam sem ligações adicionais para limitar o custo da busca combinatória. O motor informa esse evento em `FiberEvidence_CrowdedGroups`. O programa sinaliza configurações que exigiriam mais de 128 direções ou desvio longitudinal acima de 128 px.

Antes de medir o comprimento, verificamos as pontas e os intervalos sem contraste local. Quando o fundo isotrópico aumenta perto de um cruzamento brilhante, comparamos o eixo com duas faixas laterais antes de interromper a trajetória fraca. Quando a fibra adjacente ocupa uma dessas faixas, procuramos uma depressão seguida de recuperação no perfil transversal mediano. Uma faixa sem dois picos resolvidos pode permanecer como um único objeto. A medição de intensidade continua a usar o canal de entrada. Cada pixel rotulado tem um único proprietário. Os eixos podem coincidir, e `Fiber_SharedCenterPixels` conta quantos pixels distintos do eixo de cada objeto também pertencem a outro eixo aceito.

As constantes do método definem a geometria de amostragem, a comparação de contraste e limites computacionais. Nenhuma anotação entra no detector e nenhuma constante corrige as medidas finais para aproximá-las da referência. Existem escolhas de modelagem e parâmetros ajustáveis. A cobertura geométrica depende da máscara que o próprio modo propõe e pode aumentar mesmo com perdas de sinal.

## A identidade melhorou nos microtúbulos?

Pareamos máscaras de referência e regiões previstas maximizando a soma dos escores de Dice em uma atribuição um a um. O Dice de cada par é duas vezes a interseção dividida pela soma das áreas. O escore individual do campo é duas vezes a soma dos escores pareados dividida pela soma das quantidades de referências e de objetos. Um item sem par contribui com zero. O Dice da união compara a área total ocupada e ignora identidade. Demos o mesmo peso a cada campo.

| Campos | Método | Dice individual | Dice da união | Objetos | Referências sem interseção | Objetos sem interseção |
|---|---|---:|---:|---:|---:|---:|
| Desenvolvimento, 22 | Coherence | 0,5685 | 0,6699 | 722 | 135 | 70 |
| Desenvolvimento, 22 | Oriented tracks | 0,6036 | 0,6924 | 752 | 113 | 83 |
| Reserva, 44 | Coherence | 0,5375 | 0,6181 | 993 | 126 | 287 |
| Reserva, 44 | Oriented tracks | 0,5474 | 0,6415 | 1.011 | 102 | 250 |
| Todos, 66 | Coherence | 0,5479 | 0,6354 | 1.715 | 261 | 357 |
| Todos, 66 | Oriented tracks | 0,5661 | 0,6585 | 1.763 | 215 | 333 |
| Todos, 66 | Ridge | 0,1910 | 0,3191 | 8.593 | 107 | 6.705 |

Nos 44 campos reservados, o Dice individual aumentou em 22 e diminuiu em 22. A diferença média foi de +0,0098 e a mediana foi de aproximadamente +0,0003. Os campos IRM 044 e 037 exemplificam o maior ganho e a maior perda, respectivamente. Na reserva, a área coberta sobre pixels exclusivos de uma anotação caiu de 133.951 para 110.970 pixels. Entre esses pixels cobertos, a fração fora da referência dominante de cada objeto caiu de 1,72% para 0,60%. A fração fora do rótulo dominante de cada anotação caiu de 3,85% para 3,58%. A maior concentração dos rótulos acompanhou uma cobertura mais restrita. Os dados justificam examinar as pontas e a largura mesmo quando o Dice aumenta.

## Os resultados se mantêm em outras amostras?

Nos 207 campos de nervos da córnea do conjunto Duke, comparamos a área prevista com a primeira máscara de referência. O novo modo melhorou o Dice em 206 campos frente ao Ridge e em 203 frente ao Coherence. Ao agrupar os campos pelo identificador de participante do conjunto e dar o mesmo peso aos 43 grupos, a direção da diferença foi favorável ao novo método em todos os grupos frente aos três comparadores.

| Método | Precisão por pixel | Sensibilidade por pixel | Dice por campo | Dice por participante | clDice por campo |
|---|---:|---:|---:|---:|---:|
| Ridge | 0,2455 | 0,8052 | 0,3631 | 0,3479 | 0,4019 |
| Coherence | 0,4199 | 0,6569 | 0,4985 | 0,4892 | 0,6438 |
| Ridge + transverse support | 0,4170 | 0,6456 | 0,4858 | 0,4696 | 0,5009 |
| Oriented tracks | 0,5211 | 0,7048 | 0,5924 | 0,5824 | 0,6893 |

A precisão mede a fração da previsão que recai na referência. A sensibilidade mede a fração da referência recuperada. O clDice avalia a concordância entre eixos e máscaras. Frente ao Ridge, a melhora do Dice ocorreu junto com menor sensibilidade e menor cobertura do esqueleto de referência, de 0,770 para 0,652. Nos 43 campos com segunda leitura, o novo método obteve Dice médio de 0,611 e 0,624 contra cada leitura. Essas referências de área permitem avaliar a segmentação. A identidade de cada axônio e o comprimento biológico ainda requerem anotações específicas.

| Material | Comparação | Interpretação |
|---|---|---|
| Colágeno UW–LOCI, três campos | No campo com 320 polilinhas, o F1 pareado a 2 px foi de 0,546 com Ridge, 0,593 com suporte transversal e 0,478 com Oriented tracks. A fração de trechos paralelos com ambos os rótulos pareados foi de 36,3%, 53,3% e 32,2%. | Preferir suporte transversal neste exemplo. Verificamos também o quadrante com duas leituras. |
| Actina, dez campos | Dice médio de área de 0,292 com Ridge e 0,246 com Oriented tracks. F1 do eixo a 1 px de 0,648 e 0,456. | As perdas de eixos em redes densas desaconselham trocar automaticamente de método. |
| Pele, geração de segundo harmônico, 12.641 recortes | Dice agregado de área de 0,414 com Ridge, 0,264 com suporte transversal e 0,126 com Oriented tracks. | Os recortes medem 64 × 64 px. O novo detector foi especialmente restritivo. A referência é de área. |
| Retina DRIVE, 20 campos | No protocolo de área, Dice agregado de 0,599 com contato e 0,718 com Oriented tracks. No protocolo por árvore, houve 150 trocas com Ridge e 105 com Oriented tracks, com 201 e 263 situações incertas. | As oportunidades variam com a previsão. As contagens de trocas isoladas não estimam uma taxa comparável. |
| Crio-EM, EMPIAR-10022, 109 campos | F1 médio nas cinco tolerâncias de 0,0130 com contato e zero com Oriented tracks. | Resultado insuficiente para recomendar esta aplicação. |

## O que os controles geométricos mostram?

Construímos dois perfis gaussianos sem ruído e variamos o ângulo, a razão de intensidades e o espaçamento. Exigimos exatamente dois objetos e as duas extremidades de cada objeto a até 3 px das extremidades da referência, permitindo inverter a ordem. A tolerância é um critério de avaliação externo ao plugin. Esse controle verifica pontas e contagem, sem garantir o percurso interno.

| Método | Cruzamentos, 32 casos | Paralelas, 18 casos |
|---|---:|---:|
| Ridge | 24 | 15 |
| Coherence | 8 | 1 |
| Suporte transversal | 4 | 12 |
| Oriented tracks | 15 | 7 |

Oriented tracks manteve dois trajetos no cruzamento perpendicular com razão de intensidade 10 para 1 e nas paralelas de igual intensidade separadas por 4 e 5 px. A 3 px, esse perfil gerou um único objeto. Os resultados do painel completo mostram por que o método permanece opcional. Uma série adicional de 14 controles de faixas pretas de 1 a 14 px verificou a interrupção dos eixos e a ausência de rótulos no intervalo.

## Controle independente do 3D

O detector direcional é limitado a 2D. Executamos o painel 3D com uma cópia congelada do motor volumétrico, enquanto desenvolvíamos o modo 2D. Comparamos os arquivos do motor volumétrico com os da distribuição e verificamos a integração final no CellProfiler. Um processo de volumes foi interrompido pelo ambiente. Retomamos os dez campos restantes pelo nome e conferimos a cobertura integral de campos e configurações.

Nos 25 volumes ou subvolumes DIADEM em quatro configurações, os 100 conjuntos de rótulos, eixos e trajetórias coincidiram com a RC11. Para os 1.375 ramos, com a opção de continuidade e tolerância de 1 µm, 59,0% da extensão de referência ficou próxima de um eixo e 22,1% permaneceu em um trecho contínuo de um mesmo objeto. O problema das curvas fracas em Z permanece.

Adicionalmente, repetimos 80 blocos de três séries de cerebelo em dois modos, o exemplo ViterBrain e dez blocos de criotomografia em três modos. Os resultados conferidos coincidiram com as referências anteriores. O volume 622 da criotomografia continua excluído pelo desalinhamento em Z da anotação. Nesses controles avaliamos regressões.

## Tempo de processamento

Medimos apenas o motor 2D no Linux, em três execuções por campo e modo, alternando a ordem. O ambiente era compartilhado com outros testes. As assinaturas de rótulos e coordenadas foram reproduzidas nas três repetições de cada caso.

| Entrada | Ridge | Coherence | Oriented tracks |
|---|---:|---:|---:|
| Quatro projeções reais de 2.024 ou 2.044 px de lado, soma das medianas | 32,67 s | 10,74 s | 21,46 s |
| Mosaico de 2.048 × 2.048 px com 16 cópias de IRM 000, mediana | 8,02 s | 3,96 s | 2,91 s |

O tempo depende da quantidade de trajetos que cada detector aceita. A comparação entre modos inclui mudanças na segmentação. Esses números não estimam o tempo total de um pipeline, nem o tempo em outro equipamento.

## Controles da distribuição

O CellProfiler 4.2.8 executou 23 pipelines em Linux em Python 3.8 e 3.9. As tabelas de objetos coincidiram entre ambientes. A bateria automatizada aprovou 1.544 testes em cada ambiente com CellProfiler. Outros dois ambientes com Python 3.12 aprovaram 1.420 testes cada e omitiram 65 que dependem do CellProfiler. Há testes compartilhados entre ambientes. Um teste de extensão do Help falhou na primeira revisão. Encurtamos os textos e repetimos as suítes sem alterar o critério.

Reprocessamos os 66 campos IRM com o CellProfiler 4.2.8 e bloqueio de `skimage.graph`. Conferimos 5.289 entradas de comprimento, estabilidade e amplitude da variação do comprimento em 1.763 objetos. Em 89 objetos, faltou um pareamento estável para estimar a amplitude. Esses valores permaneceram indefinidos. Entre os 1.763 objetos, 245 compartilhavam ao menos um pixel de eixo com outro objeto. Nenhum grupo ultrapassou o orçamento de 16 pontas no ensaio nominal.

Bash, PowerShell e os testes de localização do executável em pacotes de aplicativo foram exercitados em Linux. Ainda faltam os aplicativos nativos de macOS e Windows nesta versão. As instruções e os scripts estão em VALIDATION.md, no pacote do plugin. A instalação e o comparador local estão nos manuais em três idiomas. A distribuição de validação inclui protocolos, tabelas por campo e créditos em FONTES.md. O atlas independente permite rever o pareamento das 1.572 anotações de IRM.

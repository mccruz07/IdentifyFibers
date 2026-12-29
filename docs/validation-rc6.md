# IdentifyFibers 1.0.1rc6 · Relatório de validação

**23 de dezembro de 2026 · Versão privada para testes · CellProfiler 4.2.8 · Revisão de configurações 16**

## Decisão de uso

Mantivemos **Ridge hysteresis** como ponto de partida em 2D e **Sato + ridge hysteresis** em 3D. A opção **Sato + continuity** merece ser testada quando dois trechos da mesma fibra terminam próximos, com direções compatíveis, dentro de uma região contínua de sinal. Observamos um ganho pequeno na continuidade em dois conjuntos de axônios. Permanece incerta a identidade biológica de duas fibras que percorrem, lado a lado, um feixe sem separação óptica.

Ao avaliar uma imagem, acompanhe primeiro os dois trajetos antes e depois do contato, nas fatias originais. Compare em seguida os rótulos das regiões. Atribuir cada voxel a um único objeto evita contar a mesma intensidade duas vezes. Essa propriedade, por si só, permite que um traçado comece em uma fibra e termine em outra. Uma melhora na cobertura pode, portanto, ocorrer simultaneamente a um aumento nas trocas de identidade.

## 1. Confiabilidade das medidas e integração

Em 2D, corrigimos o desempate em platôs de intensidade com aritmética de 64 bits, a inversão para estruturas escuras na interface de programação e a avaliação de vizinhanças junto aos limites da região de interesse. A decisão transversal em cristas finas passou a examinar pelo menos a vizinhança imediata de 3 × 3 pixels, mantendo a largura física solicitada. No módulo gráfico, use uma entrada com fibras claras. Para inverter uma imagem escura, mantenha o original em outro canal e use-o para medir a intensidade original dos objetos.

Em 3D, revisamos o tratamento de máscaras, a calibração espacial, o refinamento dos máximos nas bordas e a verificação da contribuição de planos vizinhos. A disputa entre regiões reconhece representações normalizadas que correspondem exatamente a códigos inteiros do detector. Essa operação fica restrita ao cálculo de atribuição. A intensidade integrada continua a ser calculada na escala da imagem fornecida. Assim, os valores de uma imagem entre 0 e 1 e os de sua versão de 8 bits permanecem em unidades diferentes.

Nos 25 volumes do DIADEM, verificamos as duas representações, uma em inteiros de 8 bits e outra em ponto flutuante de 32 bits após divisão por 255. Os rótulos e as coordenadas dos trajetos coincidiram nas duas representações tanto em Ridge quanto em Continuity. Em Continuity, também coincidiram as imagens de centros e os números de pontos de cada trajeto. Conferimos as somas de intensidade de cada objeto contra a imagem correspondente. Essa verificação se restringe às entradas testadas.

**Atenção aos fluxos com mais de um IdentifyFibers.** A primeira ocorrência preserva os nomes históricos de resumo em 2D. As seguintes acrescentam o nome do objeto às colunas de resumo, controle de qualidade e transformada rápida de Fourier (FFT) aplicáveis. Dê nomes distintos às saídas, inclusive às que ficam nas opções avançadas. Ao mudar a ordem dos módulos, inclusive os desativados, confira as colunas selecionadas no ExportToSpreadsheet antes de executar o lote.

### Compatibilidade

| Verificação | Resultado |
|---|---|
| Linux, Python 3.9.25, CellProfiler 4.2.8, NumPy 1.23.5, SciPy 1.9.0, scikit-image 0.18.3 | 986 testes aprovados, 22 avisos |
| Ambiente complementar, Python 3.12, scikit-image 0.25.2, sem CellProfiler | 928 aprovados, 17 omitidos, 14 avisos |
| CellProfiler pela linha de comando | 10 fluxos de demonstração com arquivo Fibers.csv idêntico ao de referência, incluindo dois géis externos no mesmo fluxo |
| Integridade do código distribuído | 32 arquivos conferidos por SHA-256 |

As duas execuções de testes compartilham casos e não devem ser somadas. A execução nativa da interface gráfica no macOS e no Windows permanece por verificar. A concordância das exportações demonstra estabilidade nesses exemplos, sem estabelecer validade biológica.

## 2. Desempenho em 2D e consumo de memória

Restringimos o processamento da orientação local às áreas de disputa e às vizinhanças de que o cálculo depende. Reduzimos temporários na FFT e no cálculo da normalização gaussiana em volume. Mantivemos a resolução original e as saídas de realce. A comparação isolada das otimizações usou variantes com as mesmas correções numéricas e o mesmo algoritmo. As assinaturas de rótulos, medidas de fibras e FFT coincidiram. Nas 18 comparações da normalização volumétrica, as assinaturas da resposta e o piso de contraste foram iguais.

Para medir o custo no CellProfiler, repetimos uma imagem de 512 × 512 pixels em um mosaico de 4 × 4. Esse ensaio de carga reproduz o tamanho de 2.048 × 2.048 pixels, com repetição de estruturas nas bordas dos blocos. Executamos o fluxo Fiber2D_ridge com FFT três vezes por versão, intercalando a ordem. As seis execuções produziram 3.642 objetos, com igualdade byte a byte do arquivo de medidas e dos pixels do esqueleto.

| Mediana | RC5 | RC6 | Redução observada |
|---|---:|---:|---:|
| Tempo decorrido no módulo | 19,97 s | 19,08 s | 4,5% |
| Tempo de CPU no módulo | 19,97 s | 17,63 s | 11,7% |
| Tempo decorrido no processo completo | 23,46 s | 23,27 s | 0,8% |

Em um ensaio separado do motor, sem a inicialização do CellProfiler, o pico mediano de memória residente do processo caiu de 572,1 para 536,4 MiB ao ativar as otimizações. As medianas de CPU do motor com FFT foram 18,81 e 18,56 s. Com três repetições por variante, em ambiente compartilhado, a diferença de tempo do fluxo completo é pequena demais para prometer aceleração perceptível em outras máquinas.

## 3. Reconexão local e identidade de trajetos

### Hipótese e intervenção

Quando dois segmentos terminam antes de uma junção, descartar primeiro os ramos curtos pode eliminar a informação necessária para reconhecer a continuidade. Em **Sato + continuity**, passamos a avaliar as pontas antes de aplicar o corte de comprimento mínimo nos componentes elegíveis. Calculamos as direções em coordenadas físicas, respeitando a distância entre planos. Usamos a largura máxima e a deflexão já definidas no módulo. A conexão exige compatibilidade dos dois lados, um único parceiro elegível em cada ponta e suporte local de sinal ao longo do segmento. O procedimento evita ciclos e a apropriação de segmentos ocupados. Se houver ambiguidade, conserva os ramos para as etapas seguintes.

A intervenção atua dentro de um componente já segmentado. Não expande a máscara para atravessar regiões escuras. Ainda assim, ruído já incluído na máscara pode sustentar uma conexão incorreta. Ao recuperar ramos que seriam curtos demais, pode mudar a área final aceita, a contagem e a intensidade integrada do conjunto. Não introduzimos constantes para corrigir contagens ou aproximar resultados de uma referência.

### Axônios anotados em 3D

Usamos nove pilhas de projeções olfativas de drosófila (OP) e 16 blocos de axônios do neocórtex de camundongo (NC) do DIADEM. Os espaçamentos em Z, Y e X foram, respectivamente, 1,00 × 0,33 × 0,33 µm e 1,00 × 0,29 × 0,29 µm. Mantivemos larguras de 0,5 a 2 µm, comprimento mínimo de 3 µm, correção 1 e deflexão máxima de 35°. Esses parâmetros descrevem o ensaio e dependem da escala de aquisição.

Separamos dois volumes OP e três NC para desenvolvimento. Congelamos o código antes de reprocessar os 20 restantes. As imagens já haviam sido examinadas em versões anteriores e os blocos NC procedem de dois mosaicos. Trata-se de reavaliação interna com anotações parciais. A contagem de blocos não corresponde ao número de animais independentes.

Para cada ramo anotado, localizamos o maior trecho contínuo acompanhado por um único identificador previsto, a até 1 µm da referência. Dividimos a soma desses comprimentos pela extensão anotada por volume e calculamos a média simples entre volumes de cada conjunto. Um ramo parcialmente acompanhado contribui proporcionalmente. Essa porcentagem mede extensão acompanhada, sem contar quantas fibras completas foram identificadas corretamente.

| Conjunto reservado | RC5 Continuity | RC6 sem reconexão nova | RC6 Continuity | Variação em pontos percentuais | Volumes com ganho |
|---|---:|---:|---:|---:|---:|
| OP, 7 pilhas | 54,64% | 54,64% | 55,12% | +0,48 | 6 de 7, um empate |
| NC, 13 blocos | 13,45% | 13,45% | 13,80% | +0,35 | 13 de 13 |

Removemos apenas a chamada de reconexão e repetimos o processamento dos 25 volumes. O desfecho voltou ao valor da RC5 em cada volume nas três tolerâncias verificadas. A direção do ganho médio também se manteve com 0,33 e 1,30 µm. Quando exigimos também a ordem dos pontos no trajeto, a fração a 1 µm passou de 46,45% para 46,79% em OP e de 10,66% para 10,88% em NC.

| Medida secundária, a 1 µm | OP, RC5 → RC6 | NC, RC5 → RC6 |
|---|---:|---:|
| Cobertura da referência por qualquer trajeto | 77,18% → 77,60% | 50,57% → 52,00% |
| Cobertura em trechos simultaneamente fracos e curvos | 63,72% → 63,72% | 29,20% → 30,04% |
| Fração da extensão prevista próxima à referência | 57,95% → 57,81% | 7,39% → 7,37% |

A cobertura de trechos fracos e curvos combina o quartil inferior de intensidade e o superior de curvatura. Pode aumentar mesmo quando há troca de identificador. Em NC, 112 de 4.135 trajetos associados à anotação se aproximaram de mais de uma árvore na RC5 e 118 de 4.229 na RC6. A anotação parcial impede interpretar toda extensão fora da referência como falso positivo. A extensão contínua recuperada em NC permanece baixa.

Em OP, a soma dos voxels atribuídos permaneceu em 83.332, com intensidade integrada de 13.480.364 na escala de 8 bits. Em NC, passou de 1.982.506 para 1.994.737 voxels e de 183.532.865 para 183.890.766 unidades de intensidade. Por isso, reprocessar os grupos experimentais na mesma versão é importante para comparar área ou sinal.

### Controles com identidade conhecida

Avaliamos duas séries de 1.152 volumes simulados cada, com 816 casos primários por série. A correspondência entre trajetos previstos e verdadeiros é um a um. Normalizamos a distância em cada eixo pela largura à meia altura da resposta óptica simulada, de 1,6 µm em Z e 0,8 µm em Y e X. O limite de 0,5 nessa distância normalizada equivale a 0,8 µm para um deslocamento apenas axial ou a 0,4 µm para um deslocamento apenas lateral. O escore combina a cobertura recíproca dos trajetos pareados e penaliza objetos sem par. Comparamos as mesmas imagens e referências por suas assinaturas digitais. Os 816 casos primários incluem 240 hélices isoladas e 576 pares em separações laterais ou axiais distintas. Os 144 casos de contato e cruzamento constituem uma avaliação secundária, fora do conjunto primário.

| Desfecho por série | Série 1, RC5 → RC6 | Série 2, RC5 → RC6 |
|---|---:|---:|
| Identidade média nos 816 casos primários | 0,82834 → 0,82817 | 0,83813 → 0,83825 |
| Contatos, cruzamentos e passagens em planos distintos, 144 casos | 0,48587 → 0,50285 | 0,50137 → 0,51967 |
| Pares com separações variadas, 576 casos | 0,80287 → 0,80263 | 0,81336 → 0,81354 |
| Subconjunto dos pares mais próximos, 288 casos | 0,68006 → 0,67957 | 0,69121 → 0,69116 |
| Intervalos atenuados atravessados, de 336 | 208 → 208 | 219 → 219 |
| Ligações indevidas em lacunas, de 240 | 2 → 2 | 2 → 2 |
| Objetos encontrados em 48 controles sem fibras | 1 → 1 | 3 → 4 |

O ganho em contatos apareceu nas duas séries. Nos pares com menor separação, o escore diminuiu discretamente em ambas as séries. As hélices isoladas permaneceram iguais. Na segunda série, a nova ligação fez surgir um objeto no controle vazio `test_211_3_empty_100`. A repetição desse controle sem a chamada de reconexão produziu zero objetos. Esse erro é um motivo para preservar a opção como teste e incluir campos de fundo na avaliação local.

### Transferência para imagens reais em 2D

Repetimos **Ridge + transverse support** com os parâmetros de cada avaliação anterior. Os resultados descrevem esse modo. O ensaio com vasos e o de criomicroscopia usaram a polaridade escura pela interface de programação. As alterações na preparação do sinal e nas bordas podem afetar ambos. A nova reconexão volumétrica não é chamada em 2D.

| Referência | Observação da RC5 para a RC6 | Interpretação |
|---|---|---|
| DRIVE, 20 campos e 196 árvores vasculares | Passagens únicas preservadas de 126 para 210 em 1.188 oportunidades. Trocas entre árvores de 16/147 para 35/252 passagens classificadas. | Mais passagens recuperadas e maior proporção de trocas entre as classificadas, de 10,9% para 13,9%. |
| EMPIAR-10022, 109 campos e 2.214 trajetos | F1 médio de 0,01610 para 0,01349. Cobertura contínua de 16,83% para 16,30%. | Houve piora. O desempenho não sustenta quantificação individual de filamentos nessa modalidade com essa configuração. |
| Pele de camundongo, geração de segundo harmônico, 12.641 recortes | Dice agregado da união de regiões permaneceu em 0,26449. | Sobreposição de área baixa. A referência de área não distingue fibras individuais. |

Esses dados delimitam o uso da candidata. Antes de comparar grupos biológicos, separe campos inteiros por amostra, inclua fundo, fibras vizinhas e curvas fracas e anote a continuidade sem consultar o resultado do plugin. Ajuste os parâmetros em outros campos. Registre separadamente fusões, fragmentações, trocas de identidade, área e intensidade. Uma contagem próxima da esperada pode ocultar fusões compensadas por fragmentações.

## Como conferir e reproduzir

O pacote de uso traz o manual, os fluxos de demonstração e o inspetor local em `examples/Review3D/Inspect.html`. O suplemento separado contém os resultados por campo, os códigos de avaliação e os controles. Comece por `HOWTO.md`, execute `verify.py` e depois `measure.py` para recalcular os resumos. As imagens brutas dos bancos externos continuam nos repositórios de origem.

**Proveniência das referências usadas nos ensaios.** [DIADEM, projeções olfativas](https://diadem.janelia.org/olfactory_projection_fibers_readme.html) e [axônios do neocórtex](https://diadem.janelia.org/neocortical_layer_1_axons_readme.html) · [Anotações de árvores vasculares em DRIVE](https://doi.org/10.1126/sciadv.ado8268) · [EMPIAR-10022](https://www.ebi.ac.uk/empiar/EMPIAR-10022/) e [reanotação de trajetos](https://arxiv.org/abs/2610.18696v2) · [Colágeno por geração de segundo harmônico](https://doi.org/10.1002/jbio.202200191).

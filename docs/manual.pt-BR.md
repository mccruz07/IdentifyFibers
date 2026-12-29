# IdentifyFibers 2.0.0rc1

**Português** · [English](manual.en.md) · [Español](manual.es.md) · [Início](../README.pt-BR.md)

Você quer saber se as fibras ficaram mais curtas depois de um tratamento. Na imagem tratada, a marcação também está mais fraca. Se o programa perder o sinal no meio de uma fibra, ele pode contar dois fragmentos curtos. **Como distinguir uma alteração na amostra de uma falha no traçado?**

Escolha uma fibra isolada, um trecho fraco e um cruzamento. Marque onde você espera encontrar as extremidades. Use esses mesmos três locais para avaliar cada ajuste. Os nomes em inglês neste manual são os que aparecem no CellProfiler 4.2.8.

Em um novo **IdentifyFibers**, selecione o canal e verifique o comprimento mínimo que responde à sua pergunta. **Estimate per image** mede a largura aparente em vários pontos do campo e escolhe uma faixa de filtros. Os métodos iniciais são **Ridge hysteresis** em 2D e **Sato + ridge hysteresis** em 3D.

Esta versão usa filtros de imagem, perfis de intensidade e regras geométricas. Funciona localmente com as bibliotecas do CellProfiler, sem modelos treinados, instalações adicionais ou MATLAB. Pode receber um mapa externo. Para uma análise sem aprendizado de máquina em todas as etapas, use o canal original ou uma máscara obtida por limiarização.

Esta candidata foi testada no CellProfiler 4.2.8 em Linux. As execuções nativas em Windows e macOS ainda precisam de confirmação. Os pipelines da versão 1.0.1 preservam o método e a faixa de larguras. Salve as alterações em outro arquivo.

**Ir direto para** · [Primeiro teste](#1-faça-o-primeiro-teste) · [Limiar em 2D](#2-escolha-a-escala-e-o-limiar-em-2d) · [Calibração 3D](#3-calibre-uma-pilha-z) · [Máscaras](#4-use-uma-região-ou-uma-máscara) · [Solução de problemas](#5-corrija-o-problema-que-você-vê) · [Colunas do CSV](#6-escolha-a-medida-para-sua-pergunta) · [Orientação](#7-interprete-a-orientação-e-o-alinhamento) · [Método e referências](#8-entenda-o-processamento-e-registre-a-análise)

## 1. Faça o primeiro teste

**Mário Costa Cruz e colaboradores · Microscopia para pesquisa** · [Privacidade](privacy.pt-BR.md)

**Como obter e conferir o plugin.** Em [GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases), selecione `2.0.0rc1` para testar a pré-análise ou `1.0.1` para reproduzir a referência anterior. Em **Assets**, escolha o arquivo com final `-Plugin.zip`. Os pacotes **Source code** são cópias automáticas do código. Os exemplos abaixo usam a candidata 2.0.0rc1.

Antes de extrair, compare o SHA-256 do ZIP com a linha da versão escolhida. Se os valores diferirem, interrompa a instalação. O hash permite verificar a integridade do arquivo. Ele não é uma assinatura digital.

```text
869174b5c966bdafb499049f7273ae3e294b42d492890eceb3fe97108a986bcd  IdentifyFibers-1.0.1-Plugin.zip
4ef60b824b621e9da5a90d7440de8fa4c7adb31a56de279a1305de6289a30002  IdentifyFibers-2.0.0rc1-Plugin.zip
```

Na pasta do ZIP, execute um dos comandos abaixo. Ajuste o nome se usar a versão 1.0.1.

| Sistema | SHA-256 |
|---|---|
| macOS | `shasum -a 256 IdentifyFibers-2.0.0rc1-Plugin.zip` |
| Windows PowerShell | `Get-FileHash .\IdentifyFibers-2.0.0rc1-Plugin.zip -Algorithm SHA256` |
| Linux | `sha256sum IdentifyFibers-2.0.0rc1-Plugin.zip` |

**Comece com um campo de três fibras simuladas.** A mais fraca tende a ser a primeira a desaparecer quando o limiar aumenta. Acompanhe as três de uma ponta à outra.

1. Extraia o pacote. Em **Preferences → Plugins Directory**, selecione `active_plugins`. Mantenha `identifyfibers.py`, `estimatefiberwidths.py` e a pasta completa `identifyfibers_engine` juntos. Retire as cópias antigas e reinicie o CellProfiler.
2. Abra [Run.cppipe](../examples/QuickStart/2D/Run.cppipe). Em **Images**, adicione apenas [Field.tif](../examples/QuickStart/2D/input/Field.tif). Selecione uma pasta de saída vazia.
3. Entre em **Test Mode**. Ative o ícone do olho e avance com **Step** até executar **IdentifyFibers**. Com **Parameter setup → Estimate per image**, procure três trajetórias, inclusive a de menor brilho.
4. Saia do modo de teste e clique em **Analyze Images**. Em `Image.csv`, confira as colunas `FiberSetup_*`. Em `Fibers.csv`, cada linha corresponde a um objeto.

### De onde veio a faixa de larguras?

Abra [Preview.cppipe](../examples/QuickStart/2D/Preview.cppipe) com [Field.tif](../examples/QuickStart/2D/input/Field.tif). O módulo **Measurement → EstimateFiberWidths** mede perfis sem traçar fibras. É opcional. O próprio **IdentifyFibers** já faz essa estimativa quando você seleciona a opção automática.

![Três fibras e os locais dos perfis marcados com círculos. O gráfico mostra a distribuição das larguras](assets/preview2d.png)

Imagine uma linha curta cruzando a fibra de um lado ao outro. A intensidade aumenta, atinge um máximo e diminui. A largura à meia altura (*full width at half maximum*, FWHM) é a distância entre os dois pontos onde o sinal atinge metade do contraste entre o fundo e o pico. O desfoque óptico, a marcação e os feixes alteram essa medida.

Os 57 círculos correspondem a 57 perfis nas mesmas três fibras. A mediana foi 7,24 px. A faixa de 1 a 13 px permite ao filtro investigar detalhes finos e estruturas mais largas. O gráfico ordena os perfis por largura. A posição de 50% marca a mediana. A altura de cada ponto indica a fração acumulada de perfis.

### Quando manter os mesmos parâmetros?

Se o tratamento puder alterar a espessura, adaptar a faixa em cada campo pode mudar a população detectada. Faça um piloto com imagens dos dois grupos. Confira a fibra mais fina, um feixe e uma região de marcação fraca. Defina o critério antes da análise final.

| Em **Parameter setup** | Quando escolher |
|---|---|
| **Estimate per image** | Para explorar os dados. A cada ciclo o módulo repete a estimativa. Uma imagem anterior nunca fornece o ajuste de um campo sem suporte. |
| **Estimate from reference** | Para transferir a faixa de um campo representativo. Em **NamesAndTypes**, forneça uma imagem de referência separada em cada ciclo. Mantenha a mesma dimensão, amostragem e condições de aquisição. A referência usa sua própria máscara. |
| **Fixed widths** | Para repetir uma faixa escolhida e revisada. Permite também digitar os limites de largura. |

**Para guardar uma estimativa**, execute **IdentifyFibers** no **Test Mode** com uma das duas primeiras opções. Depois de uma estimativa aceita, selecione novamente o módulo e clique em **Fix last estimate**. A opção muda para **Fixed widths**. Salve uma cópia do pipeline. O botão transfere os limites com a precisão completa e, quando aplicável, o número de escalas 2D. Os limiares automáticos continuam a responder ao sinal de cada região. Revise **NamesAndTypes** se a referência deixar de ser necessária.

**EstimateFiberWidths** não muda outro módulo. Se preferir copiar a sugestão da prévia manualmente, escolha o mesmo detector e use os valores sem arredondamento de `Image.csv`. Veja os [oito testes com imagens simuladas](../examples/QuickStart/README.md).

Para conferir a compatibilidade com a versão anterior, abra [Fiber2D_demo](../demo/Fiber2D_demo.cppipe) com [2B_D9_ROI2.tif](../tests/fixtures/2B_D9_ROI2.tif). O exemplo com Otsu usa larguras fixas e produziu 105 objetos em Linux. A imagem de colágeno abaixo ilustra outro campo.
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

**Antes de processar recortes pequenos**, teste uma referência com mais fibras isoladas na mesma escala. Em 12.641 recortes de pele por geração de segundo harmônico, só 22,2% tiveram suporte. A sobreposição com a área anotada diminuiu com o ajuste automático. Analise as imagens completas quando disponíveis e avalie a transferência da faixa para os recortes.

**Observe as bordas.** Em três campos de colágeno da UW–LOCI, dividimos as mesmas imagens em recortes sem sobreposição. A pré-análise encontrou perfis suficientes em 24 de 24 recortes de 128 × 128 px e em 54 de 96 recortes de 64 × 64 px. Mesmo com a faixa do campo inteiro, a concordância dos eixos com a anotação diminuiu nos recortes menores. Se a fibra atravessa a região que você quer estudar, preserve o entorno durante o traçado. Registre como vai tratar os objetos que cruzam a borda.

Confira os círculos em várias fibras isoladas no canal utilizado para a análise. Se caírem principalmente em feixes espessos ou pontos brilhantes, meça algumas fibras transversalmente. Por exemplo, se tiverem de 2 a 5 px de largura, teste esse intervalo em **Fixed widths**.

![A largura é medida de um lado ao outro. A trajetória segue a curva. Um cruzamento curto difere de um trecho compartilhado](assets/geometry.pt-BR.svg)

### Quatro ajustes que mudam o resultado

As larguras aparecem em **Fixed widths**. A tabela mostra os valores iniciais desse modo em 2D. Em **Estimate per image**, a faixa varia. Para acessar o fator de correção e o número de escalas, quando aplicáveis, abra **Show advanced settings**. Uma fibra medida pode ficar fora da faixa usada para o realce.

| Controle | Padrão | O que muda quando você ajusta |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Aumentar reduz a influência das estruturas finas. Diminuir pode recuperá-las, junto com ruído. Abaixo de 1 px, a escala mais fina do filtro permanece igual. |
| **Maximum expected fiber width** | 8 px | Aumentar favorece estruturas largas e pode fundir vizinhas. Diminuir ajuda a preservar a separação, mas pode perder fibras grossas. |
| **Threshold correction factor** | 1 | Diminuir inclui trechos fracos e mais fundo. Aumentar exclui fundo e pode encurtar as pontas. Examine os dois efeitos. |
| **Minimum fiber length** | 15 px | Aumentar elimina trajetórias curtas, inclusive ramos reais. Diminuir retém fragmentos. No modo Coherence hysteresis, também muda a estimativa do fundo. |

### Quando trocar o método

Em **Threshold method**, comece com **Ridge hysteresis**. Compare com **Otsu** ou **Li** quando o fundo for uniforme. Se ainda vê a fibra atravessar um trecho fraco, teste **Directional hysteresis**. Os três modos de histerese em 2D usam um limiar superior e outro inferior. O fator de correção altera ambos. [Como citar os modos de histerese](#como-citar-os-modos-de-histerese).

[Oriented tracks](../examples/Tracks/README.md)

**O que fazer quando um traçado troca de fibra no cruzamento?** Abra **IRM_Oriented.cppipe** e adicione apenas o TIFF já invertido de **examples/IRM/input**. Em outro diretório, rode **IRM_Coherence.cppipe** sobre o mesmo campo. Na referência em Linux, os dois modos produziram 80 e 71 objetos, respectivamente, para 65 máscaras. Essas contagens servem para verificar a instalação. Siga as duas pontas de um microtúbulo para avaliar sua identidade.

Em **Threshold method**, escolha **Oriented tracks**. Meça a largura perpendicularmente a uma fibra isolada. Aumentar as larguras favorece estruturas espessas e pode fundir vizinhas. Em **Minimum fiber length**, um valor alto também alonga o filtro e pode eliminar curvas. Reduza o valor para procurar fibras curtas e confira se surgiram fragmentos. Use **Maximum crossing deflection** para limitar mudanças de direção. Aumente com cuidado se os eixos pararem em curvas. Ajuste um valor por vez e confirme em outras imagens.

Em **Show advanced settings**, ative **Create a 2D tracing review image?**. O branco indica posições compartilhadas por eixos. A área de cada pixel continua atribuída a um objeto. **Fiber_SharedCenterPixels** conta as posições distintas que cada eixo aceito compartilha com outros. **FiberEvidence_CrowdedGroups** conta grupos com mais de 16 pontas em competição para os quais o programa evitou uma união. Zero não garante identidades corretas.

**O fundo granular está cheio de trajetórias curtas?** Experimente **Coherence hysteresis** quando houver filamentos claros e isolados. Antes e depois da mudança, siga uma fibra curta e duas fibras vizinhas. O método funcionou bem nas [imagens invertidas de microtúbulos](../examples/IRM/README.md). Em redes de colágeno e actina, deixou de reconhecer muitos trechos anotados. Uma queda na contagem pode decorrer tanto da retirada do fundo quanto da perda de fibras.

Nesse modo, **Minimum fiber length** também determina a escala da estimativa do fundo e o intervalo usado para estimar a direção. Ao alterá-lo, o contorno de uma fibra mantida pode mudar. As medidas de intensidade usam a imagem de entrada. Se você inverter a imagem, medirá o sinal invertido.

**Manual** usa um corte no realce normalizado de 0 a 1, inicialmente 0,15. **Percentile** usa a posição na distribuição do realce, inicialmente o percentil 75. Valores maiores tornam a seleção mais restritiva. O percentil 75 não significa que 75% das fibras serão mantidas.

### Um exercício com a mesma imagem

Para reproduzir esta tabela, use [2B_D9_ROI2.tif](../tests/fixtures/2B_D9_ROI2.tif) com as larguras fixas dos três pipelines. O arquivo `Field.tif` do teste inicial contém fibras simuladas e produz outros valores. Compare [demo/Fiber2D_demo.cppipe](../demo/Fiber2D_demo.cppipe), [demo/Fiber2D_hysteresis.cppipe](../demo/Fiber2D_hysteresis.cppipe) e [demo/Fiber2D_ridge.cppipe](../demo/Fiber2D_ridge.cppipe) em pastas de saída separadas.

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

### Como conferir um contato em 2D

Se dois feixes de colágeno se tocam, a máscara pode parecer correta mesmo que o traçado de um termine no outro. Escolha duas extremidades antes do contato e siga cada uma até o lado oposto. Compare a imagem original, as linhas centrais e as regiões. Em uma projeção, fibras em profundidades diferentes podem parecer unidas.

Execute **Ridge hysteresis** e guarde o resultado. Em uma cópia do pipeline, selecione **Threshold method → Ridge + contact check**, mantendo os outros parâmetros. O plugin avalia se há quatro braços e dois perfis de intensidade distinguíveis ao longo do contato. Se houver evidência suficiente, refaz os trajetos dentro da máscara. Confira as extremidades novamente. Os números dos objetos podem mudar entre as análises.

- **Fiber_ContactRefined** vale 1 para um trajeto refeito. O valor 0 também ocorre quando faltou informação para resolver o contato.
- **Fiber_SharedCenterlineFraction** divide a quantidade de pixels distintos da linha central visitados também por outra fibra pelo total de pixels distintos da própria linha. A análise é local ao objeto parental. Um cruzamento real pode dar um valor positivo. Trajetos paralelos podem trocar de identidade sem compartilhar pixels.

As opções **Ridge + contact check** e **Ridge + transverse support** exportam as duas colunas. Use-as para orientar a revisão visual. Excluir todas as fibras marcadas pode eliminar cruzamentos verdadeiros. Para comparar grupos, registre o método e mantenha os mesmos critérios de análise.

Abra o [exemplo de contato](../examples/Contact/README.md) e compare o caso em que as fibras ainda são distinguíveis com aquele em que os sinais coincidem.

### Quando o perfil transversal pode separar duas fibras

Imagine duas fibras de colágeno que seguem lado a lado. Percorra a imagem original com o olhar no sentido perpendicular ao feixe. Há dois máximos com uma queda de sinal entre eles? Se essa queda reaparecer em cortes próximos, use uma cópia do pipeline para testar [Ridge + transverse support](../demo/Fiber2D_transverse.cppipe) em **Threshold method**. Mantenha a largura, o fator de correção e o comprimento mínimo constantes. Observe se as duas linhas chegam às pontas esperadas e se cada linha continua dentro do próprio objeto.

Compare também uma fibra fina e pouco brilhante. O mesmo critério que reconhece o vale pode afinar a máscara e fazer desaparecer a fibra mais fraca. Em campos de actina, a recuperação dos dois rótulos caiu. Se sua pergunta é quanto tecido está ocupado por fibras, meça a concordância de área em regiões anotadas antes de escolher o modo.

Na imagem 2D que acompanha o plugin, **Ridge hysteresis** encontra 225 objetos e a opção transversal encontra 224. A proximidade dessas contagens não garante que as regiões sejam iguais. [Compare as regiões e suas linhas centrais](../tools/COMPARE.md#português).

## 3. Calibre uma pilha Z

A pré-análise estima larguras aparentes. Para converter as distâncias em micrômetros, consulte os metadados da aquisição. No exemplo a seguir, o lado do pixel em XY mede 0,25 µm e a distância entre planos mede 0,80 µm.

Abra [demo/Fiber3D_demo.cppipe](../demo/Fiber3D_demo.cppipe) e carregue apenas [demo/fiber_phantom.ome.tif](../demo/fiber_phantom.ome.tif). O volume sintético contém três fibras. Na projeção XY, duas delas parecem se cruzar. Na vista XZ, você consegue ver que passam em profundidades diferentes.

![Projeção XY, trajetórias em XY e vista XZ do volume sintético](../demo/phantom_views.png)

### Converta a calibração uma vez

Consulte os metadados da aquisição. Use a distância entre os planos sucessivos. Neste exemplo, cada pixel mede 0,25 µm em X e Y e os planos estão separados por 0,80 µm. Divida cada dimensão pelo tamanho de Y. Para Z, a razão é **0,80 ÷ 0,25 = 3,2**.

| Onde | O que informar para este exemplo |
|---|---|
| **NamesAndTypes** | **Process as 3D? → Yes**. Em **Relative pixel spacing**, use X = 1, Y = 1 e Z = 3.2. |
| **IdentifyFibers** | **Image dimensionality → 3D volume**. Em **Y pixel size (µm)**, digite `0.25`. O valor inicial zero indica que falta a calibração. |
| `Image.csv` | Confira `Fiber3D_VoxelSizeX_um`, `Fiber3D_VoxelSizeY_um` e `Fiber3D_VoxelSizeZ_um`. Devem ser 0,25, 0,25 e 0,80 µm, respectivamente. |

Use um canal e um tempo por volume. **Se os pixels forem retangulares**, escolha **Enter X and Z spacing directly? → Yes** no plugin e informe X, Y e Z em µm também na prévia. Em nossos testes, o CellProfiler 4.2.8 pôde inverter a ordem de X e Y ao repassar as razões de espaçamento. A entrada direta vale apenas para este módulo. Confira a calibração usada por cada módulo do pipeline.

**Mantenha a mesma forma de importação.** Em um gel de colágeno, a estimativa com os valores inteiros originais levou a 50 trajetórias. Com a imagem convertida pelo CellProfiler, obtivemos 58. Cada faixa, quando fixada, produziu os mesmos rótulos nas duas representações. O gel não tinha anotação individual. Faça a prévia no mesmo pipeline em que pretende medir e preserve o modo de leitura, o canal e o tratamento de intensidade.

No [QuickStart 3D](../examples/QuickStart/3D/Preview.cppipe), adicione só [Field.ome.tif](../examples/QuickStart/3D/input/Field.ome.tif). X = 0,50 µm, Y = 0,25 µm e Z = 0,80 µm. A prévia mostra um plano adquirido. As estatísticas reúnem os 78 perfis dos planos amostrados. Há duas fibras em profundidades distintas. As inclinações e a resolução axial limitam a interpretação da largura.

![Plano adquirido com uma fibra em destaque. A estatística à direita considera todo o volume](assets/preview3d.png)

### O que você deve encontrar

Com **Sato + Otsu** em `Fiber3D_demo`, os três comprimentos são aproximadamente **19,25, 20,50 e 23,68 µm**. O exemplo usa larguras fixas de 0,6 a 1,5 µm e comprimento mínimo de 4 µm. Em um módulo novo, o comprimento mínimo inicial é 3 µm. Revise esse critério de acordo com a pergunta biológica.

Em **3D segmentation source**, compare [Sato + hysteresis](../demo/Fiber3D_hysteresis.cppipe) quando um trecho visível desaparece e [Sato + ridge hysteresis](../demo/Fiber3D_ridge.cppipe) quando duas fibras se aproximam ou uma curva perde intensidade. Percorra os planos anteriores e posteriores à falha. A tabela resume a pilha inteira. Os exemplos 3D exportam medições. Acrescente **SaveImages** se quiser salvar o traçado. [Como citar os modos de histerese](#como-citar-os-modos-de-histerese).

Para trabalhar com dois volumes reais de colágeno tipo I, use [demo/Fiber3D_gel_Rossen.cppipe](../demo/Fiber3D_gel_Rossen.cppipe) e os [dois TIFFs externos](../demo/gel_sources.json). A calibração é específica desses arquivos.

### A curva continua quando o sinal diminui?

Escolha uma curva com as duas extremidades visíveis e uma interrupção que pareça verdadeira. Abra [Sato + ridge hysteresis](../demo/Fiber3D_ridge.cppipe) e [Sato + continuity](../demo/Fiber3D_continuity.cppipe) no mesmo volume. Substitua a calibração dos exemplos pela da aquisição. Em **3D segmentation source**, mude apenas a opção de segmentação. Avance e recue em Z. Uma linha convincente mantém a direção das pontas, acompanha o arco e não migra para a vizinha mais brilhante.

Acompanhe um ramo em planos consecutivos. Em **Sato + continuity**, dois fragmentos da mesma região podem formar um único trajeto antes do filtro de comprimento. Cada ponta precisa apontar para a outra e ter apenas uma parceira compatível. A ligação exige contraste local nos voxels já segmentados. A busca alcança no máximo a largura máxima esperada, em unidades físicas. Como o aumento da largura também amplia a busca, meça primeiro fibras isoladas. Uma vizinha brilhante ou uma junção pode favorecer uma ligação incorreta. Compare a mesma região em Ridge e examine os dois lados do encontro.

No painel **Centerlines**, branco marca um voxel visitado por dois ou mais trajetos aceitos. A linha **Shared center sites** conta cada voxel uma vez, mesmo se três trajetos passarem ali. Se um único trajeto retornar ao mesmo voxel, esse retorno não aumenta a contagem. Um ponto branco isolado pode indicar um cruzamento. Uma sequência de pontos brancos merece inspeção nas fatias adjacentes. A ausência de branco também ocorre quando duas fibras acabam reunidas em um único trajeto.

O painel **Fiber objects** continua atribuindo cada voxel a uma única região. A imagem de esqueleto salva é binária. A marca branca existe somente na visualização 3D e não cria objetos, exclui voxels ou altera os CSVs. Para obter as coordenadas e os IDs a partir de uma imagem isolada, use a [ferramenta de comparação](../tools/COMPARE.md#português).

## 4. Use uma região ou uma máscara

Em uma imagem em tons de cinza, a pré-análise estima uma faixa comum para o campo, respeitando a máscara e a área dos objetos selecionados. Na extração, cada região elegível pode ter um limiar próprio. Uma máscara binária ou um mapa de probabilidades fornecido como fonte de segmentação dispensa a pré-análise.

**Quero medir as fibras dentro de cada região de tecido.** Em **Analyze fibers in**, selecione **Within objects** e escolha os objetos que delimitam as regiões em **Select parent objects**. Eles precisam estar definidos antes do IdentifyFibers e não podem se sobrepor. Uma fibra que atravessa duas regiões pode contribuir com um segmento em cada uma. Para seguir a fibra pelo campo, use **Entire image**.

**Já tenho uma máscara binária.** Mantenha a imagem em tons de cinza como entrada para medir a intensidade e forneça a máscara no campo separado. Confira se as imagens têm o mesmo tamanho e estão alinhadas.

| Modo | O que acontece com a máscara |
|---|---|
| **CellProfiler binary image** em 2D | A máscara define o primeiro plano. O fechamento e o filtro de área continuam ativos. Use raio 0 e área mínima 1 px² para evitar essas duas alterações. O realce Sato continua disponível para inspeção. |
| **CellProfiler binary volume** em 3D | A máscara precisa ter o mesmo espaçamento da pilha. O módulo pula o realce e não produz `FiberEnhanced`. A largura máxima ainda ajuda a estimar a direção nos encontros entre fibras. |

### Localize as fibras em um mapa e meça o sinal original

**Para que serve o mapa de probabilidade?** O mapa fornece valores de 0 a 1 na mesma grade da imagem. O IdentifyFibers aplica o limiar ao mapa e mede a intensidade no canal original. O plugin não ajusta nem executa modelos preditivos. Se você utilizou um modelo externo, registre-o separadamente.

Um classificador pode reconhecer uma fibra tênue mesmo quando a intensidade varia ao longo dela. Para preservar essa variação, selecione a imagem original em **Select the input fiber image**. Carregue um segundo canal com a probabilidade de cada pixel ou voxel pertencer a uma fibra. Em **Fiber probability map**, escolha esse canal e defina **Minimum foreground probability**. Confira o [exemplo em 2D ou 3D](../examples/Workflow11/README.md#português).

Use uma imagem em tons de cinza com valores finitos de 0 a 1. Confira a escala após a importação. O mapa deve ser finito em toda a interseção das máscaras dos dois canais, inclusive fora dos objetos parentais. Um valor de 0,5 entra quando o corte é 0,5. O corte deve ser maior que zero e pode chegar a 1. Aumentá-lo pode separar vizinhas e romper fibras fracas. Diminuí-lo pode recuperar pontas e unir estruturas próximas. Escolha o corte em campos de calibração e preserve-o ao comparar grupos. Uma imagem com identificadores de objetos requer outro tratamento. Se você já tem uma máscara binária, selecione o modo binário.

Os canais precisam estar registrados. Confira um detalhe nas bordas e outro no centro de cada imagem. As dimensões, o espaçamento relativo e recortes conhecidos ajudam a detectar erros, mas duas imagens da mesma forma ainda podem estar deslocadas. A análise usa a interseção das máscaras. O fechamento fica desligado em 2D. A área mínima e o comprimento mínimo ainda podem remover estruturas. O realce em 2D permanece disponível para inspeção. O modo 3D ignora o realce. A análise global por transformada rápida de Fourier (FFT) continua usando o sinal e a máscara do canal original.

### Verifique o que foi medido

Em **Show advanced settings?**, ative somente o que responde à sua pergunta.

| Pergunta | Opção | Como interpretar |
|---|---|---|
| Por que falta um trecho? | **Create a 2D tracing review image?** | Salve `FiberReview` com SaveImages. Verde indica regiões aceitas, ciano indica eixos e branco marca eixos que se cruzam ou coincidem. Amarelo indica trajetos curtos rejeitados, magenta marca esqueleto descoberto e cinza identifica outros pixels candidatos sem objeto. A cor informa o estado observado. Ela não permite atribuir toda lacuna à perda de contraste. |
| O objeto depende do corte? | **Test sensitivity to the 2D threshold?** | Em métodos automáticos, repita a análise com dois fatores de correção. Por exemplo, 1 com variação de 5% gera 0,95 e 1,05. O algoritmo mantém os limites do limiar. Se ambos forem atingidos, confira se os cortes efetivos mudaram. |
| Quanto espaço separa as regiões? | **Measure space between accepted fibers?** | Compare a ocupação, a fração de fundo avaliável e a distância ao mesmo tempo. Uma perda de fibras tênues também pode aumentar o espaço medido. |

Para cada região, `Fiber_StabilityScore` guarda o menor índice de Dice das duas comparações. O índice vale duas vezes a área comum dividida pela soma das áreas. As duas regiões precisam escolher uma à outra como parceira única. Sem correspondência recíproca em uma das repetições, o escore vale zero e `Fiber_LengthRange_px` fica indefinido. Caso contrário, o intervalo corresponde à maior menos a menor extensão do eixo nas três análises. Uma região espúria também pode obter escore 1. Este ensaio mede sensibilidade ao parâmetro e acrescenta duas execuções. Não use o escore isoladamente para selecionar fibras verdadeiras.

`FiberNetwork_OccupiedFraction` é a fração da área ou do volume válido ocupada pelas regiões aceitas. Para cada centro de fundo, medimos a distância ao centro de fibra mais próximo **na região segmentada**, dentro do mesmo objeto parental quando houver. A distância só entra na média se for estritamente menor que a distância ao primeiro centro fora da área válida. `FiberNetwork_UncensoredVoidFraction` informa a fração de fundo que atendeu a esse critério. `FiberNetwork_MeanVoidClearance_px` ou `_um` reúne os centros elegíveis em pixels ou micrômetros. Sem centros elegíveis, a média fica indefinida. O resultado depende da máscara e do campo de visão. Ele não estima o diâmetro dos poros.

**Durante o ajuste.** O Test Mode pode reutilizar a resposta de Sato se o sinal, a área e os parâmetros do filtro permanecerem iguais. Modifique um ajuste por vez e compare os mesmos trechos. O limite compartilhado é de 64 MiB. Respostas maiores são recalculadas. As etapas posteriores continuam sendo executadas.

## 5. Corrija o problema que você vê

### A estimativa foi aceita?

Um campo precisa de pelo menos três perfis válidos. Em 2D, os perfis de pico único precisam superar em número os de pico duplo. Esses critérios evitam ajustar a faixa a partir de uma amostragem escassa ou de vizinhas mal separadas. Vários perfis podem vir da mesma fibra.

- **Fallback** indica que o ajuste por imagem recorreu à faixa padrão de 1 a 8 px em 2D ou de 0,5 a 2 µm em 3D. Confira o contraste e o canal antes de aceitar o resultado.
- Se a faixa padrão for incompatível com o tamanho ou a amostragem do volume, a análise para. Uma referência insuficiente também interrompe a execução. Confira as unidades, selecione outro campo ou use limites fixos.
- **Fix last estimate** só aparece após uma estimativa aceita no próprio **IdentifyFibers** em **Test Mode**. Execute o módulo de novo se mudou alguma opção. O módulo de prévia exporta apenas medidas.

Compare os mesmos pontos antes e depois de cada mudança. Em **Show advanced settings?**, escolha **Yes** para ver os controles adicionais. Ao escondê-los, você mantém os valores configurados.

| O que você vê | Primeiro teste | O que conferir em seguida |
|---|---|---|
| Uma fibra termina no meio de um trecho visível | Compare o realce com a imagem original. Teste a histerese antes de reduzir o comprimento mínimo. | A trajetória recuperada segue o sinal? Alguma ligação atravessou uma região sem sinal? |
| Duas paralelas formam uma faixa larga | Examine perfis de intensidade perpendiculares às fibras em vários pontos. Em 2D, teste **Closing radius** em 0. | Se dois picos persistem, compare o modo Ridge. Se só há um pico, registre a separação como incerta. |
| Duas cores percorrem a mesma fibra | Siga cada uma até as duas pontas e, em 3D, percorra os planos vizinhos. | Um encontro breve pode ser um cruzamento. Um trecho longo compartilhado pode indicar duplicação. |
| A linha está certa, mas a região invade a vizinha | Em 2D, ajuste **Direction guidance for object boundaries**. | A fronteira deve acompanhar o sinal. Esse ajuste preserva a trajetória e a largura estimada na máscara. |
| Há muitos pontos ou trechos curtos | Para manchas isoladas em 2D, aumente a área mínima. Para trajetórias curtas, aumente o comprimento mínimo. | Confira se os ramos curtos de interesse continuam presentes. |

**Como reduzir o tempo em 2D?** Se você quer medir a largura e o comprimento de cada fibra, pode desativar **Calculate image-based FFT orientation?**. Remova também as etapas de **SaveImages** que dependem da FFT. Se precisar da orientação global, mantenha a opção ativa. O plugin calcula as medidas na hora e normalmente desenha cada gráfico no primeiro uso. Se a cópia da imagem e o espectro juntos passarem de 64 MiB, o plugin desenha o relatório imediatamente para liberar esses dados. Cronometre o pipeline inteiro, incluindo a gravação. Ao reduzir a resolução, duas fibras próximas podem se tornar indistinguíveis. [Tempos e verificações](../VALIDATION.md#português)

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

### Duas trajetórias podem ter a mesma contagem e comprimentos diferentes

No [comparador local](../examples/Checks/Inspect.html), abra **Paralelas**. Nos dois painéis há dois objetos, mas uma das linhas termina cedo. O que aconteceria se comparássemos a média de comprimento de duas condições com esse erro em apenas uma delas?

Ative **Show advanced settings?**. Analise uma cópia do pipeline, mantenha o mesmo campo e altere uma opção por vez. Se usar **Within objects**, examine as bordas do objeto pai. Uma fibra que atravessa essa borda pode ser medida como dois fragmentos. [Reproduza os exemplos](../examples/Checks/README.md).

| O que você observa | Opção a testar | O que conferir na imagem original |
|---|---|---|
| Uma linha vira na direção da outra em um X | **Reassess four-arm junctions?** | Siga cada braço antes e depois do contato. Um Y pode ser uma ramificação real. Filtre `Fiber_JunctionRefined` igual a 1 para revisar os traçados alterados. |
| Uma das paralelas termina cedo | **Separate parallel ridges with a valley?** | Procure dois máximos separados por uma faixa mais escura em várias seções transversais. Uma estrutura oca também pode produzir esse perfil. Inspecione `Fiber_ValleyRefined` igual a 1. |
| Duas pontas alinhadas têm sinal fraco entre elas | **Link tips across weak signal?** | Confira uma lacuna verdadeira no mesmo campo. O desfoque pode fazer duas pontas independentes parecerem contínuas. Ordene por `Fiber_InferredLength`. |
| O sinal diminui progressivamente com Z | **Compensate for contrast loss with depth?** | Compare planos rasos e profundos com um controle de marcação uniforme, se disponível. Uma mudança na quantidade de fluoróforo ao longo de Z pode ter origem biológica. |

**Onde aparecem os controles?** Em 2D, pontas e cruzamentos precisam da imagem de intensidade. A separação de paralelas requer **Ridge hysteresis** ou **Ridge + contact check**. Em 3D, use **Sato + ridge hysteresis** ou **Sato + continuity**. Uma opção ativa continua visível ao recolher os ajustes avançados. Ao mudar o método e voltar, confira as opções que ficaram salvas.

**O que entra no comprimento?** Em 2D, `Fiber_CenterlineLength` acompanha o traçado inteiro. Quando há uma ligação, `Fiber_ObservedLength` soma os arcos observados e `Fiber_InferredLength` mede o conector, em px. Só a parte observada conta para o comprimento mínimo. Uma ligação aceita pode dar o mesmo identificador a duas regiões desconectadas, sem criar pixels entre elas. Para análises que exigem um objeto conexo, mantenha a ligação desligada. Para medir comprimento diretamente sustentado pelo sinal, use a coluna observada e relate a fração inferida à parte.

**Largura e intensidade.** Com o teste de paralelas, `Fiber_AssignedWidthMean` estima a largura na região exclusiva de cada objeto. É o dobro da distância média até o exterior dessa região, nos pontos do eixo que pertencem ao objeto. A largura da máscara inteira pode incluir a fibra vizinha. A intensidade vem dos pixels ou voxels originais. Se a fronteira do objeto mudar, os valores integrados também podem mudar.

**Como conferir a compensação em Z?** A detecção reduz a contribuição das regiões mais brilhantes em direção ao extremo mais fraco sustentado pelos dados. Se o fundo apresentar uma deriva consistente acima da variação do ruído, a detecção também desconta essa deriva. `Fiber3D_DepthLogSlopePerUm` é a inclinação do logaritmo do contraste por µm. Um valor negativo indica perda no sentido crescente de Z. Zero indica que o algoritmo se absteve. `Fiber3D_DepthBackgroundRange` indica a amplitude do deslocamento aplicado ao fundo nas unidades de intensidade da imagem. O ajuste é estimado por região de análise e repetido nos objetos associados. Essas linhas não constituem réplicas independentes.

Os marcadores de revisão registram decisões do algoritmo. Para verificar a identidade de uma fibra, compare suas extremidades e a continuidade ao longo do trajeto. Guarde o pipeline e informe quais verificações estavam ativas, inclusive quando a contagem final parecer correta.

## 6. Escolha a medida para sua pergunta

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

**[Compare 12 resultados na mesma imagem anotada](assets/Compare.html)**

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

## 7. Interprete a orientação e o alinhamento

Imagine duas populações do mesmo tamanho. Uma é horizontal e a outra é vertical. O alinhamento global pode ficar próximo de zero, embora cada população seja bem organizada. Antes de concluir que houve perda de organização, examine a distribuição dos ângulos.

**Fibras individuais em 2D.** `Fiber_Orientation` descreve o eixo principal da trajetória. A horizontal corresponde a 0°, a vertical a 90° e o eixo Y cresce para baixo. Como uma fibra não tem uma ponta inicial biológica definida, 0° e 180° representam o mesmo eixo. `FiberSummary_AlignmentCoefficient` dá o mesmo peso a cada orientação válida. O valor se aproxima de 1 quando os eixos concordam. Se as direções se anularem, a média axial e `FiberSummary_OrientationSD` ficam indefinidas.

**Imagem em 2D.** A transformada rápida de Fourier (FFT) estima a orientação a partir da distribuição de potência do sinal original. A linha vermelha do gráfico marca a média axial ponderada. A barra mais alta pode estar em outro ângulo. Nos três testes da seção 2, `FiberFFT_Orientation` foi 58,05° e `FiberFFT_Alignment` foi 0,530. A segmentação mudou, mas a imagem analisada pela FFT permaneceu a mesma.

A FFT começa desligada em um módulo novo e está ligada nos exemplos 2D. A faixa inicial é 0,02 a 0,45 ciclos por pixel. Aumentar **FFT minimum frequency** reduz a contribuição de variações largas de fundo. Reduzir **FFT maximum frequency** exclui detalhes finos e parte do ruído. Em **Within objects**, as medidas por região são exportadas separadamente. `FiberFFTReport` e `FiberFFTDistribution` continuam mostrando o campo inteiro. Bordas de máscaras podem influenciar a orientação.

**Trajetórias em 3D.** `Fiber3D_Azimuth_deg` indica a direção do eixo projetado em XY. `Fiber3D_Inclination_deg` mede a inclinação com sinal em relação a esse plano. Uma fibra paralela a Z tem inclinação de 90° e azimute indefinido. Uma única direção resume a trajetória inteira, mesmo quando ela faz uma curva. Evite calcular a média aritmética dos azimutes.

## 8. Entenda o processamento e registre a análise

### Como a pré-análise escolhe a escala

Em 2D, o módulo procura perfis de cristas claras nas duas direções da grade. Examina os flancos, o contraste e o suporte ao longo da fibra. Corrige a inclinação local ao medir a seção transversal. Em 3D, seleciona pontos em planos XY adquiridos, estima a direção local em coordenadas físicas e mede a largura lateral perpendicular à direção projetada. Agrupa os perfis válidos do volume sem interpolar novos planos em Z.

Para um eixo aproximadamente paralelo a Z, não há uma direção lateral preferencial. Com pixels quadrados, o módulo exige duas larguras válidas, uma em X e outra em Y, e usa a média geométrica delas. Com amostragem lateral desigual, usa a direção mais bem amostrada. Em volumes densos, a seleção de perfis percorre a distribuição de contrastes para evitar que as primeiras fatias dominem a estimativa.

A conversão entre largura aparente e escala depende do detector. **Ridge** mantém o limite inferior de 1 px. O limite superior é o terceiro quartil multiplicado por √(2/ln 2), arredondado para cima. A regra aproxima a resposta a uma crista gaussiana após o realce do contraste pela raiz quadrada. **Coherence** e **Oriented tracks** usam a mediana como centro geométrico, respeitando o piso de 1 px. A sugestão em 2D utiliza até quatro escalas quando o método admite escalas.

Em 3D, se o intervalo entre os quartis tocar a faixa de 0,5 a 2 µm, o algoritmo mantém essa faixa e a amplia para incluir os quartis que estiverem fora. Caso contrário, procura incluir os quartis e a faixa entre metade e o dobro da mediana. A maior dimensão lateral do pixel limita a menor escala quando há suporte. Essas regras definem uma busca para o detector. O diâmetro físico exigiria informação adicional sobre a aquisição e a estrutura.

**Oriented tracks · 2D**

O modo usa um banco de filtros direcionais gaussianos com larguras e comprimento definidos pelo usuário. Ele preserva máximos angulares distintos no mesmo pixel, liga vizinhos recíprocos e busca o conjunto de ligações compatíveis de maior peso em cada grupo pequeno. Em empates exatos, conserva só as ligações comuns a todas as soluções ótimas. Verifica as extremidades e o contraste transversal na imagem normalizada. Um vale visível pode separar duas fibras paralelas. O detector não mede a função de espalhamento do microscópio e não recupera detalhe abaixo da resolução.


### Como os modos com Sato produzem as medidas

1. **Selecionar o sinal.** O módulo considera a máscara válida e exclui valores não finitos. Em **Within objects**, processa cada região separadamente. Conserva o sinal de entrada para medir intensidade.
2. **Realçar e segmentar.** O filtro de Sato destaca estruturas alongadas nas larguras escolhidas. O limiar define a máscara. Em 2D, o fechamento e o filtro de área podem modificar a conexão entre os ramos. Uma máscara fornecida pelo usuário substitui a limiarização.
3. **Traçar os caminhos.** Em 2D, máximos de distância ao fundo fornecem pontos de partida. As trajetórias avançam nas duas direções, seguindo o interior da máscara. Em 3D, o módulo extrai linhas centrais, organiza os ramos em um grafo e avalia a continuidade usando o espaçamento físico entre voxels. Em algumas reconexões e no traçado alternativo em 3D, o algoritmo de Dijkstra procura o caminho de menor custo dentro da máscara permitida. O custo de cada passo é seu comprimento multiplicado pela média dos custos nas duas extremidades. Em 3D, o comprimento considera o espaçamento de cada eixo. Quando há empate, o algoritmo segue uma ordem fixa que pode diferir da usada em versões anteriores. Inspecione a linha central nas bifurcações simétricas.
4. **Resolver encontros.** Nos encontros de baixo ângulo, o modo Ridge examina as extremidades e procura um vale de intensidade persistente entre duas cristas. Quando o vale se mantém, o módulo procura preservar o lado de cada fibra. Sem um vale resolvido, a geometria, o brilho e a profundidade podem sustentar uma hipótese de cruzamento. Acompanhe esse trecho nos planos vizinhos. Em dobras em U com uma ponta truncada, o módulo também compara outras orientações da mesma máscara e só aceita uma linha que preserve o caminho anterior e cubra a máscara dentro da largura prevista.
5. **Dividir e medir.** Depois de filtrar por comprimento, as linhas aceitas orientam a divisão da máscara. A distância e as mudanças de intensidade influenciam a fronteira. Em 2D, a direção local também contribui. Um ramo curto rejeitado pode deixar pixels atribuídos à região vizinha se ambos estiverem conectados.

### Dois casos para conferir na imagem original

**Por que uma fibra fraca aparece e outra, igualmente fraca, fica de fora?** Na histerese direcional em 2D, o limiar mais alto identifica possíveis pontos de partida. O mais baixo permite continuar o traçado pelo sinal fraco quando a direção é compatível. Um trecho ligado a uma fibra brilhante pode entrar na máscara enquanto uma fibra isolada com o mesmo brilho fica de fora. Confira as duas situações se o tratamento alterar a intensidade da marcação.

**Como dividir duas fibras curvas que se tocam?** Imagine uma fibra em U. Seu centro geométrico pode cair no espaço vazio entre os braços. Por isso, o módulo usa as linhas centrais inteiras para dividir a região. Se duas linhas parecem seguir juntas, examine a intensidade de lado a lado em vários pontos. Um vale persistente entre dois picos favorece a interpretação de duas fibras. Se o sinal saturar, talvez não seja possível distingui-las.

### Antes de analisar o lote

Registre a origem da faixa, as larguras escolhidas, a calibração e a frequência de retorno ao padrão. Em uma comparação entre tratamentos, estime também o efeito da análise com uma faixa comum. Se a conclusão depender dessa escolha, relate a sensibilidade.

Repita a inspeção em campos representativos de cada grupo, incluindo os de menor sinal. Salve o pipeline `.cppipe`, a calibração, o canal, o pré-processamento e exemplos das sobreposições. Registre os casos ambíguos. Mantenha os critérios de análise comparáveis entre os grupos.

Se o grupo tratado parecer ter fibras mais curtas, volte às regiões de sinal fraco. Se uma trajetória termina onde a intensidade cai e outra começa logo adiante, a fragmentação ainda pode explicar o resultado. Verifique essas interrupções antes de atribuir o encurtamento ao tratamento.

### Como citar os modos de histerese

Ao descrever a análise, informe **IdentifyFibers 2.0.0rc1**, a dimensão da imagem e o nome exato da opção. Os nomes abaixo identificam combinações de etapas específicas deste plugin.

Mário Costa Cruz e colaboradores. *IdentifyFibers* (2.0.0rc1). [CITATION.cff](../CITATION.cff).

Em 2D, nos modos Ridge e Directional hysteresis, o plugin aplica o critério de **Otsu (1979)** às respostas positivas do filtro de Sato. Quando há respostas abaixo do primeiro corte, aplica Otsu novamente a esse subconjunto para obter o limiar inferior. **Canny (1986)** descreveu o uso de dois limiares para acompanhar bordas. **Steger (1998, seção 3.1)** descreveu como ligar pontos de uma linha considerando a direção local. Esses trabalhos são antecedentes metodológicos. As regras de seleção e ligação das fibras são próprias do IdentifyFibers.

- **Ridge + transverse support** combina a máscara inicial de cristas com uma avaliação da direção e da curvatura transversal da intensidade. O rastreamento recebe os componentes sustentados pelo sinal. Um vale persistente pode separar duas cristas.
- **Sato + continuity** conserva a máscara de suporte de Ridge. Ao avaliar interrupções, considera o espaçamento físico dos voxels para estimar a direção da curva. Em pares candidatos, usa as posições dos picos em seções alternadas para verificar no sinal original se há evidência de dois máximos nas seções intermediárias. Essa comparação é interna ao algoritmo e não constitui validação independente.
- **Coherence hysteresis** em 2D pondera o realce de Sato pelo contraste local e pela anisotropia do tensor de estrutura dos gradientes. O método de Otsu divide a resposta combinada na área de análise. Uma nova divisão acima desse corte seleciona as sementes. Outra divisão abaixo do limiar das sementes define o limite de propagação quando há variação de sinal. O módulo expande os trechos conectados às sementes e compara o centro com as laterais ao longo de cada trajeto. Essa combinação foi desenvolvida para o IdentifyFibers.
- **Directional hysteresis** em 2D aceita trechos fracos conectados a um sinal forte por passos compatíveis com a direção local da fibra.
- **Ridge hysteresis** em 2D também examina o perfil de intensidade da imagem de entrada. Se há um vale entre duas cristas, o módulo restringe o crescimento da máscara para evitar que esse vale seja preenchido.
- **Sato + hysteresis** em 3D usa os 26 vizinhos de cada voxel para propagar a máscara, sem exigir alinhamento local nessa etapa. **Sato + ridge hysteresis** também avalia o contraste local e o espaçamento físico ao procurar trechos fracos ou cristas vizinhas.

### Referências

O IdentifyFibers 2.0.0rc1 é uma implementação independente em Python que combina o realce de Sato com o rastreamento inspirado no FIRE (*Fiber Extraction*). O método original fundamenta a estratégia de rastreamento. A equivalência numérica com o CT-FIRE não foi estabelecida.

- Stein AM, Vader DA, Jawerth LM, Weitz DA, Sander LM (2008). [An algorithm for extracting the network geometry of three-dimensional collagen gels](https://doi.org/10.1111/j.1365-2818.2008.02141.x). *Journal of Microscopy*, 232, 463–475.
- Sato Y et al. (1998). [Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images](https://doi.org/10.1016/S1361-8415%2898%2980009-1). *Medical Image Analysis*, 2, 143–168.
- Otsu N (1979). [A Threshold Selection Method from Gray-Level Histograms](https://doi.org/10.1109/TSMC.1979.4310076). *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62–66.
- Canny J (1986). [A Computational Approach to Edge Detection](https://doi.org/10.1109/TPAMI.1986.4767851). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 8(6), 679–698.
- Steger C (1998). [An Unbiased Detector of Curvilinear Structures](https://doi.org/10.1109/34.659930). *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 20(2), 113–125.

[Validação e limites](../VALIDATION.md#português) · [Créditos](../NOTICE.txt) · [Licença do FIRE](../LICENSE_FIRE.txt)

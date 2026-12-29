# Use uma região ou uma máscara

**PT** · [ES](es-masks.md) · [EN](en-masks.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/masks/)

Em uma imagem em tons de cinza, a pré-análise estima uma faixa comum para o campo, respeitando a máscara e a área dos objetos selecionados. Na extração, cada região elegível pode ter um limiar próprio. Uma máscara binária ou um mapa de probabilidades fornecido como fonte de segmentação dispensa a pré-análise.

**Quero medir as fibras dentro de cada região de tecido.** Em **Analyze fibers in**, selecione **Within objects** e escolha os objetos que delimitam as regiões em **Select parent objects**. Eles precisam estar definidos antes do IdentifyFibers e não podem se sobrepor. Uma fibra que atravessa duas regiões pode contribuir com um segmento em cada uma. Para seguir a fibra pelo campo, use **Entire image**.

**Já tenho uma máscara binária.** Mantenha a imagem em tons de cinza como entrada para medir a intensidade e forneça a máscara no campo separado. Confira se as imagens têm o mesmo tamanho e estão alinhadas.

| Modo | O que acontece com a máscara |
|---|---|
| **CellProfiler binary image** em 2D | A máscara define o primeiro plano. O fechamento e o filtro de área continuam ativos. Use raio 0 e área mínima 1 px² para evitar essas duas alterações. O realce Sato continua disponível para inspeção. |
| **CellProfiler binary volume** em 3D | A máscara precisa ter o mesmo espaçamento da pilha. O módulo pula o realce e não produz `FiberEnhanced`. A largura máxima ainda ajuda a estimar a direção nos encontros entre fibras. |

### Localize as fibras em um mapa e meça o sinal original

**Para que serve o mapa de probabilidade?** O mapa fornece valores de 0 a 1 na mesma grade da imagem. O IdentifyFibers aplica o limiar ao mapa e mede a intensidade no canal original. O plugin não ajusta nem executa modelos preditivos. Se você utilizou um modelo externo, registre-o separadamente.

Um classificador pode reconhecer uma fibra tênue mesmo quando a intensidade varia ao longo dela. Para preservar essa variação, selecione a imagem original em **Select the input fiber image**. Carregue um segundo canal com a probabilidade de cada pixel ou voxel pertencer a uma fibra. Em **Fiber probability map**, escolha esse canal e defina **Minimum foreground probability**. Confira o [exemplo em 2D ou 3D](../../examples/Workflow11/README.md#português).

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

---

[Calibração 3D](pt-3d.md) · [Solução de problemas →](pt-troubleshoot.md)

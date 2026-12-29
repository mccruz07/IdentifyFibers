# Entenda o processamento e registre a análise

**PT** · [ES](es-methods.md) · [EN](en-methods.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/methods/)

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



**[Como citar](pt-cite.md)**

---

[Orientação e FFT](pt-orientation.md) · [Como citar →](pt-cite.md)

# Processamento

[Visão geral](pt-home.md)　/　**Português** · [Español](es-methods.md) · [English](en-methods.md)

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

[Orientação e FFT](pt-orientation.md) · [Visão geral](pt-home.md) · [Como citar](pt-cite.md)

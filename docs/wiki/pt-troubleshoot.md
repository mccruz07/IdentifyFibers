# Corrija o problema que você vê

**PT** · [ES](es-troubleshoot.md) · [EN](en-troubleshoot.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/troubleshoot/)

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

**Como reduzir o tempo em 2D?** Se você quer medir a largura e o comprimento de cada fibra, pode desativar **Calculate image-based FFT orientation?**. Remova também as etapas de **SaveImages** que dependem da FFT. Se precisar da orientação global, mantenha a opção ativa. O plugin calcula as medidas na hora e normalmente desenha cada gráfico no primeiro uso. Se a cópia da imagem e o espectro juntos passarem de 64 MiB, o plugin desenha o relatório imediatamente para liberar esses dados. Cronometre o pipeline inteiro, incluindo a gravação. Ao reduzir a resolução, duas fibras próximas podem se tornar indistinguíveis. [Tempos e verificações](../../VALIDATION.md#português)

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

No [comparador local](../../examples/Checks/Inspect.html), abra **Paralelas**. Nos dois painéis há dois objetos, mas uma das linhas termina cedo. O que aconteceria se comparássemos a média de comprimento de duas condições com esse erro em apenas uma delas?

Ative **Show advanced settings?**. Analise uma cópia do pipeline, mantenha o mesmo campo e altere uma opção por vez. Se usar **Within objects**, examine as bordas do objeto pai. Uma fibra que atravessa essa borda pode ser medida como dois fragmentos. [Reproduza os exemplos](../../examples/Checks/README.md).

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

---

[Regiões e máscaras](pt-masks.md) · [Medidas e CSV →](pt-metrics.md)

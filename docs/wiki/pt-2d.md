# Escolha a escala e o limiar em 2D

**PT** · [ES](es-2d.md) · [EN](en-2d.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/2d/)

**Antes de processar recortes pequenos**, teste uma referência com mais fibras isoladas na mesma escala. Em 12.641 recortes de pele por geração de segundo harmônico, só 22,2% tiveram suporte. A sobreposição com a área anotada diminuiu com o ajuste automático. Analise as imagens completas quando disponíveis e avalie a transferência da faixa para os recortes.

**Observe as bordas.** Em três campos de colágeno da UW–LOCI, dividimos as mesmas imagens em recortes sem sobreposição. A pré-análise encontrou perfis suficientes em 24 de 24 recortes de 128 × 128 px e em 54 de 96 recortes de 64 × 64 px. Mesmo com a faixa do campo inteiro, a concordância dos eixos com a anotação diminuiu nos recortes menores. Se a fibra atravessa a região que você quer estudar, preserve o entorno durante o traçado. Registre como vai tratar os objetos que cruzam a borda.

Confira os círculos em várias fibras isoladas no canal utilizado para a análise. Se caírem principalmente em feixes espessos ou pontos brilhantes, meça algumas fibras transversalmente. Por exemplo, se tiverem de 2 a 5 px de largura, teste esse intervalo em **Fixed widths**.

![A largura é medida de um lado ao outro. A trajetória segue a curva. Um cruzamento curto difere de um trecho compartilhado](../assets/geometry.pt-BR.svg)

**[Compare os traçados](pt-compare.md)**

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

[Oriented tracks](../../examples/Tracks/README.md)

**O que fazer quando um traçado troca de fibra no cruzamento?** Abra **IRM_Oriented.cppipe** e adicione apenas o TIFF já invertido de **examples/IRM/input**. Em outro diretório, rode **IRM_Coherence.cppipe** sobre o mesmo campo. Na referência em Linux, os dois modos produziram 80 e 71 objetos, respectivamente, para 65 máscaras. Essas contagens servem para verificar a instalação. Siga as duas pontas de um microtúbulo para avaliar sua identidade.

Em **Threshold method**, escolha **Oriented tracks**. Meça a largura perpendicularmente a uma fibra isolada. Aumentar as larguras favorece estruturas espessas e pode fundir vizinhas. Em **Minimum fiber length**, um valor alto também alonga o filtro e pode eliminar curvas. Reduza o valor para procurar fibras curtas e confira se surgiram fragmentos. Use **Maximum crossing deflection** para limitar mudanças de direção. Aumente com cuidado se os eixos pararem em curvas. Ajuste um valor por vez e confirme em outras imagens.

Em **Show advanced settings**, ative **Create a 2D tracing review image?**. O branco indica posições compartilhadas por eixos. A área de cada pixel continua atribuída a um objeto. **Fiber_SharedCenterPixels** conta as posições distintas que cada eixo aceito compartilha com outros. **FiberEvidence_CrowdedGroups** conta grupos com mais de 16 pontas em competição para os quais o programa evitou uma união. Zero não garante identidades corretas.

**O fundo granular está cheio de trajetórias curtas?** Experimente **Coherence hysteresis** quando houver filamentos claros e isolados. Antes e depois da mudança, siga uma fibra curta e duas fibras vizinhas. O método funcionou bem nas [imagens invertidas de microtúbulos](../../examples/IRM/README.md). Em redes de colágeno e actina, deixou de reconhecer muitos trechos anotados. Uma queda na contagem pode decorrer tanto da retirada do fundo quanto da perda de fibras.

Nesse modo, **Minimum fiber length** também determina a escala da estimativa do fundo e o intervalo usado para estimar a direção. Ao alterá-lo, o contorno de uma fibra mantida pode mudar. As medidas de intensidade usam a imagem de entrada. Se você inverter a imagem, medirá o sinal invertido.

**Manual** usa um corte no realce normalizado de 0 a 1, inicialmente 0,15. **Percentile** usa a posição na distribuição do realce, inicialmente o percentil 75. Valores maiores tornam a seleção mais restritiva. O percentil 75 não significa que 75% das fibras serão mantidas.

### Como conferir um contato em 2D

Se dois feixes de colágeno se tocam, a máscara pode parecer correta mesmo que o traçado de um termine no outro. Escolha duas extremidades antes do contato e siga cada uma até o lado oposto. Compare a imagem original, as linhas centrais e as regiões. Em uma projeção, fibras em profundidades diferentes podem parecer unidas.

Execute **Ridge hysteresis** e guarde o resultado. Em uma cópia do pipeline, selecione **Threshold method → Ridge + contact check**, mantendo os outros parâmetros. O plugin avalia se há quatro braços e dois perfis de intensidade distinguíveis ao longo do contato. Se houver evidência suficiente, refaz os trajetos dentro da máscara. Confira as extremidades novamente. Os números dos objetos podem mudar entre as análises.

- **Fiber_ContactRefined** vale 1 para um trajeto refeito. O valor 0 também ocorre quando faltou informação para resolver o contato.
- **Fiber_SharedCenterlineFraction** divide a quantidade de pixels distintos da linha central visitados também por outra fibra pelo total de pixels distintos da própria linha. A análise é local ao objeto parental. Um cruzamento real pode dar um valor positivo. Trajetos paralelos podem trocar de identidade sem compartilhar pixels.

As opções **Ridge + contact check** e **Ridge + transverse support** exportam as duas colunas. Use-as para orientar a revisão visual. Excluir todas as fibras marcadas pode eliminar cruzamentos verdadeiros. Para comparar grupos, registre o método e mantenha os mesmos critérios de análise.

Abra o [exemplo de contato](../../examples/Contact/README.md) e compare o caso em que as fibras ainda são distinguíveis com aquele em que os sinais coincidem.

### Quando o perfil transversal pode separar duas fibras

Imagine duas fibras de colágeno que seguem lado a lado. Percorra a imagem original com o olhar no sentido perpendicular ao feixe. Há dois máximos com uma queda de sinal entre eles? Se essa queda reaparecer em cortes próximos, use uma cópia do pipeline para testar [Ridge + transverse support](../../demo/Fiber2D_transverse.cppipe) em **Threshold method**. Mantenha a largura, o fator de correção e o comprimento mínimo constantes. Observe se as duas linhas chegam às pontas esperadas e se cada linha continua dentro do próprio objeto.

Compare também uma fibra fina e pouco brilhante. O mesmo critério que reconhece o vale pode afinar a máscara e fazer desaparecer a fibra mais fraca. Em campos de actina, a recuperação dos dois rótulos caiu. Se sua pergunta é quanto tecido está ocupado por fibras, meça a concordância de área em regiões anotadas antes de escolher o modo.

Na imagem 2D que acompanha o plugin, **Ridge hysteresis** encontra 225 objetos e a opção transversal encontra 224. A proximidade dessas contagens não garante que as regiões sejam iguais. [Compare as regiões e suas linhas centrais](../../tools/COMPARE.md#português).

---

[Pré-análise](pt-preanalysis.md) · [Comparar métodos →](pt-compare.md)

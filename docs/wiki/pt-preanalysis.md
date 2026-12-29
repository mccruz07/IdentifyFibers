# Pré-análise

**PT** · [ES](es-preanalysis.md) · [EN](en-preanalysis.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/preanalysis/)

O IdentifyFibers mede a largura aparente em perfis que atravessam as fibras. Confira os locais amostrados antes de usar a mesma faixa em todo o lote.

### De onde veio a faixa de larguras?

Abra [Preview.cppipe](../../examples/QuickStart/2D/Preview.cppipe) com [Field.tif](../../examples/QuickStart/2D/input/Field.tif). O módulo **Measurement → EstimateFiberWidths** mede perfis sem traçar fibras. É opcional. O próprio **IdentifyFibers** já faz essa estimativa quando você seleciona a opção automática.

![Três fibras e os locais dos perfis marcados com círculos. O gráfico mostra a distribuição das larguras](../assets/preview2d.png)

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

**EstimateFiberWidths** não muda outro módulo. Se preferir copiar a sugestão da prévia manualmente, escolha o mesmo detector e use os valores sem arredondamento de `Image.csv`. Veja os [oito testes com imagens simuladas](../../examples/QuickStart/README.md).

Se não houver perfis suficientes, confira `FiberSetup_Fallback` no `Image.csv`. O valor 1 indica que o módulo usou os limites de reserva. Examine o canal e a região antes de aceitar a medida.

### Prévia de um volume com duas fibras simuladas

Para repetir o exemplo, use apenas o volume abaixo com o pipeline de prévia 3D. Neste arquivo, X = 0,50 µm, Y = 0,25 µm e Z = 0,80 µm. Mantenha a entrada direta dos três espaçamentos. Em outra aquisição, use as dimensões dos seus próprios voxels.

[Preview.cppipe](../../examples/QuickStart/3D/Preview.cppipe) · [Field.ome.tif](../../examples/QuickStart/3D/input/Field.ome.tif)

![Prévia de um volume com duas fibras simuladas](../assets/preview3d.png)

---

[Primeiros passos](pt-start.md) · [Segmentação 2D →](pt-2d.md)

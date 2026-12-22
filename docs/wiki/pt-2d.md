# Segmentação 2D

[Visão geral](pt-home.md)　/　**Português** · [Español](es-2d.md) · [English](en-2d.md)

Na imagem original, meça a largura perpendicularmente ao eixo de várias fibras isoladas. Se as fibras de interesse têm de 2 a 5 px de espessura, experimente esse intervalo. Medir a largura do feixe inteiro pode dificultar a separação das fibras que o compõem.

![A largura é medida de um lado ao outro. A trajetória segue a curva. Um cruzamento curto difere de um trecho compartilhado](../assets/geometry.pt-BR.svg)

### Comece com quatro ajustes

Os valores abaixo são os padrões de um módulo novo. Os parâmetros de largura orientam o realce. Uma fibra pode ter largura medida fora desse intervalo.

| Controle | Padrão | O que muda quando você ajusta |
|---|---:|---|
| **Minimum expected fiber width** | 1 px | Aumentar reduz a influência das estruturas finas. Diminuir pode recuperá-las, junto com ruído. Abaixo de 1 px, a escala mais fina do filtro permanece igual. |
| **Maximum expected fiber width** | 8 px | Aumentar favorece estruturas largas e pode fundir vizinhas. Diminuir ajuda a preservar a separação, mas pode perder fibras grossas. |
| **Threshold correction factor** | 1 | Diminuir inclui trechos fracos e mais fundo. Aumentar exclui fundo e pode encurtar as pontas. Examine os dois efeitos. |
| **Minimum fiber length** | 15 px | Aumentar elimina trajetórias curtas, inclusive ramos reais. Diminuir retém fragmentos. Esse filtro é aplicado depois do traçado. |

### Quando trocar o método

Comece com **Otsu** em **Threshold method**. Se o fundo entrar na máscara, compare com **Li**. Se você vê a fibra atravessar um trecho fraco, experimente **Directional hysteresis**. Se houver duas cristas próximas ou uma curva que perde sinal, compare com **Ridge hysteresis**. Nos dois modos de histerese, uma região forte pode sustentar a inclusão de sinal mais fraco. O fator de correção atua nos dois limiares. [Como citar os modos de histerese](pt-cite.md).

**Manual** usa um corte no realce normalizado de 0 a 1, inicialmente 0,15. **Percentile** usa a posição na distribuição do realce, inicialmente o percentil 75. Valores maiores tornam a seleção mais restritiva. O percentil 75 não significa que 75% das fibras serão mantidas.

[Primeiros passos](pt-start.md) · [Visão geral](pt-home.md) · [Comparar métodos](pt-compare.md)

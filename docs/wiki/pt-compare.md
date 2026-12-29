# Um exercício com a mesma imagem

**PT** · [ES](es-compare.md) · [EN](en-compare.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/compare/)

Para reproduzir esta tabela, use [2B_D9_ROI2.tif](../../tests/fixtures/2B_D9_ROI2.tif) com as larguras fixas dos três pipelines. O arquivo `Field.tif` do teste inicial contém fibras simuladas e produz outros valores. Compare [demo/Fiber2D_demo.cppipe](../../demo/Fiber2D_demo.cppipe), [demo/Fiber2D_hysteresis.cppipe](../../demo/Fiber2D_hysteresis.cppipe) e [demo/Fiber2D_ridge.cppipe](../../demo/Fiber2D_ridge.cppipe) em pastas de saída separadas.

| Método | Objetos | Comprimento médio | Cobertura |
|---|---:|---:|---:|
| Otsu | 105 | 45,502 px | 77,6% |
| Directional hysteresis | 221 | 48,094 px | 81,2% |
| Ridge hysteresis | 225 | 36,112 px | 65,7% |

**Siga a faixa que desce da esquerda para a direita.** Onde o traçado de Otsu se interrompe, há sinal na imagem original? Amplie a figura e compare o caminho que cada método seguiu.

![Compare o traçado da fibra diagonal nos três métodos de limiarização](../assets/compare.png)

*Os quatro painéis mostram o mesmo recorte. As cores distinguem trajetórias dentro de cada painel e podem mudar de um método para outro. A tabela resume o campo inteiro.*

Qual método você escolheria? Volte às três regiões marcadas. Com 225 objetos, você pode ter recuperado fibras que antes passavam despercebidas ou dividido fibras longas. Para decidir, siga cada linha entre as extremidades e observe se surgiram conexões através do fundo.

**Cobertura geométrica** é a porcentagem dos pixels do esqueleto da máscara que ficam a até 2 px de uma trajetória aceita. A máscara muda com o método, portanto a referência também muda. Duas trajetórias que trocam de identidade em um cruzamento podem ter cobertura alta. Veja `FiberUncoveredSkeleton` para localizar trechos a revisar. Os 2 px são uma tolerância de diagnóstico. Não definem uma distância mínima entre fibras.



### Comparar com anotações

O campo IRM_000 tem 65 máscaras de referência. Escolha o detector e a origem da faixa de larguras. Amplie um cruzamento e confira se a mesma linha segue até a extremidade esperada. Os dois painéis se movem juntos.

**[Abrir as 12 comparações](../assets/Compare.html)**


[Compare os traçados](https://mccruz07.github.io/IdentifyFibers/pt/compare/)

---

[Segmentação 2D](pt-2d.md) · [Calibração 3D →](pt-3d.md)

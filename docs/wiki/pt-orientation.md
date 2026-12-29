# Interprete a orientação e o alinhamento

**PT** · [ES](es-orientation.md) · [EN](en-orientation.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/orientation/)

Imagine duas populações do mesmo tamanho. Uma é horizontal e a outra é vertical. O alinhamento global pode ficar próximo de zero, embora cada população seja bem organizada. Antes de concluir que houve perda de organização, examine a distribuição dos ângulos.

**Fibras individuais em 2D.** `Fiber_Orientation` descreve o eixo principal da trajetória. A horizontal corresponde a 0°, a vertical a 90° e o eixo Y cresce para baixo. Como uma fibra não tem uma ponta inicial biológica definida, 0° e 180° representam o mesmo eixo. `FiberSummary_AlignmentCoefficient` dá o mesmo peso a cada orientação válida. O valor se aproxima de 1 quando os eixos concordam. Se as direções se anularem, a média axial e `FiberSummary_OrientationSD` ficam indefinidas.

**Imagem em 2D.** A transformada rápida de Fourier (FFT) estima a orientação a partir da distribuição de potência do sinal original. A linha vermelha do gráfico marca a média axial ponderada. A barra mais alta pode estar em outro ângulo. Nos três testes da seção 2, `FiberFFT_Orientation` foi 58,05° e `FiberFFT_Alignment` foi 0,530. A segmentação mudou, mas a imagem analisada pela FFT permaneceu a mesma.

A FFT começa desligada em um módulo novo e está ligada nos exemplos 2D. A faixa inicial é 0,02 a 0,45 ciclos por pixel. Aumentar **FFT minimum frequency** reduz a contribuição de variações largas de fundo. Reduzir **FFT maximum frequency** exclui detalhes finos e parte do ruído. Em **Within objects**, as medidas por região são exportadas separadamente. `FiberFFTReport` e `FiberFFTDistribution` continuam mostrando o campo inteiro. Bordas de máscaras podem influenciar a orientação.

**Trajetórias em 3D.** `Fiber3D_Azimuth_deg` indica a direção do eixo projetado em XY. `Fiber3D_Inclination_deg` mede a inclinação com sinal em relação a esse plano. Uma fibra paralela a Z tem inclinação de 90° e azimute indefinido. Uma única direção resume a trajetória inteira, mesmo quando ela faz uma curva. Evite calcular a média aritmética dos azimutes.

---

[Medidas e CSV](pt-metrics.md) · [Processamento →](pt-methods.md)

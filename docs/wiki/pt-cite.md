# Como citar os modos de histerese

**PT** · [ES](es-cite.md) · [EN](en-cite.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/cite/)

Ao descrever a análise, informe **IdentifyFibers 2.0.0rc1**, a dimensão da imagem e o nome exato da opção. Os nomes abaixo identificam combinações de etapas específicas deste plugin.

Mário Costa Cruz e colaboradores. *IdentifyFibers* (2.0.0rc1). [CITATION.cff](../../CITATION.cff).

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

[Validação e limites](../../VALIDATION.md#português) · [Créditos](../../NOTICE.txt) · [Licença do FIRE](../../LICENSE_FIRE.txt)


### O que registrar no método

Registre a versão do plugin e do CellProfiler, o canal, a dimensão, o espaçamento entre amostras, o detector e o comprimento mínimo. Indique a origem das larguras, a faixa aplicada e quantas imagens usaram a faixa de reserva. Guarde o pipeline junto dos arquivos CSV.

---

[Processamento](pt-methods.md) · [Privacidade →](pt-privacy.md)

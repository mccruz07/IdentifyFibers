# Visão geral

**PT** · [ES](es-home.md) · [EN](en-home.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/) · [Versões no GitHub](https://github.com/mccruz07/IdentifyFibers/releases)

Você quer saber se as fibras ficaram mais curtas depois de um tratamento. Na imagem tratada, a marcação também está mais fraca. Se o programa perder o sinal no meio de uma fibra, ele pode contar dois fragmentos curtos. **Como distinguir uma alteração na amostra de uma falha no traçado?**

Escolha uma fibra isolada, um trecho fraco e um cruzamento. Marque onde você espera encontrar as extremidades. Use esses mesmos três locais para avaliar cada ajuste. Os nomes em inglês neste manual são os que aparecem no CellProfiler 4.2.8.

Em um novo **IdentifyFibers**, selecione o canal e verifique o comprimento mínimo que responde à sua pergunta. **Estimate per image** mede a largura aparente em vários pontos do campo e escolhe uma faixa de filtros. Os métodos iniciais são **Ridge hysteresis** em 2D e **Sato + ridge hysteresis** em 3D.

Esta versão usa filtros de imagem, perfis de intensidade e regras geométricas. Funciona localmente com as bibliotecas do CellProfiler, sem modelos treinados, instalações adicionais ou MATLAB. Pode receber um mapa externo. Para uma análise sem aprendizado de máquina em todas as etapas, use o canal original ou uma máscara obtida por limiarização.

Esta candidata foi testada no CellProfiler 4.2.8 em Linux. As execuções nativas em Windows e macOS ainda precisam de confirmação. Os pipelines da versão 1.0.1 preservam o método e a faixa de larguras. Salve as alterações em outro arquivo.



- [Primeiros passos](pt-start.md)
- [Pré-análise](pt-preanalysis.md)
- [Segmentação 2D](pt-2d.md)
- [Comparar métodos](pt-compare.md)
- [Calibração 3D](pt-3d.md)
- [Regiões e máscaras](pt-masks.md)
- [Solução de problemas](pt-troubleshoot.md)
- [Medidas e CSV](pt-metrics.md)
- [Orientação e FFT](pt-orientation.md)
- [Processamento](pt-methods.md)
- [Como citar](pt-cite.md)
- [Privacidade](pt-privacy.md)

---

[Privacidade](pt-privacy.md) · [Primeiros passos →](pt-start.md)

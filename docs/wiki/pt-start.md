# Primeiros passos

[Visão geral](pt-home.md)　/　**Português** · [Español](es-start.md) · [English](en-start.md)

Você quer saber se as fibras ficaram mais curtas depois de um tratamento. Na imagem tratada, a marcação também está mais fraca. Se o programa perder o sinal no meio de uma fibra, ele pode contar dois fragmentos curtos. **Como distinguir uma alteração na amostra de uma falha no traçado?**

Escolha uma fibra isolada, um trecho fraco e um cruzamento. Marque onde você espera encontrar as extremidades. Use esses mesmos três locais para avaliar cada ajuste. Os nomes em inglês neste manual são os que aparecem no CellProfiler 4.2.8.

1. Extraia o pacote. Nas preferências do CellProfiler, selecione `active_plugins` como pasta de plugins. Mantenha `identifyfibers.py` e a pasta `identifyfibers_engine` juntos. Reinicie o programa.
2. Abra [demo/Fiber2D_demo.cppipe](../../demo/Fiber2D_demo.cppipe). Em **Images**, adicione apenas [tests/fixtures/2B_D9_ROI2.tif](../../tests/fixtures/2B_D9_ROI2.tif). Escolha uma pasta de saída vazia.
3. Entre em **Test Mode**. Ative a exibição do módulo **IdentifyFibers** e avance com **Step** até ver o resultado. Compare os três locais que você escolheu.
4. Saia do modo de teste e use **Analyze Images**. Abra `Image.csv` para ver o resumo e `Fibers.csv` para examinar cada trajetória. Neste exemplo, espere **105 objetos** e comprimento médio de **45,502 px**.

Para montar seu próprio pipeline, adicione **Object Processing → IdentifyFibers** depois de definir o canal em **NamesAndTypes**. Selecione um canal em tons de cinza com fibras claras sobre fundo escuro. Acrescente **ExportToSpreadsheet** para gerar tabelas e **SaveImages** para salvar as imagens que desejar.

### Leia a imagem antes de olhar a contagem

![Painel do CellProfiler com a imagem original, o realce, as regiões, as linhas centrais e as medidas](../assets/representative.png)

*Exemplo visual de outro campo.* A captura mostra 79 objetos com larguras esperadas de 1 a 4 px. O arquivo de demonstração acima usa outra imagem.

| Painel | Pergunta a fazer |
|---|---|
| **Input fiber image** | Onde a fibra começa e termina? Existe um intervalo escuro entre as vizinhas? |
| **Sato enhancement** | O realce mantém o trecho fraco? Duas fibras próximas viraram uma faixa única? |
| **Centerlines** | A linha colorida chega à ponta certa depois do cruzamento? |
| **Fiber regions** | A região acompanha a linha central ou inclui parte da vizinha? |

Uma linha central correta pode ter uma região mal delimitada. Isso afeta a intensidade atribuída à fibra, mesmo que o comprimento esteja correto. A contagem do painel considera toda a área analisada, inclusive o que está fora do zoom.

[Visão geral](pt-home.md) · [Segmentação 2D](pt-2d.md)

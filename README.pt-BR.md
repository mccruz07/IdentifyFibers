# IdentifyFibers 1.0.1

**Português** · [English](README.md) · [Español](README.es.md)

Meça trajetórias de fibras em imagens 2D e volumes 3D calibrados no **CellProfiler 4.2.8**. Para cada fibra aceita, o plugin usa a linha central para medir o percurso e uma região exclusiva para quantificar o sinal.

[Baixar somente o plugin](docs/downloads/IdentifyFibers-1.0.1-Plugin.zip) · [manual no GitHub](docs/manual.pt-BR.md) · [v1.0.1](RELEASE.md) · [CITATION.cff](CITATION.cff)

Esta versão usa filtros de imagem, perfis de intensidade e regras geométricas. Funciona localmente com as bibliotecas do CellProfiler, sem modelos treinados, instalações adicionais ou MATLAB. Pode receber um mapa externo. Para uma análise sem aprendizado de máquina em todas as etapas, use o canal original ou uma máscara obtida por limiarização.

**Manual navegável.** Depois de extrair o pacote completo, abra `docs/index.pt-BR.html` no navegador. Consulte também o [manual no GitHub](docs/manual.pt-BR.md).

![Exemplo de uma imagem de colágeno com as regiões coloridas, as linhas centrais e a tabela de medidas no CellProfiler](docs/assets/representative.png)

*Como ler a figura.* Escolha uma fibra na imagem original e siga a linha colorida em **Centerlines**. Para medir o comprimento, confira se ela chega às duas pontas. Para medir intensidade, confira em **Fiber regions** se a região inclui a fibra vizinha. A captura mostra outro campo, com 79 objetos. Os exemplos abaixo usam imagens diferentes.

## Instale o plugin

1. Extraia o ZIP. Na pasta `active_plugins`, mantenha juntos `identifyfibers.py` e o diretório completo `identifyfibers_engine`.
2. Nas preferências do CellProfiler, selecione essa pasta como **Plugins Directory** e reinicie o programa.
3. Procure **IdentifyFibers** em **Object Processing**. Se já usa outros plugins, copie os dois itens juntos para a pasta atual. Guarde a versão anterior em outro local.

## Faça um primeiro teste

Abra um dos pipelines e adicione **somente a imagem da mesma linha** ao módulo **Images**. Escolha uma pasta de saída vazia, confira a sobreposição em **Test Mode** e use **Analyze Images** para gerar os CSVs.

| Quero testar | Pipeline | Imagem | Resultado de referência |
|---|---|---|---|
| Uma imagem 2D | [Fiber2D_demo.cppipe](demo/Fiber2D_demo.cppipe) | [2B_D9_ROI2.tif](tests/fixtures/2B_D9_ROI2.tif) | 105 objetos, linha central média de 45,502 px em Linux |
| Duas fibras próximas | [Fiber2D_contact.cppipe](demo/Fiber2D_contact.cppipe) | [Approach.tif](examples/Contact/input/Approach.tif) | 2 trajetos refeitos |
| Uma pilha Z | [Fiber3D_demo.cppipe](demo/Fiber3D_demo.cppipe) | [fiber_phantom.ome.tif](demo/fiber_phantom.ome.tif) | 3 trajetórias de 19,25, 20,50 e 23,68 µm |

Esses valores ajudam a conferir a instalação. Antes de usar a sua imagem, meça a largura de uma fibra isolada. Em 3D, confira também o tamanho do pixel e a distância entre planos Z. A calibração da demonstração vale para a pilha de exemplo.

[Limiar em 2D](docs/manual.pt-BR.md#2-escolha-a-escala-e-o-limiar-em-2d) · [Calibração 3D](docs/manual.pt-BR.md#3-calibre-uma-pilha-z) · [Solução de problemas](docs/manual.pt-BR.md#5-corrija-o-problema-que-você-vê) · [Colunas do CSV](docs/manual.pt-BR.md#6-escolha-a-medida-para-sua-pergunta) · [Como citar os modos de histerese](docs/manual.pt-BR.md#como-citar-os-modos-de-histerese)

## Escolha o método

| Escolha o método | Comece com | Exemplo para inspecionar |
|---|---|---|
| Colágeno denso ou feixes | Ridge hysteresis | [2D](examples/Contact/README.md) |
| Fibras paralelas próximas | Ridge + transverse support | [Comparar](examples/Checks/README.md) |
| Microtúbulos esparsos ou cruzamentos | Coherence hysteresis · Oriented tracks | [IRM](examples/Tracks/README.md) |
| Curva com sinal fraco em uma pilha Z | Sato + ridge hysteresis · Sato + continuity | [3D](examples/Review3D/Inspect.html) |

Confira o sinal original em planos consecutivos. Duas linhas centrais podem se cruzar enquanto cada pixel rotulado pertence a uma única região. A identidade biológica de cada fibra ainda precisa ser conferida.

## Qual coluna devo usar?

| Pergunta | Imagem 2D | Volume 3D |
|---|---|---|
| Quanto mede a fibra acompanhando a curva? | `Fiber_CenterlineLength` em px | `Fiber3D_PathLength_um` em µm |
| Qual é a largura aparente média? | `Fiber_WidthMean` em px | `Fiber3D_ApparentWidth_um` em µm |
| Qual é o sinal médio da região? | `Fiber_IntensityMean` | `Fiber3D_IntensityMean` |

**Atenção ao campo `Fiber_Length`.** Ele mede o eixo maior da região 2D. Em uma fibra curva, esse valor pode diferir bastante do comprimento da trajetória. Quando um feixe aparece como uma única faixa brilhante, a imagem pode não revelar quantas fibras o compõem.

## Versão de referência

A versão do programa e a revisão dos parâmetros são números diferentes. A versão 1.0.1 utiliza a revisão 18. Retire as cópias antigas da pasta de plugins e salve o pipeline atualizado com outro nome. Use nomes de objetos e imagens de saída distintos em cada módulo. Uma alteração de nome ou de ordem dos módulos pode mudar os nomes das colunas de resumo.

Os cálculos são os mesmos da versão 1.0.1rc12. Documentamos a execução em Linux. Os testes nativos desta versão em macOS e Windows ainda estão pendentes. [VALIDATION.md](VALIDATION.md) · [Relatório](RELATORIO.md) · [CHANGELOG.md](CHANGELOG.md)

## Como citar

Informe a versão do plugin e do CellProfiler e a opção selecionada. Os modos com Sato utilizam rastreamento inspirado no FIRE. O detector alternativo Oriented tracks funciona em 2D. Para volumes, informe a calibração dos voxels.

IdentifyFibers contributors. *IdentifyFibers* (1.0.1). [CITATION.cff](CITATION.cff) · [FIRE](https://doi.org/10.1111/j.1365-2818.2008.02141.x) · [Sato](https://doi.org/10.1016/S1361-8415%2898%2980009-1)

[LICENSE](LICENSE) · [NOTICE](NOTICE.txt) · [LICENSE_FIRE](LICENSE_FIRE.txt)

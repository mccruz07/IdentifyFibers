# IdentifyFibers 1.0

**Português** · [English](README.md) · [Español](README.es.md)

Siga fibras em uma imagem de microscopia ou em uma pilha Z e meça o comprimento, a largura aparente, a orientação e a intensidade de cada objeto. O IdentifyFibers funciona no **CellProfiler 4.2.8** com as bibliotecas que já acompanham o programa. Combina o realce de Sato com um rastreamento inspirado no FIRE e dispensa MATLAB.

**[Wiki em português](docs/wiki/pt-home.md) · [Wiki en español](docs/wiki/es-home.md) · [Wiki in English](docs/wiki/en-home.md)**

Para usar a busca, comparar traçados e calcular o espaçamento 3D, abra `docs/index.html` no navegador depois de extrair o ZIP.

[Manual em português](docs/manual.pt-BR.md) · [English manual](docs/manual.en.md) · [Manual en español](docs/manual.es.md)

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
| Uma imagem 2D | [Fiber2D_demo.cppipe](demo/Fiber2D_demo.cppipe) | [2B_D9_ROI2.tif](tests/fixtures/2B_D9_ROI2.tif) | 105 objetos, comprimento médio de 45,502 px |
| Uma pilha Z | [Fiber3D_demo.cppipe](demo/Fiber3D_demo.cppipe) | [fiber_phantom.ome.tif](demo/fiber_phantom.ome.tif) | 3 trajetórias de 19,25, 20,50 e 23,68 µm |

Esses valores ajudam a conferir a instalação. Antes de usar a sua imagem, meça a largura de uma fibra isolada. Em 3D, confira também o tamanho do pixel e a distância entre planos Z. A calibração da demonstração vale para a pilha de exemplo.

[Limiar em 2D](docs/manual.pt-BR.md#2-escolha-a-escala-e-o-limiar-em-2d) · [Calibração 3D](docs/manual.pt-BR.md#3-calibre-uma-pilha-z) · [Solução de problemas](docs/manual.pt-BR.md#5-corrija-o-problema-que-você-vê) · [Colunas do CSV](docs/manual.pt-BR.md#6-escolha-a-medida-para-sua-pergunta) · [Como citar os modos de histerese](docs/manual.pt-BR.md#como-citar-os-modos-de-histerese)

## Qual coluna devo usar?

| Pergunta | Imagem 2D | Volume 3D |
|---|---|---|
| Quanto mede a fibra acompanhando a curva? | `Fiber_CenterlineLength` em px | `Fiber3D_PathLength_um` em µm |
| Qual é a largura aparente média? | `Fiber_WidthMean` em px | `Fiber3D_ApparentWidth_um` em µm |
| Qual é o sinal médio da região? | `Fiber_IntensityMean` | `Fiber3D_IntensityMean` |

**Atenção ao campo `Fiber_Length`.** Ele mede o eixo maior da região 2D. Em uma fibra curva, esse valor pode diferir bastante do comprimento da trajetória. Quando um feixe aparece como uma única faixa brilhante, a imagem pode não revelar quantas fibras o compõem.

## Ao atualizar

A versão 1.0 usa a revisão 16 do módulo e abre os pipelines anteriores. Confira a dimensão e a calibração e salve uma cópia. Para conferir a integridade dos arquivos, execute `python verify_package.py` na raiz do pacote.

[Ensaios e limites](VALIDATION.md#resultados-e-limites) · [Alterações](CHANGELOG.md) · [Créditos e referência do FIRE](NOTICE.txt) · [Licença BSD](LICENSE) · [Licença do FIRE](LICENSE_FIRE.txt)

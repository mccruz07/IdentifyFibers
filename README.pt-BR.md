# IdentifyFibers 2.0.0rc1

**Português** · [English](README.md) · [Español](README.es.md)

O **IdentifyFibers** mede o trajeto e a intensidade de fibras em imagens 2D e volumes 3D calibrados no **CellProfiler 4.2.8**. A versão 2 estima a faixa de larguras a partir do canal de microscopia. Você escolhe o menor comprimento que faz sentido para a sua pergunta biológica. O processamento é local, sem aprendizado de máquina e sem instalar bibliotecas.

**Pré-lançamento · Mário Costa Cruz e colaboradores · Microscopia para pesquisa**

[Versões no GitHub](https://github.com/mccruz07/IdentifyFibers/releases) · [SHA-256](SHA256SUMS.txt) · [Privacidade](docs/privacy.pt-BR.md) · [Manual](docs/manual.pt-BR.md) · [Notas da versão](RELEASE.md) · [CITATION.cff](CITATION.cff)

Escolha `2.0.0rc1` para testar a pré-análise ou `1.0.1` para usar a referência anterior. Em **Assets**, selecione o arquivo `-Plugin.zip` e confira o SHA-256 antes de extrair.

[Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/) · [Guia por tópicos no GitHub](docs/wiki/pt-home.md) · [Publicação no GitHub Pages](PUBLICAR.md)

Para consultar esta candidata antes da publicação, abra `docs/pt/index.html` no pacote completo. Em **Medidas e CSV**, selecione `Image.csv` para conferir as larguras usadas em cada campo. Os dados ficam no navegador.

No pacote compacto, abra `Start.html`.

**[Compare 12 resultados na mesma imagem anotada](docs/assets/Compare.html)**

![Três fibras simuladas. Os 57 círculos indicam perfis com largura aparente mediana de 7,24 pixels. O filtro usou a faixa de 1 a 13 pixels.](docs/assets/preview2d.png)

## Instale o plugin

1. Extraia o ZIP. Mantenha os arquivos `identifyfibers.py` e `estimatefiberwidths.py` junto da pasta `identifyfibers_engine` completa em `active_plugins`. Guarde a versão anterior em outra pasta.
2. Nas preferências do CellProfiler, selecione essa pasta em **Plugins Directory** e reinicie o programa.
3. Procure **IdentifyFibers** em **Object Processing**. O módulo opcional **EstimateFiberWidths** fica em **Measurement**.

## Teste em uma imagem

Abra [Run.cppipe](examples/QuickStart/2D/Run.cppipe). Em **Images**, adicione apenas [Field.tif](examples/QuickStart/2D/input/Field.tif). Escolha uma pasta de saída vazia. Em **Test Mode**, use **Step** até o IdentifyFibers. Espere **três trajetórias**. Saia do modo de teste e execute **Analyze Images** para gravar os arquivos CSV.

| Objetivo | Como fazer |
|---|---|
| Obter o primeiro resultado | Mantenha **Parameter setup → Estimate per image**. Escolha o canal e o comprimento mínimo. |
| Examinar onde o programa mediu | Teste [Preview.cppipe](examples/QuickStart/2D/Preview.cppipe) com a mesma imagem. Cada círculo marca um perfil transversal. |
| Comparar grupos com a mesma faixa | Execute o **IdentifyFibers** em um campo representativo no **Test Mode**, selecione de novo o módulo e clique em **Fix last estimate**. Salve uma cópia do pipeline e confira os dois grupos. |
| Testar um volume ou uma referência | Abra os [oito exemplos](examples/QuickStart/README.md). Em 3D, informe o espaçamento real dos voxels. |

Confira extremidades fracas, feixes e cruzamentos. Use `FiberSetup_Fallback` para localizar campos com amostragem insuficiente. A escolha da escala pode alterar quais fibras são detectadas. A largura aparente inclui o efeito do sistema óptico.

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

![Exemplo de uma imagem de colágeno com as regiões coloridas, as linhas centrais e a tabela de medidas no CellProfiler](docs/assets/representative.png)

*Como ler a figura.* Escolha uma fibra na imagem original e siga a linha colorida em **Centerlines**. Para medir o comprimento, confira se ela chega às duas pontas. Para medir intensidade, confira em **Fiber regions** se a região inclui a fibra vizinha. A captura mostra outro campo, com 79 objetos. Os exemplos abaixo usam imagens diferentes.

## Se você usava a versão 1.0.1

Esta é uma candidata para testes. A revisão 19 abre pipelines antigos em **Fixed widths** e preserva os ajustes anteriores. Para experimentar a pré-análise, escolha **Estimate per image** em uma entrada em tons de cinza e salve uma cópia do pipeline. Testamos a execução em Linux pela linha de comando. Faltam os testes nativos em macOS e Windows.

[VALIDATION.md](VALIDATION.md) · [RELATORIO.md](RELATORIO.md) · [CHANGELOG.md](CHANGELOG.md)

## Como citar

Informe a versão do plugin e do CellProfiler e a opção selecionada. Os modos com Sato utilizam rastreamento inspirado no FIRE. O detector alternativo Oriented tracks funciona em 2D. Para volumes, informe a calibração dos voxels.

Mário Costa Cruz e colaboradores. *IdentifyFibers* (2.0.0rc1). [CITATION.cff](CITATION.cff) · [FIRE](https://doi.org/10.1111/j.1365-2818.2008.02141.x) · [Sato](https://doi.org/10.1016/S1361-8415%2898%2980009-1)

[LICENSE](LICENSE) · [NOTICE](NOTICE.txt) · [LICENSE_FIRE](LICENSE_FIRE.txt)

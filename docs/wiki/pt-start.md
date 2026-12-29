# Faça o primeiro teste

**PT** · [ES](es-start.md) · [EN](en-start.md)

[Visão geral](pt-home.md) · [Manual interativo](https://mccruz07.github.io/IdentifyFibers/pt/start/) · [Versões no GitHub](https://github.com/mccruz07/IdentifyFibers/releases)

**Mário Costa Cruz e colaboradores · Microscopia para pesquisa** · [Privacidade](../privacy.pt-BR.md)

**Como obter e conferir o plugin.** Em [GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases), selecione `2.0.0rc1` para testar a pré-análise ou `1.0.1` para reproduzir a referência anterior. Em **Assets**, escolha o arquivo com final `-Plugin.zip`. Os pacotes **Source code** são cópias automáticas do código. Os exemplos abaixo usam a candidata 2.0.0rc1.

Antes de extrair, compare o SHA-256 do ZIP com a linha da versão escolhida. Se os valores diferirem, interrompa a instalação. O hash permite verificar a integridade do arquivo. Ele não é uma assinatura digital.

```text
869174b5c966bdafb499049f7273ae3e294b42d492890eceb3fe97108a986bcd  IdentifyFibers-1.0.1-Plugin.zip
4ef60b824b621e9da5a90d7440de8fa4c7adb31a56de279a1305de6289a30002  IdentifyFibers-2.0.0rc1-Plugin.zip
```

Na pasta do ZIP, execute um dos comandos abaixo. Ajuste o nome se usar a versão 1.0.1.

| Sistema | SHA-256 |
|---|---|
| macOS | `shasum -a 256 IdentifyFibers-2.0.0rc1-Plugin.zip` |
| Windows PowerShell | `Get-FileHash .\IdentifyFibers-2.0.0rc1-Plugin.zip -Algorithm SHA256` |
| Linux | `sha256sum IdentifyFibers-2.0.0rc1-Plugin.zip` |

**Comece com um campo de três fibras simuladas.** A mais fraca tende a ser a primeira a desaparecer quando o limiar aumenta. Acompanhe as três de uma ponta à outra.

1. Extraia o pacote. Em **Preferences → Plugins Directory**, selecione `active_plugins`. Mantenha `identifyfibers.py`, `estimatefiberwidths.py` e a pasta completa `identifyfibers_engine` juntos. Retire as cópias antigas e reinicie o CellProfiler.
2. Abra [Run.cppipe](../../examples/QuickStart/2D/Run.cppipe). Em **Images**, adicione apenas [Field.tif](../../examples/QuickStart/2D/input/Field.tif). Selecione uma pasta de saída vazia.
3. Entre em **Test Mode**. Ative o ícone do olho e avance com **Step** até executar **IdentifyFibers**. Com **Parameter setup → Estimate per image**, procure três trajetórias, inclusive a de menor brilho.
4. Saia do modo de teste e clique em **Analyze Images**. Em `Image.csv`, confira as colunas `FiberSetup_*`. Em `Fibers.csv`, cada linha corresponde a um objeto.

**[EstimateFiberWidths · Como o plugin escolheu esta faixa?](pt-preanalysis.md)**

Para conferir a compatibilidade com a versão anterior, abra [Fiber2D_demo](../../demo/Fiber2D_demo.cppipe) com [2B_D9_ROI2.tif](../../tests/fixtures/2B_D9_ROI2.tif). O exemplo com Otsu usa larguras fixas e produziu 105 objetos em Linux. A imagem de colágeno abaixo ilustra outro campo.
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

---

[Visão geral](pt-home.md) · [Pré-análise →](pt-preanalysis.md)

# Publicar o IdentifyFibers

O repositório contém o código, os testes e os exemplos. O GitHub Pages publica o manual a partir de `docs/`. Os instaladores ficam exclusivamente em [GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases). A mudança vale para a versão atual de `main`. Tags e commits históricos permanecem intactos.

## Antes da publicação

Confira autoria, versão e finalidade em [CITATION.cff](CITATION.cff). Abra o [índice do manual](docs/wiki/Home.md) e a política de privacidade em [português](docs/privacy.pt-BR.md), [espanhol](docs/privacy.es.md) e [inglês](docs/privacy.en.md). Os exemplos públicos devem conter apenas dados cuja divulgação esteja autorizada.

| Versão | O que publicar | Destino |
|---|---|---|
| `1.0.1` | `IdentifyFibers-1.0.1-Plugin.zip` e o `SHA256SUMS.txt` desta versão | Editar a release existente mantendo a tag original |
| `2.0.0rc1` | `IdentifyFibers-2.0.0rc1-Plugin.zip` e o `SHA256SUMS.txt` desta versão | Nova tag no commit revisado de `main`, marcada como **Pre-release** |

Os ZIPs originais preservam a citação coletiva da época. O [arquivo atualizado](CITATION.cff) identifica a autoria do projeto. A cópia em `tools/rc1/CITATION.cff` permite reconstruir o pacote original da candidata.

## Verificar os arquivos

Mantenha os dois diretórios em uma pasta `Releases` fora do clone, com os nomes das respectivas versões. No macOS, abra o Terminal na pasta de cada versão e execute `shasum -a 256 -c SHA256SUMS.txt`. No Linux use `sha256sum -c SHA256SUMS.txt`. No PowerShell use `Get-FileHash .\*-Plugin.zip -Algorithm SHA256` e compare os 64 caracteres com o valor publicado. Compare também com a lista das duas versões no [repositório](SHA256SUMS.txt). Pare se um arquivo divergir. Os hashes verificam a integridade dos arquivos e não autenticam o autor.

Para verificar o conteúdo da candidata e os hashes dos dois instaladores em conjunto, execute na raiz do clone, com Python 3.8 ou posterior, ajustando o segundo caminho.

```bash
python3 -B verify_package.py
python3 -B tools/verify_release.py "/caminho/para/Releases"
```

Essas verificações usam a biblioteca padrão. A segunda confere também os registros experimentais preservados. Para repetir os experimentos, consulte [VALIDATION.md](VALIDATION.md). A reconstrução de `2.0.0rc1` por `python3 -B tools/release_archives.py` só grava em `dist/` se os bytes forem idênticos aos registrados. Uma biblioteca de compressão diferente pode alterar o ZIP. Preserve os originais.

## Atualizar a documentação

1. No GitHub Desktop, sincronize `main`, crie uma branch e revise **Changes**. Confirme a saída dos cinco ZIPs antigos de `docs/downloads/`. Preserve `docs/.nojekyll` e quaisquer arquivos de verificação de domínio ou propriedade. Confira que não há ZIPs adicionados.
2. Faça o commit na branch. Clique em **Publish branch**, abra um **pull request** para `main` e revise **Files changed** antes de integrar.
3. Verifique em **Settings → Pages** qual é a origem do site. Para publicar diretamente desta árvore, a origem é **Deploy from a branch → main → /docs**. Mantenha a configuração se já estiver correta. Nunca selecione a raiz do repositório. Confira o resultado em **Actions**.
4. Teste localmente `docs/pt/index.html`, `docs/en/index.html` e `docs/es/index.html`. Confira os capítulos de privacidade, os links para as versões e o leitor de CSV. O manual é estático. A regeneração dos HTMLs é necessária apenas ao editar as fontes. Consulte [CONTRIBUTING.md](CONTRIBUTING.md).

## Anexar os instaladores pelo navegador

Na [lista de versões](https://github.com/mccruz07/IdentifyFibers/releases), abra o lápis da `1.0.1`. Anexe somente o ZIP dessa versão e a respectiva lista de verificação. Preserve a tag. Para a candidata, escolha **Draft a new release**, crie a tag `2.0.0rc1` no commit aprovado, anexe os dois arquivos correspondentes e marque **Set as a pre-release**. Não a defina como versão estável mais recente. Revise os anexos antes de publicar. Se a tag ou um anexo já existir, confira antes de prosseguir. Nunca substitua uma versão publicada por bytes diferentes.

Baixe os dois instaladores a partir da seção **Assets** e refaça a conferência. Os itens **Source code** são gerados automaticamente pelo GitHub. Eles contêm o código da tag e podem incluir arquivos antigos em tags históricas.

## Se houver um alerta de segurança

Mantenha as proteções do navegador ativadas. Analise os URLs e os problemas indicados no [Google Search Console](https://search.google.com/search-console), confira o código publicado, os responsáveis pelos commits e os links externos. Registre as mudanças e solicite a revisão quando os problemas estiverem resolvidos. Se já houver revisão em andamento, acompanhe o resultado. Publicar estes arquivos não comprova que o alerta foi removido.

[Documentação do GitHub sobre versões](https://docs.github.com/pt/repositories/releasing-projects-on-github/managing-releases-in-a-repository) · [Relatório de problemas de segurança do Google](https://support.google.com/webmasters/answer/9044101?hl=pt-BR)

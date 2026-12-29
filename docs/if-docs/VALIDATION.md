# IdentifyFibers 2.0.0rc1 · CellProfiler 4.2.8

[Português](#português) · [English](#english) · [Español](#español) · [Commands](#commands)

## Português

**Comece com os [oito exemplos](../files/examples/QuickStart/README.md).** No exemplo 2D, espere três trajetórias. No volume, duas. A prévia mede perfis sem criar objetos. Em cada dimensão, confira se a estimativa da prévia é a mesma usada em Run e compare `Fibers.csv` entre Run e Fixed. Reference usa uma imagem separada com fibras mais finas.

No CellProfiler 4.2.8 em Linux, executamos 31 pipelines em dois ambientes. Os 23 controles anteriores reproduziram os resultados registrados na versão 1.0.1. Em 66 campos reais de microtúbulos, repetimos a análise automática com três detectores. Usamos o primeiro campo como referência para os outros 65, perfazendo 393 ciclos em cada ambiente. A exportação de objetos e os esqueletos coincidiram entre as execuções. As aplicações nativas para macOS e Windows e a interação com a interface gráfica ainda requerem teste.

**Limite científico.** Com Ridge, o Dice individual médio dos microtúbulos aumentou de 0,1910 para 0,2368. Em pequenos recortes de pele, o Dice agregado da área diminuiu de 0,4142 para 0,3983. Em 25 campos de neurônios do DIADEM, a continuidade por identificador de Ridge ficou em torno de 21,73% com as duas configurações. Ao comparar tratamentos, confira o resultado também com uma faixa comum.

## English

**Start with the [eight examples](../files/examples/QuickStart/README.md).** Expect three paths in the plane and two in the volume. Preview exports image measurements without extracting objects. For each dimension, check that Preview and Run agree on the proposed widths, then compare `Fibers.csv` between Run and Fixed. Reference uses a separate image with narrower fibers.

We ran 31 pipelines in each of two Linux CellProfiler 4.2.8 environments. All 23 inherited controls reproduced the recorded 1.0.1 outputs. For real microtubules we ran each of three detectors on 66 fields with per-image estimation. We then used the first field as reference for the other 65. Across all 393 cycles per environment, object exports and skeletons agreed. Direct tests on the native macOS and Windows applications and interactive desktop checks are pending.

**Scientific scope.** In Ridge mode mean one-to-one Dice on microtubules increased from 0.1910 to 0.2368. On small skin patches pooled area Dice fell from 0.4142 to 0.3983. In 25 DIADEM neuronal fields, Ridge continuity under a single object ID stayed near 21.73% with either range policy. Check a common range as well before comparing experimental conditions.

## Español

**Empiece por los [ocho ejemplos](../files/examples/QuickStart/README.md).** Debería obtener tres trayectorias en el plano y dos en el volumen. Preview mide perfiles sin extraer objetos. En cada dimensión, compruebe si Preview y Run coinciden en las anchuras elegidas y compare `Fibers.csv` entre Run y Fixed. Reference usa una imagen independiente con fibras más finas.

Ejecutamos 31 pipelines en cada uno de dos entornos Linux con CellProfiler 4.2.8. Los 23 controles anteriores reprodujeron los resultados de la versión 1.0.1. Para los microtúbulos usamos tres detectores en 66 campos y repetimos el análisis con el primero como referencia para los otros 65. Los archivos de objetos y los esqueletos coincidieron en los 393 ciclos de cada entorno. Quedan pendientes las pruebas nativas en macOS y Windows y las pruebas interactivas de escritorio.

**Alcance científico.** Con Ridge, el Dice individual medio de los microtúbulos aumentó de 0,1910 a 0,2368. En recortes pequeños de piel, el Dice global de área bajó de 0,4142 a 0,3983. En 25 campos de neuronas de DIADEM, la continuidad con un único identificador se mantuvo cerca del 21,73 % con ambas configuraciones. Revise también un intervalo común antes de comparar tratamientos.

## Test matrix

| Linux x86-64 | Passed | Scope |
|---|---:|---|
| CellProfiler 4.2.8, Python 3.8.18 | 1,786 | `skimage.graph` blocked, NumPy 1.23.1, SciPy 1.9.0, scikit-image 0.18.3 |
| CellProfiler 4.2.8, Python 3.9.25 | 1,786 | Standard imports |
| Standalone engine, Python 3.12, NumPy 1.26.4 | 1,578 | 67 application-dependent tests skipped |
| Standalone engine, Python 3.12, NumPy 2.3.5 | 1,578 | 67 application-dependent tests skipped |

The suites overlap. The engine tests, application controls and biological evaluation answer different questions. All counts above are per environment. The exported `FiberSetup` values cover 15 columns in the 2D replay. The Python 3.8 run additionally checked centerline length, end-to-end distance and integrated intensity for 19,268 exported objects. Real test images were used previously in development. No independent validation on a new acquisition is claimed.

In the 3D robustness panel, reversing individual axes, exchanging X and Y together with their spacing and halving intensity gave 590 paired comparisons on 118 inputs. Support status was unchanged. One unannotated gel varied by up to 0.48% in median width. The test concerns the survey. Changing the image orientation can still affect tracing at a tied junction.

The full report is in `RELATORIO.md` at the repository root. The separate validation archive contains paired tables, data provenance and analysis scripts. It omits third-party raw image collections.

## Commands

Extract the package first. Run the command from its top-level folder. Each launcher checks Otsu 2D, Ridge 2D and Continuity 3D. The Linux reference counts are **105, 225 and 3**. Both launchers accept an explicit executable. They use the installed application without a separate Python installation.

### macOS · CellProfiler.app

```bash
bash tools/check_app.sh
```

If the application is elsewhere, pass its path as the first argument. Both `cp` and `MacOS/cp` are supported as bundle executable names.

### Windows · PowerShell

```powershell
.\tools\check_app.ps1 -Executable 'C:\Program Files\CellProfiler\CellProfiler.exe'
```

Use the actual executable path on your computer. If local policy blocks scripts, open the examples directly in CellProfiler.

### Linux · Bash

```bash
bash tools/check_app.sh "$(command -v cellprofiler)"
```

| Exit · Código | English | Português | Español |
|---|---|---|---|
| 0 | Three object tables match Linux | Três tabelas iguais às do Linux | Tres tablas iguales a las de Linux |
| 1 | Inspect logs, counts and files | Confira registros, contagens e arquivos | Revise registros, recuentos y archivos |
| 2 | Same counts, CSV bytes differ | Contagens iguais, CSV diferente | Recuentos iguales, CSV diferente |

For code 2 compare the numerical values and inspect the same paths before drawing conclusions. Use `python3 tools/compare_exports.py` with the output directory printed by the command. Preserve both CSVs. Mean 2D centerline length in the fixed Otsu example was 45.502 px on this Linux build. A prior report of 45.547 px on a Mac concerned an earlier candidate.

### Verify this candidate locally

These checks use the standard library of an existing Python 3.8+ interpreter. The CellProfiler GUI does not need a separate Python installation. To test with the application alone, open the eight QuickStart examples manually. For command-line checks run the following from the extracted **full** package. Use a new output folder for each command.

```bash
python -B verify_package.py
python -B tools/verify_release.py
python -B tools/check_setup.py setup-20 --executable /Applications/CellProfiler.app
```

The third command launches the eight preview, per-image, fixed and reference cases through the installed application. Change the executable path for your system. `tools/check_native.py` checks all 30 bundled runs including these eight. Supply `--gels` for the 31st pipeline with external input from [Rossen](../files/demo/gel_sources.json).

### Complete local check · Verificação completa · Verificación completa

Se houver um interpretador Python 3.8 ou posterior no computador, use uma das linhas abaixo dentro da pasta descompactada. O script utiliza somente a biblioteca padrão e chama o executável instalado em cada ensaio. As três verificações rápidas descritas acima continuam disponíveis mesmo sem Python separado.

If you have Python 3.8 or later, use one command below. The standard-library checker runs your installed CellProfiler. Append `--gels <directory>` to include the two external images in an extra pipeline.

Con Python 3.8 o posterior, elija la línea que corresponda a su sistema. El script utiliza la biblioteca estándar y ejecuta la aplicación instalada. Utilice un directorio nuevo para cada prueba.

```bash
# macOS
python3 tools/check_native.py check-20 --executable /Applications/CellProfiler.app
# Linux
python3 tools/check_native.py check-20 --executable "$(command -v cellprofiler)"
```

```powershell
# Windows
py -3 tools\check_native.py check-20 --executable 'C:\Program Files\CellProfiler\CellProfiler.exe'
```


The native report includes the source manifest hash, the original case list and the eight controls grouped under `preanalysis`. Check `check-20/native_results.json`, the application logs and the actual CSV exports. To repeat the test suite with developer tools, see CONTRIBUTING.md. The Linux environment that lacks `skimage.graph` simulates one packaging constraint of the Mac application. It cannot test Finder, Gatekeeper, the Windows loader or the desktop event loop.

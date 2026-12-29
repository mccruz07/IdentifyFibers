# IdentifyFibers 1.0.1 · CellProfiler 4.2.8

[Português](#português) · [English](#english) · [Español](#español) · [Commands](#commands)

[IRM 000 · Oriented tracks · 80 objects / objetos](examples/Tracks/README.md)

## Português

Comece com os [três controles de instalação](examples/Workflow11/README.md#português). Depois abra o [campo de microtúbulos](examples/IRM/README.md#português). O pipeline fornecido detecta 71 objetos. A anotação contém 65 máscaras. Essas contagens, isoladamente, não avaliam a correspondência de cada fibra. Para isso, usamos o Dice por instância com pareamento um a um.

Na avaliação de 66 campos, o Dice individual médio foi 0,566 com Oriented tracks, 0,548 com Coherence e 0,191 com Ridge. O resultado depende da modalidade e da estrutura observada. Revise as regiões e os eixos ao mesmo tempo. Uma região com escore de estabilidade 1 pode estar fora das anotações. [Ver resultados e restrições](RELATORIO.md)

Executamos o CellProfiler 4.2.8 em Linux. A auditoria recebida para macOS descreve a RC11. Os aplicativos nativos do macOS e do Windows ainda precisam de verificação com a 1.0.1. Compare as mesmas colunas e unidades antes de combinar dados obtidos em sistemas diferentes.

## English

Start with the [three installation checks](examples/Workflow11/README.md#english), then open the [microtubule field](examples/IRM/README.md#english). The supplied pipeline detects 71 objects. There are 65 reference masks. Counts alone cannot establish which trace belongs to which fiber. We used one-to-one instance Dice for that question.

Over 66 fields, mean instance Dice was 0.566 for Oriented tracks, 0.548 for Coherence and 0.191 for Ridge. The choice depends on the imaging modality and the structures. Check regions and centerlines together. A perfectly stable region can still miss all annotations. [Results and limitations in Portuguese](RELATORIO.md)

We ran CellProfiler 4.2.8 on Linux. The separate native Mac audit covers RC11. Native macOS and Windows applications still need verification for 1.0.1. Compare the same columns and units before pooling data across systems.

## Español

Empiece con las [tres pruebas de instalación](examples/Workflow11/README.md#español) y abra el [campo de microtúbulos](examples/IRM/README.md#español). El pipeline detecta 71 objetos. La referencia contiene 65 máscaras. El recuento por sí solo no establece la identidad. Usamos el índice de Dice por instancia con correspondencia uno a uno.

En 66 campos, el Dice individual medio fue de 0,566 con Oriented tracks, 0,548 con Coherence y de 0,191 con Ridge. La elección depende de la modalidad y de las estructuras observadas. Revise a la vez las regiones y los ejes. Una región con estabilidad 1 puede quedar fuera de las anotaciones. [Resultados y limitaciones en portugués](RELATORIO.md)

Ejecutamos CellProfiler 4.2.8 en Linux. La auditoría recibida para Mac corresponde a la RC11. Falta verificar la versión 1.0.1 en las aplicaciones nativas de macOS y Windows. Compare las mismas columnas y unidades antes de agrupar datos de distintos sistemas.

## Release checks · 1.0.1

| Linux x86-64 | Passed | Scope |
|---|---:|---|
| CellProfiler 4.2.8, Python 3.8.18 | 1,544 | `skimage.graph` blocked |
| CellProfiler 4.2.8, Python 3.9.25 | 1,544 | Standard imports |
| Python 3.12, NumPy 1.26.4 | 1,420 | 65 application-dependent tests skipped |
| Python 3.12, NumPy 2.3.5 | 1,420 | 65 application-dependent tests skipped |

These suites share tests. Each CellProfiler environment also ran 22 bundled workflows and one pipeline with two external gel inputs. The checker recorded 23 completed cases in each environment. We compared the fiber tables to the RC12 exports. The optional sensitivity workflow over 66 IRM fields checked 5,289 entries on 1,763 objects. The 89 undefined ranges are retained. They indicate missing correspondence. See [release records](verification/README.md).

In the separate validation archive, the reruns match RC12 on 66 annotated microtubule fields in three modes, 12,641 skin patches in Oriented tracks and 25 DIADEM volumes or subvolumes in four configurations. The comparison omits elapsed times. These repeat runs test reproducibility. We had already examined these data during development. See the archived report for biological accuracy and the limitations by sample type.

An equal count can hide switched identities. A comparison by object number can also overstate a numerical difference after renumbering. Inspect the overlays and match objects spatially before interpreting discrepancies. Mean width is apparent width and the assignment of a pixel to one region does not prove a unique biological identity.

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

For code 2, use `python3 tools/compare_exports.py` with the output directory printed by the command. Keep both CSVs. The Otsu mean **centerline** length on Linux is about 45.502 px. The Mac result reported for RC11 was 45.547 px. Do not substitute major-axis length or assume that all discrepancies are rounding errors.

### Additional checks for developers

Use a Python environment with CellProfiler 4.2.8 and the test tools. Set a new output directory for each command. The last two scripts also accept `--executable` followed by a path to an installed application. Optional tools for validation are separate from the plugin.

```bash
python verify_package.py
python -m pytest -q -rs
python tools/check_pipelines.py demo-output --strict-hashes
python tools/check_options.py . checks-output --strict
python tools/check_workflow11.py workflow-output
```

The nine demo pipelines use bundled inputs. For the tenth, give `--gels` the directory containing the sources in [gel_sources.json](demo/gel_sources.json). The 3D gels have no reference tracing. They test execution and numerical repeatability. The eight [paired workflows](examples/Checks/README.md) exercise settings inherited from RC10.

### Complete local check · Verificação completa · Verificación completa

Se houver um interpretador Python 3.8 ou posterior no computador, use uma das linhas abaixo dentro da pasta descompactada. O script utiliza somente a biblioteca padrão e chama o executável instalado em cada ensaio. As três verificações rápidas descritas acima continuam disponíveis mesmo sem Python separado.

If you have Python 3.8 or later, use one command below. The standard-library checker runs your installed CellProfiler. Append `--gels <directory>` to include the two external images in an extra pipeline.

Con Python 3.8 o posterior, elija la línea que corresponda a su sistema. El script utiliza la biblioteca estándar y ejecuta la aplicación instalada. Utilice un directorio nuevo para cada prueba.

```bash
# macOS
python3 tools/check_native.py check-101 --executable /Applications/CellProfiler.app
# Linux
python3 tools/check_native.py check-101 --executable "$(command -v cellprofiler)"
```

```powershell
# Windows
py -3 tools\check_native.py check-101 --executable 'C:\Program Files\CellProfiler\CellProfiler.exe'
```

The checker verifies the plugin manifest, nine demo pipelines, two annotated IRM controls, eight paired examples and three workflows for probability maps and sensitivity. Inspect `check-101/native_results.json` for the system, counts, hashes and completion flag. Check the per-pipeline logs to confirm the version of the installed application. A complete run covers 22 pipelines, or 23 with the gel inputs. Exit 2 flags byte differences in demo object tables for review. Exit 1 indicates a failed check. The JSON file is local. No report or image is submitted.

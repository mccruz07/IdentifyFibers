# IdentifyFibers 1.0 · Verification and limits

[English](#what-can-you-check-with-these-images) · [Português](#resultados-e-limites) · [Español](#resultados-y-límites)

## What can you check with these images?

**Can I reproduce the measurements?** All seven examples returned the same per-object measurements as RC9 in the reference environment. Use the counts below to check that you opened the intended image and pipeline.

**Did the plugin find every fiber?** The synthetic stack has three known paths. Two cross in a projection but lie at different depths. Follow them through Z to check whether each path keeps its identity. The microscopy images in this comparison lack independent labels for individual fibers. Agreement between versions cannot establish biological accuracy on those images.

| Pipeline | Input | Detected objects |
|---|---|---:|
| [Fiber2D_demo](demo/Fiber2D_demo.cppipe) | 2B_D9_ROI2 | 105 |
| [Fiber2D_hysteresis](demo/Fiber2D_hysteresis.cppipe) | Same 2D image | 221 |
| [Fiber2D_ridge](demo/Fiber2D_ridge.cppipe) | Same 2D image | 225 |
| [Fiber3D_demo](demo/Fiber3D_demo.cppipe) | Synthetic stack | 3 |
| [Fiber3D_hysteresis](demo/Fiber3D_hysteresis.cppipe) | Same stack | 3 |
| [Fiber3D_ridge](demo/Fiber3D_ridge.cppipe) | Same stack | 3 |
| [Fiber3D_gel_Rossen](demo/Fiber3D_gel_Rossen.cppipe) | Collagen I at 23 °C and 37 °C | 31 and 60 |

Why did the 2D count more than double? Each segmentation mode admits different parts of the image. A larger count can reflect recovery of faint fibers, fragmentation of a long fiber or inclusion of background. Inspect the same area in each result and follow both ends of each trace back to the original signal. The count alone cannot distinguish these explanations.

## Compatibility and measurement checks

- **Saved settings.** CellProfiler 4.2.8 opened, saved and reopened [44 pipelines from RC1 through RC9](docs/legacy_roundtrip.csv). The 15 planar and 29 volumetric files represented nine distinct file contents. All 36 settings matched after the old 3D choice was renamed.
- **Exports.** We ran each of the seven RC9 pipelines and its regenerated counterpart. All 14 `Fibers.csv` files matched their respective RC9 references byte for byte. The replay script independently recalculated the ten new image summaries for each of five 3D analyses. These analyses used one synthetic stack three times and two microscopy stacks once each. Only the replay script uses the [reference counts and hashes](demo/rc9_reference.json).
- **2D filtering.** The [scikit-image 0.20 release notes](https://scikit-image.org/docs/0.20.x/release_notes.html) describe a change to the ridge filters. Applying the new Sato defaults caused 12 planar tests to fail during development. Using the original finite differences restored those tests. We compare the results with the CellProfiler filter and [saved reference responses](audits/sato_reference.py).
- **3D processing.** The Hessian tests include bitwise comparisons with LAPACK. Thinning uses `skeletonize(method="lee")`. The older entry point was [deprecated in 0.23](https://scikit-image.org/docs/stable/release_notes/release_0.23.html) and [removed in 0.25](https://scikit-image.org/docs/stable/release_notes/release_0.25.html).
- **Display and exports.** Checks covered label colors, the whole-volume table, parent objects, empty groups and two modules sharing a parent set. Z navigation was simulated. The native macOS interface still needs a manual check.

## Results on Linux

| Environment | Passed | Skipped | Warnings |
|---|---:|---:|---:|
| CellProfiler 4.2.8, Python 3.9.25, NumPy 1.23.5, SciPy 1.9.0, scikit-image 0.18.3 | 702 | 0 | 22 |
| Standalone engine, Python 3.12, NumPy 1.26.4, SciPy 1.15.3, scikit-image 0.25.2 | 669 | 12 | 14 |

The two runs overlap. Pytest skips CellProfiler-dependent modules and tests in the standalone environment. Dependencies emitted deprecation warnings. CellProfiler ran from the command line without wxPython or the optional MySQL driver. It also reported warnings about the missing MySQL driver and byte-valued metadata. All module error flags in the demonstration exports were zero.

## Binary volume memory

The [benchmark](tools/measure_binary.py) used one synthetic shaft, a float32 image and a separate binary mask. The stack contained 100 × 1024 × 1024 voxels at 0.8 × 0.25 × 0.25 µm in Z, Y, X order. Both versions assigned the complete mask to one object and measured a path of 191.25 µm.

| Measurement | RC9 | 1.0 |
|---|---:|---:|
| Memory allocated for the enhancement image | 400 MiB | 0 MiB |
| Peak allocations traced after creating the inputs | 1601.442 MiB | 1100.966 MiB |
| Peak resident memory for the process | 1225344 KiB | 1123828 KiB |

The plugin avoided allocating the enhancement image and a temporary mask. Peak resident memory fell by 99.1 MiB in this run. An operating system can reserve an array before assigning physical memory to every page. This explains why the changes in allocated and resident memory can differ. Each version ran once in a separate Linux process. Dense networks and Sato enhancement may have different memory requirements. [Benchmark records](docs/binary_memory.jsonl)

## Reproduce

For routine use, follow the [manual](docs/manual.en.md). Developers can reproduce the two Linux environments with the [workflow instructions](.github/workflows/tests.yml). Keep development dependencies in a separate environment.

Run these commands from the package root in the headless CellProfiler environment. Choose fresh output directories.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
python verify_package.py
python -m pytest -q -rs
python demo/build_demo.py --output-dir replay/generated
python tools/check_pipelines.py replay/six --strict-hashes
python tools/build_comparison.py replay/compare.png --replay replay/six
```

The [comparison figure](docs/assets/compare.png) shows a crop of the same field after tracing the full image. The last command checks every path length against its exported value before drawing the crop.

For all seven examples, download both TIFFs from the [Rossen dataset](https://github.com/NinnaStruckRossen/FiberFindingAlgorithm) with the exact names and URLs listed in [gel_sources.json](demo/gel_sources.json). The script verifies both input digests. Replace the example paths below with your local directories. Omit `--strict-hashes` to report byte differences while still checking counts, spacing and summaries.

```bash
python tools/check_pipelines.py replay/seven --gels /path/to/gels --strict-hashes
python tools/check_pipelines.py replay/old --gels /path/to/gels --pipelines /path/to/RC9/demo --strict-hashes
python tools/check_legacy.py /path/to/archives/IdentifyFibers_3D_RC*.zip
PYTHONPATH=active_plugins python tools/measure_binary.py
```

The final three commands are optional. The memory benchmark requires Linux and enough RAM for the 100-plane stack. To repeat the baseline, run it in a new process with `PYTHONPATH` pointing to the extracted RC9 `active_plugins` directory. The historical archive `IdentifyFibers_3D_RC9.zip` has SHA-256 `a537150c99f202ddfb8406e1589f206da266117b462e13ce4a159101e7e2aa9b`.

## Resultados e limites

**Como conferir sua instalação?** Abra o [exemplo 2D](demo/Fiber2D_demo.cppipe) com a [imagem de microscopia](tests/fixtures/2B_D9_ROI2.tif). Identificamos 105 objetos com esse pipeline. Com outras formas de segmentação, encontramos 221 e 225 na mesma imagem. Para entender a diferença, compare as extremidades dos traçados. Uma fibra fraca recuperada e uma fibra longa dividida em dois segmentos podem aumentar a contagem da mesma maneira.

Nos três exemplos 3D com o [volume sintético](demo/fiber_phantom.ome.tif), identificamos três objetos. Percorra os planos em Z para confirmar que as duas fibras que se cruzam na projeção passam em profundidades diferentes. Os géis de colágeno exigem [dois arquivos externos](demo/gel_sources.json). Encontramos 31 objetos a 23 °C e 60 a 37 °C. A identidade individual das fibras nesses géis ainda requer uma referência independente.

Os 44 arquivos antigos abriram com os parâmetros preservados. As 14 execuções reproduziram as tabelas por objeto do RC9. Os 702 testes no CellProfiler 4.2.8 passaram em Linux. O ensaio com uma máscara binária de 100 planos dispensou uma matriz de 400 MiB e reduziu o pico de memória residente em 99,1 MiB. A interface do macOS ainda precisa de conferência. [Manual em português](docs/manual.pt-BR.md)

## Resultados y límites

**¿Cómo comprobar la instalación?** Abra el [ejemplo 2D](demo/Fiber2D_demo.cppipe) con la [imagen de microscopía](tests/fixtures/2B_D9_ROI2.tif). Detectamos 105 objetos con este pipeline. Con otros métodos de segmentación encontramos 221 y 225 en la misma imagen. Para entender la diferencia, compare los extremos de los trazados. Recuperar una fibra tenue y dividir una fibra larga en dos segmentos pueden aumentar el recuento de la misma manera.

En los tres ejemplos 3D con el [volumen sintético](demo/fiber_phantom.ome.tif) identificamos tres objetos. Recorra los planos Z para comprobar que las dos fibras que se cruzan en la proyección pasan a distinta profundidad. Los geles de colágeno requieren [dos archivos externos](demo/gel_sources.json). Encontramos 31 objetos a 23 °C y 60 a 37 °C. La identidad individual de las fibras en estos geles aún requiere una referencia independiente.

Los 44 archivos anteriores se abrieron con los ajustes originales. Las 14 ejecuciones reprodujeron las tablas por objeto de RC9. Las 702 pruebas en CellProfiler 4.2.8 se completaron con éxito en Linux. En el ensayo con una máscara binaria de 100 planos se evitó reservar 400 MiB para el realce y el máximo de memoria residente se redujo en 99,1 MiB. Aún falta verificar la interfaz de macOS. [Manual en español](docs/manual.es.md)

# IdentifyFibers 2.0.0rc1

The [pre-analysis candidate](RELEASE.md) adds apparent width estimation. This distribution update separates GitHub Releases from the documentation site. It preserves both installer archives and all plugin files. The guides now identify the authors, explain local processing and list checksums.

# IdentifyFibers 1.0.1

Reference release prepared on 29 December 2026 for CellProfiler 4.2.8. Settings revision 18.

- The 47 Python files in `active_plugins` match the RC12 implementation. Only the package version and the Help title changed. There is no trained model, fitting step across images or inference service.
- The release keeps Ridge hysteresis as the 2D default and Sato + ridge hysteresis as the 3D default. Oriented tracks remains available for 2D. The optional map input thresholds a supplied array. It never generates a probability map.
- New static documentation in English, Brazilian Portuguese and Spanish, with a calibration calculator, a compact plugin download, release verification and software citation metadata.
- For original development data see [the RC12 study](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/RELATORIO.md). See [verification](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/VALIDATION.md) for the separate release checks. Keep earlier versions outside the plugin directory and save a separate copy of any upgraded pipeline.

## Development history

### IdentifyFibers 1.0.1rc12

28 December 2026 · Private candidate for CellProfiler 4.2.8 · settings revision 18

- Added **Oriented tracks**, an opt-in detector for thin planar filaments. The default Ridge and the 3D engine remain available with the same settings. The new choice uses an existing text field. Older builds cannot interpret this new value.
- Added per-object shared center pixel counts, an image count of crowded groups skipped during tip assignment, and a control pipeline in [Tracks](examples/Tracks/README.md).
- Added `--tracks` to the offline TIFF inspector. The [native checker](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/VALIDATION.md) now includes both IRM controls.
- Reviewed 66 annotated IRM fields and separate 2D and 3D panels. Read [the results](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/RELATORIO.md) before selecting a method for a new specimen.

### IdentifyFibers 1.0.1rc11

28 December 2026 · Private test candidate · CellProfiler 4.2.8 · module revision 18

- Added a separate foreground probability channel for 2D and calibrated 3D. Intensity measurements use the original image. Checks cover spacing, dimensions, spatial crops, mask shape, finite ranges, channel types and cutoff precision.
- Added optional background distance and occupancy measurements in 2D and 3D. The optional 2D review image and threshold sensitivity measurements help locate failures. Existing pipelines do not enable any of these measurements.
- Reused Sato responses during Test Mode with a bounded, in-memory cache. Reduced redundant work in 2D tracing. A hybrid geodesic solver preserves the previous path tie rule and can fall back to the heap.
- Rejected output names that would replace upstream images or conflict with objects. Rename any colliding outputs in old pipelines. Hidden manual and percentile thresholds no longer interfere with unrelated methods.
- Added three runnable examples, a PowerShell smoke test and workflow tests. The macOS launcher retains the RC10 fixes for both forms of the bundle executable and for hidden folders.
- Added seven trailing settings. Revision 17 migrates to 18 with a blank map selection, cutoff 0.5, a review image name, a relative sensitivity change of 5% and all new switches off. Save upgraded pipelines separately.
- Native application verification on macOS and Windows remains pending. See [validation](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/VALIDATION.md) for commands and [results](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/RELATORIO.md) for biological limitations.

### IdentifyFibers 1.0.1rc10

28 December 2026 · Private test candidate · CellProfiler 4.2.8 · module revision 17

- Added optional reassessment of four-arm 2D crossings, parallel ridges and weak signals between aligned tips. A link can join the paths of two disconnected regions. The mask stays unchanged. Reported lengths distinguish the observed arcs from the connector.
- Added optional contrast compensation for calibrated 3D ridge and continuity modes. Each analysis region has its own fit. The fit only influences detection. Intensity measurements use the original voxels.
- Shortened FIRE walks and implicit geodesic searches without changing the default measurement schema. Old pipelines gain four disabled settings on import. Keep a copy before saving in revision 17.
- Included four teaching images, eight paired example pipelines and a trilingual [offline comparison](examples/Checks/Inspect.html). The [validation notes](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/VALIDATION.md) distinguish internal stress tests from checks on real microscopy.
- Remaining limitations include ambiguity at unresolved bundles, false links between blurred tips and biological gradients that resemble axial signal loss. The native macOS app test was for RC9.

### 1.0.1rc9 · package revision 1

28 December 2026. The 36 runtime files and the demo pipelines are unchanged. The launcher accepts both macOS bundle executable formats, avoids hidden input paths and adds the Otsu example. An optional CSV comparison tool checks numeric exports. The original package includes the RC9 audit.

### Original 1.0.1rc9

Private compatibility candidate · 23 December 2026 · CellProfiler 4.2.8 · settings revision 16

- Remove the runtime import of `skimage.graph`. The four former MCP call sites now share a deterministic, implicit grid search. Physical spacing determines 3D step lengths. Equally good routes may differ across releases.
- Use measured arc length and reciprocal support for sparsely sampled input polylines.
- Handle narrowly spaced intensities when NumPy rejects the original Otsu histogram. Keep the working precision explicit in the Sato filter.
- Add blocked-import tests, calibrated path controls and checks for NumPy 2. The Linux reference runs include both 2D and 3D. See the revised validation notes for subsequent macOS command-line results.
- Replace the entry script and the entire engine folder together. Existing pipelines retain their settings. See [validation](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/VALIDATION.md) and the [report](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/RELATORIO.md).

### IdentifyFibers 1.0.1rc8

Private performance candidate · 23 December 2026 · CellProfiler 4.2.8 · settings revision 16

- Reuse 2D trace and component information. Skip impossible shared segments, redundant rejoining and duplicate shape measurements. Compute the smoothed direction prior only where paths compete. Use an exact short-distance search on thin masks with a full distance transform for other cases.
- Keep 2D FFT measurements available immediately. Draw images on demand. A 64 MiB retention limit triggers immediate rendering of large reports. Saving a plot still incurs rendering time.
- Avoid unnecessary 3D distance transforms, skip empty Gaussian intervals only with full filter support, and reduce redundant Hessian calculations. Retain calibrated spacing.
- Install both `identifyfibers.py` and the complete `identifyfibers_engine` folder, including `fft_outputs.py`. No new dependencies or changes to settings, thresholds, measurement names or pipeline revision.
- See the archived RC8 timing and equivalence checks. Close parallel fibers and dim 3D curves still require visual review.

### IdentifyFibers 1.0.1rc7

Private performance candidate · 23 December 2026 · CellProfiler 4.2.8 · settings revision 16

- Avoid unnecessary comparisons between traces on disconnected foreground components. Reuse 2D component labels and speed up seed ordering, terminal joins and pixel assignment.
- Improve memory access for 2D contrast filters and 3D Gaussian passes. In sparse 3D fields, avoid further Hessian work on exact zero entries. Compute local contrast extrema over the same neighborhoods.
- Keep the RC6 defaults, sampling, calibration, measurement names and pipeline revision. No new installation dependency. Install the complete engine folder, including scanlines.py.
- The RC6 limitations for parallel fibers and low signal remain.

### IdentifyFibers 1.0.1rc6

Private test candidate · 23 December 2026 · CellProfiler 4.2.8 · settings revision 16

- **Sato + continuity** now checks reciprocal open tips inside a connected volume before discarding short branches. A link needs a unique partner on each side, compatible physical directions and supported foreground. Existing Ridge defaults are unchanged. See [paired tests and limitations](docs/validation-rc6.md).
- **Check export columns after upgrading.** Later module instances append the object name to summary, quality-control and FFT columns. Use unique output names. Inspect old exports before combining them with new analyses.
- Corrected 2D plateau tie arithmetic, dark-object polarity in the Python API, support near crop edges and the sampling of thin crossings. Updated volume masks, peak refinement near boundaries and axial spillover checks. Exact normalized detector codes are reconstructed only for ownership costs. Intensity measurements use the supplied image.
- Limited orientation processing in 2D and reduced temporary storage for FFT and Gaussian normalization. The enhanced 2D output remains available. Added explicit contact flags in the review utility and stricter checks for example exports.
- Do not pool results across releases without retesting. The 3D reconstruction, 2D thin crossing, dark signal and edge handling changes can alter measurements.

### IdentifyFibers 1.0.1rc5

Private test candidate · 22 December 2026 · CellProfiler 4.2.8 · settings revision 16

- Try **Ridge + transverse support** in 2D for adjacent bright ridges separated by a visible valley. The method changes which pixels qualify as foreground. Test area and intensity separately. It can lose faint structures.
- Try **Sato + continuity** in calibrated 3D for curves with a dim middle. The option evaluates two ridges on alternating sections and follows local curvature. In the repeated simulation it recovered more continuous paths and joined two of 240 physical gaps. The annotated axon series did not show a corresponding improvement. See the [subsequent evaluation](docs/validation-rc6.md).
- Ridge remains the initial setting in both dimensions. Back up old pipelines. The new mode names need this or a later compatible plugin. A correction to early length rejection may recover long paths with repeated voxel visits even in existing 3D pipelines.
- Reduced redundant filtering at 3D block borders and eliminated one full-volume copy in whole-volume processing. Added numerical checks before processing.
- In the 3D preview, path colors now follow the trajectory. White centers mark voxels visited by distinct paths. The binary skeleton and object labels retain their original meanings. Try the [local inspector](tools/COMPARE.md) to map shared sites and region intersections on your own TIFF.
- Added two demonstration pipelines and checks for all ten pipelines. Replace the wrapper and the entire engine folder together. No new dependencies for the plugin.

### IdentifyFibers 1.0.1rc4

Private test candidate · 22 December 2026 · CellProfiler 4.2.8 · settings revision 16

- Added [Ridge + contact check](examples/Contact/README.md) for 2D as an opt-in method and two object measurements for reviewing contacts. Existing thresholds and 3D tracing retain their defaults. Open saved Contact pipelines in RC4 or later.
- Reduced redundant neighbor queries and protected small images from oversized direction windows. Clipped floating-point complements to the intensity range before taking square roots for dark inputs in the Python API.
- Added the eighth demo pipeline, three synthetic controls and a local comparison tool. The experimental RC3 Bundle method was withdrawn after a loss of recall in tissue. See the [evaluation](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/VALIDATION.md).

### IdentifyFibers 1.0.1rc2

Private test candidate · 22 December 2026 · CellProfiler 4.2.8 · settings revision 16

## Changes since 1.0.1rc1

- **Optional 2D Coherence hysteresis** combines Sato response, gradient coherence, local contrast and a transverse intensity check. Use on isolated filaments in granular backgrounds. Lower coverage in dense networks argues against switching existing workflows. Ridge remains the default.
- The local background filter uses its full Gaussian support when cropping parent objects. `Fiber_FlankSupportFraction` reports the fraction of points with usable samples on both sides in Coherence mode.
- **3D review** adds `Fiber3D_RejoiningPathCount`. This flags paths separating and rejoining in the same component. No automatic joining, splitting or voxel filling was added.
- At 3D junctions, subtract voxel indices before converting displacements to physical distances. This reduces numerical sensitivity when candidate angles tie. Some branch choices and object IDs can change. Re-run a complete study with one version.
- On cubic voxel grids, omit the common distance factor in the path costs used to assign voxels. Length and width measurements remain calibrated. Anisotropic grids retain scale-dependent costs.
- The review list in tools/review_objects.py now recognizes partial sampling of flanks and rejoining partners.
- Added a [real annotated IRM example](examples/IRM/README.md) outside the seven existing demos, trilingual guidance and an [external evaluation](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/VALIDATION.md). No additional dependencies for CellProfiler.
- Migrate by copying both plugin items to a clean plugin directory and restarting. Previous pipelines retain their choices. Coherence is a new choice and cannot be read by earlier plugins. If you save a pipeline with it, keep the original copy.

## Historical notes for 1.0.1rc1

Private test candidate · 22 December 2026 · CellProfiler 4.2.8 · module revision 16

## Changes since 1.0

- New IdentifyFibers modules start with ridge hysteresis in both dimensions. Existing pipelines retain saved selections. Rerunning analysis with this engine can change results even with identical settings. Keep version 1.0 for direct reproduction of older experiments.
- In both dimensions, check terminal geometry and intensity across the narrow part of an isolated four-arm structure before changing the connections. Preserve distinct parallel traces when the signal separates them.
- In 2D, examine faint neighboring structures and reduce repeated work during tracing. In 3D, preserve established neighbors when recovering dim curves, check folds from complementary directions and use sparse shortest paths in large junctions.
- New object fields `Fiber_ComponentPathCount` and `Fiber_TouchesAnalysisEdge`, with `Fiber3D_` equivalents, prioritize manual review. In 2D, `Fiber_RidgePairWarning` flags a possible unsupported second trace. No automatic exclusions. The optional tool `tools/review_objects.py` lists flagged IDs. Image field `FiberQC_AssignedContrastPercent` is available in 2D.
- An additional, optional interpretation of length is available as `Fiber3D_HalfHeightLength_um` in 3D ridge mode with grayscale intensities. This estimate can be missing. Existing length columns and summary definitions are unchanged.
- Updated the English help, three manuals and the pipeline checker. Seven existing example pipelines retain their 1.0 settings. The checker now uses `demo/candidate_reference.json` for the expanded object tables.

**Português.** Candidato privado para testes. Os novos avisos ajudam a selecionar trajetórias para inspeção. A extensão a meia altura é uma medida adicional. [Manual](docs/manual.pt-BR.md) · [Comparação posterior entre RC5 e RC6](docs/validation-rc6.md)

**Español.** Candidato privado para pruebas. Los nuevos avisos ayudan a seleccionar trayectorias que requieren inspección. La extensión a media altura es una medida adicional. [Manual](docs/manual.es.md)

The sections below record the preceding release.

---

### IdentifyFibers 1.0

22 December 2026 · CellProfiler 4.2.8 · settings revision 16

[English](#using-version-10) · [Português](#resumo-em-português) · [Español](#resumen-en-español)

## Using version 1.0

IdentifyFibers traces bright fibers in 2D images and calibrated 3D stacks. Start with the [user guide](docs/manual.en.md). If you used a release candidate, keep the earlier plugin in a separate folder and save a copy of your pipeline.

| What you want to do | What changed since RC9 |
|---|---|
| Open an existing pipeline | CellProfiler updates the 3D choice to **3D volume**. The setting order stays the same. Earlier 2D pipelines open in **2D image**. |
| Compare regions in a stack | The 3D table summarizes the entire stack. Ten `FiberSummary_*` measurements are available for the image and each parent. A custom output name distinguishes the summaries of different 3D modules. |
| Use a binary mask in 3D | The plugin skips enhancement and the corresponding memory allocation. The grayscale image still supplies the intensity measurements. |
| Check your installation | Run `python verify_package.py` to detect missing, changed or obsolete plugin files. The [verification report](https://github.com/mccruz07/IdentifyFibers/blob/1.0.1/VALIDATION.md) describes validation of the seven examples and expected counts. |

### Developer notes

- Version **1.0** names the software release. Revision **16** identifies the saved CellProfiler settings. The upgrade from revision 15 changes only the name of the dimensionality choice.
- With an external binary volume, `VolumeResult.enhanced` is `None`. For multiple 3D modules, spacing keys after the first carry the output object name.
- The 2D Sato operator preserves the CellProfiler 4.2.8 finite differences. Lee thinning uses `skeletonize(method="lee")`. The criteria for tracing and separating individual fibers are unchanged from RC9.
- Shared geometry lives in `volume_geometry.py`. The recovery sequence moved from `volume_ridges.recover` to `volume._recover`.
- [build_demo.py](demo/build_demo.py) regenerates all seven pipelines. The historical reports remain in the separate RC9 archive.

## Resumo em português

Abra uma cópia do pipeline antigo no CellProfiler 4.2.8 e confira a calibração. A opção de volume passou a se chamar **3D volume**. A revisão 16 identifica o formato dos parâmetros salvos. A versão do plugin é **1.0**.

A tabela 3D resume toda a pilha. As dez novas medidas também podem ser exportadas por região. Se você fornecer uma máscara binária em 3D, o plugin dispensa o realce e continua medindo as intensidades na imagem em tons de cinza. Os critérios de rastreamento e separação das fibras foram mantidos.

[Manual](docs/manual.pt-BR.md) · [Resultados e limites](VALIDATION.md#português)

## Resumen en español

Abra una copia del pipeline anterior en CellProfiler 4.2.8 y compruebe la calibración. La opción de volumen ahora se llama **3D volume**. La revisión 16 identifica el formato de los ajustes guardados. La versión del plugin es **1.0**.

La tabla 3D resume toda la pila. También puede exportar las diez nuevas medidas por región. Si proporciona una máscara binaria en 3D, el plugin omite el realce y sigue midiendo las intensidades en la imagen en escala de grises. Se mantienen los criterios de trazado y separación de las fibras.

[Manual](docs/manual.es.md) · [Resultados y límites](VALIDATION.md#español)

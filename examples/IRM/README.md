# One annotated field · Um campo anotado · Un campo anotado

[Pipeline](IRM_Coherence.cppipe) · [Image](input/IRM_000_inverted.tif) · [Reference masks](IRM_000_reference.npz)

## English

The small bright structures in this field are reconstituted microtubules. Open the pipeline in CellProfiler 4.2.8, drag only the TIFF from `input/` into **Images** and choose an empty output folder. In **Test Mode**, pick a short filament and a pair of touching filaments. Check both the centerline and the region. Run **Analyze Images** to export tables and a binary skeleton. Compare **Coherence hysteresis** with **Ridge hysteresis** in a second folder.

The supplied TIFF is already inverted. Do not invert it again. Its intensities refer to the transformed green channel. The reference run detects **71 objects** and the annotation contains **65 masks**. Similar counts alone do not demonstrate correct pairing. This field was used during development. It is an installation check.

## Português

As estruturas claras correspondem a microtúbulos reconstituídos. Abra o pipeline no CellProfiler 4.2.8, arraste somente o TIFF de `input/` para **Images** e escolha uma pasta de saída vazia. Em **Test Mode**, localize um microtúbulo curto e dois que se tocam. Examine o eixo e o contorno. Use **Analyze Images** para exportar as tabelas e o esqueleto binário. Compare **Coherence hysteresis** e **Ridge hysteresis** em pastas separadas.

A imagem já está invertida. As intensidades referem-se ao canal verde transformado. A execução de referência detecta **71 objetos** e a anotação contém **65 máscaras**. A proximidade das contagens não comprova que cada objeto foi identificado corretamente. Este campo de desenvolvimento serve para conferir a instalação.

## Español

Las estructuras brillantes corresponden a microtúbulos reconstituidos. Abra el pipeline en CellProfiler 4.2.8, arrastre solo el TIFF de `input/` a **Images** y elija una carpeta de salida vacía. En **Test Mode**, identifique un microtúbulo corto y dos que se toquen. Examine el eje y el contorno. Use **Analyze Images** para exportar las tablas y el esqueleto binario. Compare **Coherence hysteresis** y **Ridge hysteresis** en carpetas distintas.

La imagen ya está invertida. Las intensidades corresponden al canal verde transformado. La ejecución de referencia detecta **71 objetos** y la anotación contiene **65 máscaras**. Dos recuentos parecidos no garantizan una identificación correcta. Este campo de desarrollo permite comprobar la instalación.

## Reference data and credit

Koddenbrock M, Westerhoff J, Fachet D, Reber S, Gers FA, Rodner E. [Synthetic data enables human-grade microtubule analysis with foundation models for segmentation](https://doi.org/10.1371/journal.pcbi.1013901). *PLOS Computational Biology* (2026). [Real IRM dataset, HTW-KI-Werkstatt](https://huggingface.co/datasets/HTW-KI-Werkstatt/IRM-in-vitro-microtubules/tree/e369c376628b0157420a4f6e120bb69b302296a0). Image and masks adapted under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). The source authors have not endorsed this plugin.

Source row `irm_in_vitro_microtubules_0`. Green channel converted to float32 as `1 - G/255`, no resizing. Reference masks decoded without spatial changes into the boolean array `masks` in the NPZ file. The array has shape (65, 512, 512). Manual masks may overlap. The plugin assigns each region pixel to at most one object. The pipeline never reads the NPZ file.

| Check | CellProfiler 4.2.8 reference run |
|---|---:|
| Field size | 512 × 512 px |
| Width range and minimum length | 1–8 px and 15 px |
| Pixels in the exported skeleton | 4555 |
| Region Dice, union of all masks | 0.7536 |
| One-to-one instance Dice with unmatched objects penalized | 0.5805 |
| Matched pairs at IoU ≥ 0.50 | 36 |

The last three rows require the separate validation scripts. The binary skeleton exported by the pipeline represents paths before final filtering. It cannot recover individual IDs.

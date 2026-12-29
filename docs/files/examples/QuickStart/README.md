# IdentifyFibers 2.0.0rc1 · QuickStart

[Português](#português) · [English](#english) · [Español](#español)

| Pipeline | 2D · 3 paths | 3D · 2 paths |
|---|---|---|
| Field | [Field.tif](2D/input/Field.tif) | [Field.ome.tif](3D/input/Field.ome.tif) |
| Run | [Run.cppipe](2D/Run.cppipe) | [Run.cppipe](3D/Run.cppipe) |
| Preview | [Preview.cppipe](2D/Preview.cppipe) | [Preview.cppipe](3D/Preview.cppipe) |
| Fixed | [Fixed.cppipe](2D/Fixed.cppipe) | [Fixed.cppipe](3D/Fixed.cppipe) |
| Reference | [Reference.cppipe](2D/Reference.cppipe) | [Reference.cppipe](3D/Reference.cppipe) |
| Standard | [Standard.tif](2D/reference/Standard.tif) | [Standard.ome.tif](3D/reference/Standard.ome.tif) |

## Português

Em cada teste, abra um pipeline do quadro e adicione o **Field** da mesma coluna a **Images**. Apenas para **Reference**, acrescente também **Standard**. Mantenha os nomes originais dos arquivos e escolha uma pasta vazia por teste. Os sinais são simulados.

1. **Run** mede perfis e traça as fibras. Use **Step** no **Test Mode**. Depois, saia do modo de teste e use **Analyze Images** para exportar os CSV. O exemplo 2D deve produzir três fibras. O 3D contém duas fibras em planos distintos.
2. **Preview** mede perfis sem traçar objetos. Espere apenas a tabela da imagem, com colunas `FiberSurvey_*`. Os 57 perfis do exemplo 2D e os 78 do volume provêm de várias posições nas mesmas fibras.
3. **Fixed** usa os valores completos de **Run**. Compare os dois arquivos `Fibers.csv` no mesmo computador. Em `Image.csv`, `FiberSetup_Source` muda de 1 para 0.
4. **Reference** estima a faixa em um padrão propositalmente mais fino e mede **Field**. Observe `FiberSetup_Source = 2` e o novo limite superior. Em um estudo, escolha uma referência representativa, adquirida com a mesma amostragem.

## English

Open a pipeline and add the **Field** from the same column to **Images**. For **Reference** only, also add **Standard**. Keep the filenames and choose an empty output directory for each run. All signals are simulated.

1. **Run** surveys and traces. Use **Step** in **Test Mode**, then exit test mode and run **Analyze Images** to write CSVs. Expect three fibers in 2D and two at different depths in 3D.
2. **Preview** produces only an image table with `FiberSurvey_*`. The 57 profiles in 2D and 78 across the volume are repeated sections of the same few fibers.
3. **Fixed** repeats the full precision settings from **Run**. Compare `Fibers.csv` on the same machine. In `Image.csv`, `FiberSetup_Source` changes from 1 to 0.
4. **Reference** samples a deliberately narrower standard and measures **Field**. Look for `FiberSetup_Source = 2` and a lower upper bound. For a study, choose a representative reference acquired with the same sampling.

## Español

Abra un pipeline y añada a **Images** la imagen **Field** de la misma columna. Solo para **Reference**, añada también **Standard**. Mantenga los nombres originales y seleccione una carpeta vacía para cada prueba. Todas las señales son simuladas.

1. **Run** estima las anchuras y traza las fibras. Pulse **Step** en **Test Mode**. Salga del modo de prueba y pulse **Analyze Images** para guardar los CSV. Debería obtener tres fibras en 2D y dos a distintas profundidades en 3D.
2. **Preview** genera solo la tabla de imagen con `FiberSurvey_*`. Los 57 perfiles en 2D y los 78 en el volumen son secciones repetidas de las mismas fibras.
3. **Fixed** repite los valores de **Run** con toda su precisión. Compare los archivos `Fibers.csv` en el mismo equipo. En `Image.csv`, `FiberSetup_Source` pasa de 1 a 0.
4. **Reference** estima el intervalo en un patrón deliberadamente más fino y mide **Field**. Observe `FiberSetup_Source = 2` y el límite superior más bajo. Para su estudio, elija una referencia representativa con el mismo muestreo.

### CellProfiler 4.2.8 · Linux

| Input | Median FWHM | Filter widths | X / Y / Z |
|---|---:|---:|---|
| 2D · Field | 7.243 px | 1–13 px | — |
| 2D · Standard | 3.777 px | 1–7 px | — |
| 3D · Field | 2.829 µm | 1.415–5.658 µm | 0.50 / 0.25 / 0.80 µm |
| 3D · Standard | 1.068 µm | 0.50–2.00 µm | 0.50 / 0.25 / 0.80 µm |

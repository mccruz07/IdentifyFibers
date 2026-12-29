# Inspect the same field in two modes

**1.0.1** · [Coherence hysteresis ↔ Oriented tracks](../examples/Tracks/README.md)

```bash
python tools/compare_traces.py examples/IRM/input/IRM_000_inverted.tif review_tracks --tracks --width 1 8 --length 15
```

[Português](#português) · [Español](#español) · [English](#english)

## English

Try the [2D comparison](../examples/Review/Inspect.html) after extraction. Select A, find object **154** and locate its contact with **161**. Follow the nine shared sites from X = 359, Y = 241 px. Hide the colors to see the intensity between the two paths. Compare with B at the same position. IDs can change between runs.

**Start in CellProfiler.** Save a copy of your pipeline. Run **Ridge hysteresis** and **Ridge + transverse support** on the same 2D image, or **Sato + ridge hysteresis** and **Sato + continuity** on the same volume. Change only the segmentation mode. In 3D, the *Centerlines* panel displays shared center voxels in white. A real crossing and two paths following the same fiber can both produce white sites. Look in adjacent slices.

**For a closer look**, [compare_traces.py](compare_traces.py) makes a local interactive page from one TIFF. It is optional and runs outside CellProfiler, using a Python environment with the same numerical packages. The desktop plugin does not need this command. Run the examples below from the extracted folder. Each output directory must be new.

```bash
python tools/compare_traces.py tests/fixtures/2B_D9_ROI2.tif review2d --width 1 8 --length 15
python tools/compare_traces.py demo/fiber_phantom.ome.tif review3d --spacing 0.8 0.25 0.25 --width 0.6 1.5 --length 4
```

Open `Inspect.html` in the new directory. Choose a region in A. Its buttons show how many sites fall in each region of B or in background. Choose a button to look in the opposite direction. Compare the ends of the paths in the original image. Even a small shift of the border can produce more than one match. A **Locate** button marks a center shared by two paths *within the same method*. The number in parentheses counts the sites they share. Selecting the site itself picks the region owner. **Find** can select the other path.

**Your own input.** Use one grayscale TIFF with bright fibers, a single series and a single time point, uint8, uint16 or finite floating point. For 2D, supply widths and minimum length in pixels. For 3D, provide `--spacing Z Y X` and the width and length in µm. An unlabelled page sequence is treated as Z when spacing is supplied. Check that it is not a time series. The script uses the spacing you enter even if metadata are available. Use `--contact` for the contact-check reference in 2D. Optional arguments `--angle` and `--correction` default to 35° and 1.

The tool runs the native engine on the whole unprocessed image. It does not import a pipeline, crop, ROI, parent objects or other modules. Unsigned integers use their storage range, so 12-bit data in a 16-bit file may have a different intensity scale than in CellProfiler. Compare segmentation using the same input and settings. Start with a small field for large stacks. The page embeds a display copy with 8-bit intensity, the regions and all paths. Treat the report as private if the image is private.

| File | What to look for |
|---|---|
| `Regions.csv` | Region size in pixels or voxels, path length, unique center sites, shared sites, sites owned by another object or in background. |
| `SharedCenters.csv` | One row per site visited by distinct IDs in a mode. Z, Y and X start at zero. For 2D, Z is zero. A single path returning to a site counts once. |
| `Overlaps.csv` | Exact region intersections between modes. ID 0 indicates background. Background on both sides is omitted. |
| `Settings.json` | Modes, units, dimensions, parameters and SHA-256 of the numerical input after loading. |

## Português

Após a extração, abra o [comparador 2D](../examples/Review/Inspect.html). Selecione A, procure o objeto **154** e localize o contato com o **161**. Acompanhe os nove pontos comuns a partir de X = 359, Y = 241 px. Oculte as cores para examinar a intensidade entre os trajetos. Compare com B na mesma posição. Os IDs podem mudar entre análises.

**Comece no CellProfiler.** Duplique o pipeline e altere apenas a segmentação. Em 2D, compare **Ridge hysteresis** e **Ridge + transverse support**. Em 3D, compare **Sato + ridge hysteresis** e **Sato + continuity**. Os pontos brancos em *Centerlines* no painel 3D mostram coincidências entre trajetos. Uma interseção verdadeira pode gerar um ponto branco. Se uma sequência de pontos acompanhar a mesma faixa, confira as fatias vizinhas antes de interpretar o comprimento ou a intensidade.

**Para localizar cada contato**, use os [dois comandos de exemplo](#english) na pasta extraída. É uma ferramenta opcional, executada em um ambiente Python com as bibliotecas numéricas do CellProfiler. Quem só usa a interface pode comparar as duas janelas do módulo. Abra `Inspect.html` na nova pasta. Clique em uma região em A. Os botões informam quantos pixels ou voxels dela ficaram em cada região de B ou no fundo. Escolha um ID para fazer a leitura inversa. Uma pequena mudança de contorno pode gerar vários parceiros. **Locate** localiza uma coordenada compartilhada por dois trajetos do mesmo modo. O número entre parênteses soma os pontos comuns do par. Clicar na posição seleciona o dono da região. **Find** permite escolher o outro ID.

**Para usar suas imagens**, escolha um TIFF de uma série e um tempo, em tons de cinza com fibras claras, de 8 ou 16 bits sem sinal ou de ponto flutuante finito. Em 2D, `--width` e `--length` recebem as larguras e o comprimento mínimo em pixels. Em 3D, informe também `--spacing Z Y X` nessa ordem e use µm em todos os tamanhos. O programa usa os valores digitados. Confira se uma sequência sem eixos identificados corresponde a Z. A opção `--contact` troca a referência 2D por Ridge + contact check. Os padrões de `--angle` e `--correction` são 35° e 1.

O programa usa a imagem inteira, sem ler o pipeline, os objetos de origem, a máscara ou os módulos anteriores. A normalização dos inteiros usa a faixa do tipo de armazenamento. Arquivos de 12 bits armazenados em 16 bits podem ter intensidades em outra escala no CellProfiler. Use pastas de saída novas. Em grandes pilhas, comece com um campo pequeno. A página incorpora a imagem para visualização em 8 bits, as regiões e os trajetos. Mantenha o relatório privado se a imagem for confidencial.

`Regions.csv` traz a área ou o volume em pixels ou voxels, o comprimento e a contagem de posições centrais, incluindo as compartilhadas, as de outro objeto e as que ficam no fundo. As categorias podem coincidir. `SharedCenters.csv` traz as coordenadas Z, Y e X a partir de zero, o ID da região e os trajetos que a visitam. Um retorno do mesmo trajeto não conta como compartilhamento. `Overlaps.csv` relaciona os IDs por interseção das regiões. O ID 0 é fundo. `Settings.json` registra dimensões, unidades, parâmetros e a assinatura dos dados lidos.

## Español

Tras extraer el ZIP, abra el [comparador 2D](../examples/Review/Inspect.html). Seleccione A, busque el objeto **154** y localice su contacto con el **161**. Siga los nueve puntos comunes a partir de X = 359, Y = 241 px. Oculte los colores para examinar la intensidad entre los trayectos. Compare con B en la misma posición. Los identificadores pueden cambiar entre análisis.

**Empiece en CellProfiler.** Duplique el pipeline y cambie solo la segmentación. Compare **Ridge hysteresis** y **Ridge + transverse support** en 2D o **Sato + ridge hysteresis** y **Sato + continuity** en 3D. En la vista 3D de *Centerlines*, los puntos blancos indican posiciones compartidas. Un cruce real puede producir un punto blanco. Si varios puntos siguen una misma banda, examine los cortes adyacentes antes de interpretar la longitud o la intensidad.

**Para localizar los contactos**, ejecute los [dos ejemplos](#english) en la carpeta extraída. Es una herramienta opcional que utiliza un entorno Python con las bibliotecas numéricas de CellProfiler. También puede comparar directamente las ventanas del módulo. Abra `Inspect.html` en la carpeta nueva. Seleccione una región en A. Los botones muestran cuántos píxeles o vóxeles coinciden con cada región de B o con el fondo. Seleccione un identificador para invertir la comparación. Un pequeño cambio de contorno puede generar varias coincidencias. **Locate** señala una posición compartida por dos trayectos del mismo modo. La cifra entre paréntesis indica cuántas posiciones comparten. Al pulsar en esa posición se selecciona el propietario de la región. **Find** permite elegir el otro trayecto.

**Para sus imágenes**, elija un TIFF en escala de grises con fibras brillantes, una serie y un instante, de 8 o 16 bits sin signo o de coma flotante con valores finitos. En 2D indique las anchuras y la longitud mínima en píxeles con `--width` y `--length`. En 3D indique también `--spacing Z Y X` en ese orden y exprese todos los tamaños en µm. El programa usa los valores introducidos. Compruebe que las páginas sin ejes identificados correspondan a Z. Use `--contact` para comparar con Ridge + contact check en 2D. Los valores predeterminados de `--angle` y `--correction` son 35° y 1.

La herramienta procesa la imagen entera. No importa el pipeline, los objetos de origen, la máscara ni los módulos anteriores. Los enteros se normalizan según el intervalo del tipo de almacenamiento. Los datos de 12 bits guardados en 16 bits pueden tener otra escala de intensidad en CellProfiler. Elija una carpeta de salida nueva. Para volúmenes grandes, empiece con un campo pequeño. La página contiene una copia de la imagen en 8 bits para visualizarla, las regiones y los trayectos. Proteja el informe si la imagen es confidencial.

`Regions.csv` contiene el área o el volumen en píxeles o vóxeles, la longitud y el recuento de posiciones centrales, incluidas las compartidas, las de otro objeto y las del fondo. Las categorías pueden coincidir. `SharedCenters.csv` indica las coordenadas Z, Y y X desde cero, el propietario de la región y los trayectos de cada contacto. Si un trayecto vuelve al mismo punto, esa visita no cuenta como un cruce. `Overlaps.csv` relaciona los identificadores mediante las intersecciones de las regiones. El identificador 0 corresponde al fondo. `Settings.json` registra dimensiones, unidades, parámetros y la firma de los datos leídos.

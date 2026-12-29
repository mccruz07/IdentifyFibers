# IdentifyFibers · 2D

[Inspect.html](Inspect.html) · [Ridge](../../demo/Fiber2D_ridge.cppipe) · [Contact](../../demo/Fiber2D_contact.cppipe) · [TIFF](input) · [Python](build.py)

## Português

Abra **Inspect.html** no navegador. Selecione a fibra 161, clique em **Ampliar fibra** e alterne entre **Original**, **Trajetos** e **Regiões**. Compare com a fibra 154. Nove dos 21 pixels centrais distintos da 161 são compartilhados. O inspetor trabalha com quatro campos pré-calculados, sem conexão à internet. A exportação CSV inclui a fração calculada a partir das coordenadas em ambos os modos.

No CellProfiler, carregue a pasta **input** e execute os pipelines Ridge e Contact em pastas de saída separadas. O arquivo **Approach** representa duas fontes próximas e passa de três para dois trajetos. Em **Coincident**, as fontes se confundem no centro. Em **Interrupted**, apagamos parte da fonte inferior. Em ambos permanecem três trajetos. Os três controles são simulações. O campo real está em **tests/fixtures** e não tem anotação manual de identidade neste pacote.

## English

Open **Inspect.html** locally in a browser. Select #161, click **Ampliar fibra** to zoom and switch between **Original**, **Trajetos** (centerlines) and **Regiões** (objects). Compare #154. Nine of the 21 distinct center pixels of #161 are shared. The inspector contains four precomputed fields. Its CSV reports the coordinate-derived fraction for both modes.

In CellProfiler load the **input** folder. Run the Ridge and Contact pipelines into separate output folders. The two sources in **Approach** give three paths with Ridge and two after refitting. In **Coincident** the sources merge in the middle. In **Interrupted** part of the lower source was removed. Both still yield three paths. All three controls are simulations. The real image in **tests/fixtures** has no manual identity annotation in this package.

## Español

Abra **Inspect.html** en el navegador. Seleccione la fibra 161, pulse **Ampliar fibra** y alterne entre **Original**, **Trajetos** (líneas centrales) y **Regiões** (objetos). Compárela con la fibra 154. Nueve de los 21 píxeles centrales distintos de la 161 son compartidos. El inspector contiene cuatro campos precalculados. El CSV incluye la fracción calculada a partir de las coordenadas en ambos modos.

En CellProfiler cargue la carpeta **input**. Ejecute los pipelines Ridge y Contact en carpetas de salida separadas. En **Approach** hay dos fuentes próximas y se pasa de tres a dos trayectorias. En **Coincident** las fuentes coinciden en el centro. En **Interrupted** se eliminó parte de la fuente inferior. En ambos casos se mantienen tres trayectorias. Los tres controles son simulaciones. La imagen real está en **tests/fixtures** y no tiene anotaciones manuales de identidad en este paquete.

## TIFF → HTML

```bash
python tools/inspect_contacts.py tests/fixtures/2B_D9_ROI2.tif review.html
python tools/inspect_contacts.py input.tif result.html --min-width 1 --max-width 8 --factor 1 --length 15
```

**PT-BR** · Opcional. Execute na raiz do pacote, em um ambiente Python com a pilha científica do CellProfiler. Troque `input.tif` pelo seu arquivo de um único plano de intensidade, sem canais adicionais, de 8 ou 16 bits sem sinal. O utilitário repete a análise em todo o campo nos dois modos. Informe os parâmetros em pixels e o fator de correção do limiar. Ele não lê o pipeline nem aplica módulos anteriores, máscaras ou recortes. A visualização usa a escala inteira do tipo de dado e pode parecer escura em imagens com baixa amplitude. O HTML contém os pixels da imagem. Preserve a confidencialidade do arquivo.

**EN** · Optional. From the package root, use Python with the CellProfiler scientific stack. Replace `input.tif` with one unsigned 8- or 16-bit grayscale plane. This tool runs both modes on the whole field using widths and length in pixels and the given threshold correction. It does not read your pipeline or apply upstream processing, crops or masks. It displays the full bit range, so low signals may appear dark. The HTML contains the image itself. Treat it as confidential.

**ES** · Opcional. Ejecute desde la raíz del paquete en Python con las bibliotecas científicas de CellProfiler. Sustituya `input.tif` por un plano en escala de grises de 8 o 16 bits sin signo. Ambos métodos analizan todo el campo con las anchuras y la longitud en píxeles y el factor de corrección indicado. La herramienta no carga el pipeline ni aplica operaciones previas, máscaras o recortes. Se muestra todo el rango de bits, por lo que la señal débil puede verse oscura. El HTML incluye la imagen. Mantenga su confidencialidad.

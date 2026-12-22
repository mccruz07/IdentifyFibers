# IdentifyFibers 1.0

**Español** · [Português](README.pt-BR.md) · [English](README.md)

Trace fibras en una imagen de microscopía o en una pila Z y mida la longitud, la anchura aparente, la orientación y la intensidad de cada objeto. IdentifyFibers funciona en **CellProfiler 4.2.8** con las bibliotecas que ya incluye el programa. Combina el realce de Sato con un método de trazado inspirado en FIRE. No requiere MATLAB.

**[Wiki em português](docs/wiki/pt-home.md) · [Wiki en español](docs/wiki/es-home.md) · [Wiki in English](docs/wiki/en-home.md)**

Para buscar, comparar trazados y calcular el espaciado 3D, abra `docs/index.html` en el navegador tras extraer el ZIP.

[Manual en español](docs/manual.es.md) · [Manual em português](docs/manual.pt-BR.md) · [English manual](docs/manual.en.md)

![Imagen de colágeno con las regiones en color, las líneas centrales y la tabla de medidas en CellProfiler](docs/assets/representative.png)

*Cómo leer la figura.* Elija una fibra en la imagen original y siga la línea de color en **Centerlines**. Para medir la longitud, compruebe si la línea llega a ambos extremos. Para medir la intensidad, revise en **Fiber regions** si la región incluye parte de la fibra vecina. La captura muestra un campo con 79 objetos. Los ejemplos siguientes usan otras imágenes.

## Instale el plugin

1. Descomprima el ZIP. En la carpeta `active_plugins`, mantenga juntos el archivo `identifyfibers.py` y la carpeta completa `identifyfibers_engine`.
2. En las preferencias de CellProfiler, seleccione esa carpeta en **Plugins Directory** y reinicie el programa.
3. Busque **IdentifyFibers** en **Object Processing**. Si ya usa otros plugins, copie ambos elementos en la carpeta que utiliza para ellos. Guarde la versión anterior en otro lugar.

## Haga una primera prueba

Abra uno de los pipelines y añada al módulo **Images** solo **la imagen de la misma fila**. Elija una carpeta de salida vacía, revise la superposición en **Test Mode** y use **Analyze Images** para generar los archivos CSV.

| Quiero probar | Pipeline | Imagen | Resultado de referencia |
|---|---|---|---|
| Una imagen 2D | [Fiber2D_demo.cppipe](demo/Fiber2D_demo.cppipe) | [2B_D9_ROI2.tif](tests/fixtures/2B_D9_ROI2.tif) | 105 objetos, longitud media de 45,502 px |
| Una pila Z | [Fiber3D_demo.cppipe](demo/Fiber3D_demo.cppipe) | [fiber_phantom.ome.tif](demo/fiber_phantom.ome.tif) | 3 trayectorias de 19,25, 20,50 y 23,68 µm |

Estos valores sirven para comprobar la instalación. Antes de analizar su propia imagen, mida la anchura de una fibra aislada. En 3D, compruebe también el tamaño del píxel y la distancia entre planos Z. La calibración del ejemplo corresponde a la pila de demostración.

[Umbral en 2D](docs/manual.es.md#2-elija-la-escala-y-el-umbral-en-2d) · [Calibración 3D](docs/manual.es.md#3-calibre-una-pila-z) · [Solución de problemas](docs/manual.es.md#5-corrija-el-problema-que-observa) · [Columnas del CSV](docs/manual.es.md#6-elija-la-medida-que-responde-a-su-pregunta) · [Cómo citar los modos de histéresis](docs/manual.es.md#cómo-citar-los-modos-de-histéresis)

## ¿Qué columna debo usar?

| Pregunta | Imagen 2D | Volumen 3D |
|---|---|---|
| ¿Cuánto mide la fibra si sigo su curvatura? | `Fiber_CenterlineLength` en px | `Fiber3D_PathLength_um` en µm |
| ¿Cuál es la anchura aparente media? | `Fiber_WidthMean` en px | `Fiber3D_ApparentWidth_um` en µm |
| ¿Cuál es la intensidad media de la región? | `Fiber_IntensityMean` | `Fiber3D_IntensityMean` |

**Atención al campo `Fiber_Length`.** Mide el eje mayor de la región 2D. Si la fibra se curva, este valor puede diferir mucho de la longitud de su trayectoria. Cuando un haz aparece como una sola franja brillante, la imagen puede no revelar cuántas fibras lo componen.

## Al actualizar

La versión 1.0 usa la revisión 16 del módulo y abre los pipelines anteriores. Compruebe la dimensión y la calibración y guarde una copia. Para verificar la integridad de los archivos, ejecute `python verify_package.py` desde la raíz del paquete.

[Pruebas y límites](VALIDATION.md#resultados-y-límites) · [Cambios](CHANGELOG.md#resumen-en-español) · [Créditos y referencia de FIRE](NOTICE.txt) · [Licencia BSD](LICENSE) · [Licencia de FIRE](LICENSE_FIRE.txt)

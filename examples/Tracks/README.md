# Oriented tracks · 2D

[CellProfiler 4.2.8](IRM_Oriented.cppipe) · [IRM 000 TIFF](../IRM/input/IRM_000_inverted.tif) · [Inspect.html](Compare/Inspect.html) · [CSV](Compare/Regions.csv) · [Data and license](../IRM/README.md)

[Português](#português) · [English](#english) · [Español](#español)

## Português

**O que fazer quando um traçado troca de fibra no cruzamento?** Abra **IRM_Oriented.cppipe** e adicione apenas o TIFF já invertido de **examples/IRM/input**. Em outro diretório, rode **IRM_Coherence.cppipe** sobre o mesmo campo. Na referência em Linux, os dois modos produziram 80 e 71 objetos, respectivamente, para 65 máscaras. Essas contagens servem para verificar a instalação. Siga as duas pontas de um microtúbulo para avaliar sua identidade.

Em **Threshold method**, escolha **Oriented tracks**. Meça a largura perpendicularmente a uma fibra isolada. Aumentar as larguras favorece estruturas espessas e pode fundir vizinhas. Em **Minimum fiber length**, um valor alto também alonga o filtro e pode eliminar curvas. Reduza o valor para procurar fibras curtas e confira se surgiram fragmentos. Use **Maximum crossing deflection** para limitar mudanças de direção. Aumente com cuidado se os eixos pararem em curvas. Ajuste um valor por vez e confirme em outras imagens.

Em **Show advanced settings**, ative **Create a 2D tracing review image?**. O branco indica posições compartilhadas por eixos. A área de cada pixel continua atribuída a um objeto. **Fiber_SharedCenterPixels** conta as posições distintas que cada eixo aceito compartilha com outros. **FiberEvidence_CrowdedGroups** conta grupos com mais de 16 pontas em competição para os quais o programa evitou uma união. Zero não garante identidades corretas.

O modo usa um banco de filtros direcionais gaussianos com larguras e comprimento definidos pelo usuário. Ele preserva máximos angulares distintos no mesmo pixel, liga vizinhos recíprocos e busca o conjunto de ligações compatíveis de maior peso em cada grupo pequeno. Em empates exatos, conserva só as ligações comuns a todas as soluções ótimas. Verifica as extremidades e o contraste transversal na imagem normalizada. Um vale visível pode separar duas fibras paralelas. O detector não mede a função de espalhamento do microscópio e não recupera detalhe abaixo da resolução.

## English

**Does a trace switch to a neighboring filament?** Open **IRM_Oriented.cppipe**. Add only the already inverted TIFF from **examples/IRM/input**. Run **IRM_Coherence.cppipe** on the same field in a different directory. The Linux controls return 80 and 71 objects, respectively, for 65 annotated masks. Use counts to check installation. Follow the two ends of one microtubule to check identity.

Choose **Oriented tracks** in **Threshold method**. Measure width across an isolated filament. Increasing the widths favors thicker structures and may merge neighbors. Increasing **Minimum fiber length** also lengthens the filter and can hide bends. Reduce it for short fibers, then look for new fragments. **Maximum crossing deflection** limits changes in direction. Increase it cautiously when paths stop at bends. Change one setting at a time and verify on separate images.

Under **Show advanced settings**, enable **Create a 2D tracing review image?**. White marks shared center pixels. Each region pixel still has one owner. **Fiber_SharedCenterPixels** counts the distinct pixels an accepted path shares with other accepted paths. **FiberEvidence_CrowdedGroups** counts competing groups with over 16 tips where additional joining was skipped. Zero does not guarantee correct identities.

This detector uses elongated Gaussian filters at multiple angles. It retains distinct orientation peaks at one pixel, links reciprocal neighbors and solves for a maximum-weight set of compatible connections per small group. Exact ties keep only connections common to all optimum solutions. The detector checks endpoints and flank contrast on the normalized signal. A resolved valley can separate adjacent filaments. It does not estimate the microscope point spread function or recover subresolution structure.

## Español

**¿Cambia el trazado de fibra en un cruce?** Abra **IRM_Oriented.cppipe**. Añada solo el TIFF ya invertido de **examples/IRM/input**. Ejecute **IRM_Coherence.cppipe** en el mismo campo y guarde los resultados en otra carpeta. Los controles en Linux producen 80 y 71 objetos, respectivamente, para 65 máscaras. Use los recuentos para verificar la instalación. Siga ambos extremos de un microtúbulo para evaluar su identidad.

Elija **Oriented tracks** en **Threshold method**. Mida el ancho perpendicular a una fibra aislada. Aumentar los anchos favorece fibras gruesas y puede unir vecinas. Aumentar **Minimum fiber length** también alarga el filtro y puede ocultar curvas. Redúzcalo para buscar fibras cortas y compruebe si aparecen fragmentos. **Maximum crossing deflection** limita los cambios de dirección. Auméntelo con cuidado si el trazado se detiene en las curvas. Cambie un valor cada vez y compruébelo en otras imágenes.

En **Show advanced settings**, active **Create a 2D tracing review image?**. Los puntos blancos indican centros compartidos. Cada píxel de región sigue asignado a un solo objeto. **Fiber_SharedCenterPixels** cuenta las posiciones distintas que cada eje aceptado comparte con otros. **FiberEvidence_CrowdedGroups** cuenta los grupos con más de 16 extremos en competencia donde se omitió la unión adicional. Un valor de cero no garantiza una identidad correcta.

Se aplican filtros gaussianos alargados en distintos ángulos. El detector conserva varios máximos angulares por píxel, enlaza vecinos recíprocos y busca el conjunto de enlaces compatibles de mayor peso en cada grupo pequeño. En empates exactos conserva solo los enlaces comunes a todas las soluciones óptimas. Comprueba los extremos y el contraste transversal en la señal normalizada. Un valle visible puede separar fibras paralelas. El método no estima la función de dispersión del microscopio ni recupera detalles por debajo de la resolución.

### Local TIFF · 2D

```bash
python tools/compare_traces.py examples/IRM/input/IRM_000_inverted.tif review_tracks --tracks --width 1 8 --length 15
```

[Offline TIFF inspector](../../tools/COMPARE.md) · [Protocol](../../RELATORIO.md) · [Test controls](../../VALIDATION.md)

Koddenbrock M, Westerhoff J, Fachet D, Reber S, Gers FA, Rodner E. [Paper](https://doi.org/10.1371/journal.pcbi.1013901) · [IRM dataset](https://huggingface.co/datasets/HTW-KI-Werkstatt/IRM-in-vitro-microtubules/tree/e369c376628b0157420a4f6e120bb69b302296a0) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Inverted green channel and predicted centerlines and labels.

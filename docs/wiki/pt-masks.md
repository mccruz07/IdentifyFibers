# Regiões e máscaras

[Visão geral](pt-home.md)　/　**Português** · [Español](es-masks.md) · [English](en-masks.md)

**Quero medir as fibras dentro de cada região de tecido.** Em **Analyze fibers in**, selecione **Within objects** e escolha os objetos que delimitam as regiões em **Select parent objects**. Eles precisam estar definidos antes do IdentifyFibers e não podem se sobrepor. Uma fibra que atravessa duas regiões pode contribuir com um segmento em cada uma. Para seguir a fibra pelo campo, use **Entire image**.

**Já tenho uma máscara binária.** Mantenha a imagem em tons de cinza como entrada para medir a intensidade e forneça a máscara no campo separado. Confira se as imagens têm o mesmo tamanho e estão alinhadas.

| Modo | O que acontece com a máscara |
|---|---|
| **CellProfiler binary image** em 2D | A máscara define o primeiro plano. O fechamento e o filtro de área continuam ativos. Use raio 0 e área mínima 1 px² para evitar essas duas alterações. O realce Sato continua disponível para inspeção. |
| **CellProfiler binary volume** em 3D | A máscara precisa ter o mesmo espaçamento da pilha. O módulo pula o realce e não produz `FiberEnhanced`. A largura máxima ainda ajuda a estimar a direção nos encontros entre fibras. |

[Calibração 3D](pt-3d.md) · [Visão geral](pt-home.md) · [Solução de problemas](pt-troubleshoot.md)

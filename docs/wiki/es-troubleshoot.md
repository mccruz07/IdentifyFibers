# Solución de problemas

[Vista general](es-home.md)　/　[Português](pt-troubleshoot.md) · **Español** · [English](en-troubleshoot.md)

Compare los mismos puntos antes y después de cada cambio. En **Show advanced settings?**, elija **Yes** para ver los controles adicionales. Al ocultarlos, se conservan los valores configurados.

| Qué observa | Primera prueba | Qué comprobar después |
|---|---|---|
| Una fibra termina a mitad de un tramo visible | Compare el realce con la imagen original. Pruebe la histéresis antes de reducir la longitud mínima. | ¿La trayectoria recuperada sigue la señal? ¿Alguna conexión atraviesa una región sin señal? |
| Dos fibras paralelas forman una franja ancha | Examine perfiles de intensidad perpendiculares a las fibras en varios puntos. En 2D, pruebe **Closing radius** con un valor de 0. | Si persisten dos picos, compare con el modo Ridge. Si solo hay un pico, registre la separación como incierta. |
| Dos colores recorren la misma fibra | Siga cada color hasta ambos extremos y, en 3D, examine los planos vecinos. | Un contacto breve puede ser un cruce. Un tramo largo compartido puede indicar que la fibra se trazó dos veces. |
| La línea es correcta, pero la región invade la fibra vecina | En 2D, ajuste **Direction guidance for object boundaries**. | El límite debe seguir la señal. Este ajuste conserva la trayectoria y la anchura estimada en la máscara. |
| Hay muchos puntos o tramos cortos | Para manchas aisladas en 2D, aumente el área mínima. Para trayectorias cortas, aumente la longitud mínima. | Compruebe si las ramas cortas que le interesan siguen presentes. |

### Controles avanzados

| Control y valor inicial | Cómo decidir |
|---|---|
| **Maximum crossing deflection** · 35° en 2D y 3D | Reduzca el ángulo si la línea salta de una fibra a otra en un cruce. Auméntelo si abandona una curva visible. Revise otro cruce después del ajuste. |
| **Number of enhancement scales** · 4 | Más escalas permiten evaluar mejor las anchuras intermedias y aumentan el tiempo de procesamiento. Con 1, solo la anchura mínima define la escala. |
| **Closing radius** · 1 px | Aumentar el radio rellena huecos pequeños y puede unir fibras vecinas. Reducirlo mantiene las separaciones. |
| **Minimum segmented area** · 10 px² | Elimina componentes pequeños antes del trazado. En esta etapa, una rama corta conectada a una red grande forma parte de la red. |
| **Minimum points for branch direction** · 5 | Más puntos suavizan las irregularidades. Con menos puntos, la línea sigue mejor las curvas cerradas, pero también es más sensible al ruido. La anchura local influye en el tamaño de la ventana. |
| **Direction guidance for object boundaries** · 1 | Aumentar el valor favorece la expansión perpendicular a la trayectoria. Reducirlo da más peso a la distancia y la intensidad. Con cero, la dirección deja de influir. |
| **Lower threshold bound** y **Upper threshold bound** · 0 y 1 | Elevar el límite inferior evita umbrales automáticos muy bajos. Reducir el superior limita los muy altos. Solo hay cambios si el valor calculado cae fuera del intervalo. |
| **Neighbor search radius** · 30 px | Aumentar el radio incluye más centroides y reduce el número de fibras aisladas. El radio solo afecta a las medidas de vecindad. |

Salvo el ángulo de desviación, los controles de esta tabla corresponden al análisis 2D.

[Regiones y máscaras](es-masks.md) · [Vista general](es-home.md) · [Medidas y CSV](es-metrics.md)

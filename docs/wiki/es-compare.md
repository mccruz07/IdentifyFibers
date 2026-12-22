# Comparar métodos

[Vista general](es-home.md)　/　[Português](pt-compare.md) · **Español** · [English](en-compare.md)

Use la imagen de la primera prueba. Compare [demo/Fiber2D_demo.cppipe](../../demo/Fiber2D_demo.cppipe), [demo/Fiber2D_hysteresis.cppipe](../../demo/Fiber2D_hysteresis.cppipe) y [demo/Fiber2D_ridge.cppipe](../../demo/Fiber2D_ridge.cppipe) en carpetas de salida separadas.

| Método | Objetos | Longitud media | Cobertura |
|---|---:|---:|---:|
| Otsu | 105 | 45,502 px | 77,6 % |
| Directional hysteresis | 221 | 48,094 px | 81,2 % |
| Ridge hysteresis | 225 | 36,112 px | 65,7 % |

**Siga la franja que desciende de izquierda a derecha.** Donde se interrumpe el trazado de Otsu, ¿se ve señal en la imagen original? Amplíe la figura y compare el recorrido que siguió cada método.

![Compare el trazado de la fibra diagonal con los tres métodos de umbralización](../assets/compare.png)

*Los cuatro paneles muestran el mismo recorte. Los colores distinguen trayectorias dentro de cada panel y pueden cambiar de un método a otro. La tabla resume todo el campo.*

¿Qué método elegiría? Vuelva a las tres regiones marcadas. Con 225 objetos, ¿se recuperaron fibras antes invisibles para el programa o se dividieron fibras largas? Para decidir, siga cada línea de un extremo al otro y compruebe si aparecieron conexiones a través del fondo.

La **cobertura geométrica** es el porcentaje de píxeles del esqueleto de la máscara que se encuentran a una distancia de hasta 2 px de una trayectoria aceptada. Al cambiar el método, cambia la máscara y, por tanto, la referencia. Dos trayectorias que intercambian su identidad en un cruce pueden tener una cobertura alta. Consulte `FiberUncoveredSkeleton` para localizar los tramos que conviene revisar. Los 2 px son una tolerancia de diagnóstico. No establecen una distancia mínima entre fibras.

[Segmentación 2D](es-2d.md) · [Vista general](es-home.md) · [Calibración 3D](es-3d.md)

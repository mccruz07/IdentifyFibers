# Solução de problemas

[Visão geral](pt-home.md)　/　**Português** · [Español](es-troubleshoot.md) · [English](en-troubleshoot.md)

Compare os mesmos pontos antes e depois de cada mudança. Em **Show advanced settings?**, escolha **Yes** para ver os controles adicionais. Ao escondê-los, você mantém os valores configurados.

| O que você vê | Primeiro teste | O que conferir em seguida |
|---|---|---|
| Uma fibra termina no meio de um trecho visível | Compare o realce com a imagem original. Teste a histerese antes de reduzir o comprimento mínimo. | A trajetória recuperada segue o sinal? Alguma ligação atravessou uma região sem sinal? |
| Duas paralelas formam uma faixa larga | Examine perfis de intensidade perpendiculares às fibras em vários pontos. Em 2D, teste **Closing radius** em 0. | Se dois picos persistem, compare o modo Ridge. Se só há um pico, registre a separação como incerta. |
| Duas cores percorrem a mesma fibra | Siga cada uma até as duas pontas e, em 3D, percorra os planos vizinhos. | Um encontro breve pode ser um cruzamento. Um trecho longo compartilhado pode indicar duplicação. |
| A linha está certa, mas a região invade a vizinha | Em 2D, ajuste **Direction guidance for object boundaries**. | A fronteira deve acompanhar o sinal. Esse ajuste preserva a trajetória e a largura estimada na máscara. |
| Há muitos pontos ou trechos curtos | Para manchas isoladas em 2D, aumente a área mínima. Para trajetórias curtas, aumente o comprimento mínimo. | Confira se os ramos curtos de interesse continuam presentes. |

### Controles avançados

| Controle e padrão | Como decidir |
|---|---|
| **Maximum crossing deflection** · 35° em 2D e 3D | Reduza se a linha troca de fibra num cruzamento. Aumente se ela abandona uma curva visível. Reveja outro cruzamento após o ajuste. |
| **Number of enhancement scales** · 4 | Mais escalas amostram melhor as larguras intermediárias e aumentam o tempo. Com 1, só a largura mínima define a escala. |
| **Closing radius** · 1 px | Aumentar preenche pequenas lacunas e pode unir vizinhas. Diminuir preserva separações. |
| **Minimum segmented area** · 10 px² | Elimina componentes pequenos antes do traçado. Um ramo curto ligado a uma rede grande pertence à rede nessa etapa. |
| **Minimum points for branch direction** · 5 | Mais pontos suavizam irregularidades. Menos pontos acompanham melhor curvas fechadas e também o ruído. A largura local influencia a janela. |
| **Direction guidance for object boundaries** · 1 | Aumentar favorece a expansão perpendicular à trajetória. Diminuir dá mais peso à distância e à intensidade. Zero desativa a contribuição da direção. |
| **Lower threshold bound** e **Upper threshold bound** · 0 e 1 | Elevar o piso impede limiares automáticos muito baixos. Reduzir o teto limita os muito altos. Só há efeito se o valor ficar fora desses limites. |
| **Neighbor search radius** · 30 px | Aumentar inclui mais centroides e reduz o número de fibras isoladas. O raio só afeta as medidas de vizinhança. |

Com exceção do ângulo de desvio, os controles dessa tabela são do fluxo 2D.

[Regiões e máscaras](pt-masks.md) · [Visão geral](pt-home.md) · [Medidas e CSV](pt-metrics.md)

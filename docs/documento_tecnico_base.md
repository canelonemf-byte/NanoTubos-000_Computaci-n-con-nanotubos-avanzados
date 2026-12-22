# Documento Técnico Base: LD-Chip y Marco Cuántico-Multiescala

## 1. Ecuaciones Fundamentales del LD-Chip `[MODELO]`

### 1.1 Propagación Electromagnética en Nanoestructuras Dieléctricas
$$\nabla \times \nabla \times \mathbf{E}(\mathbf{r}) - k_0^2 \varepsilon_r(\mathbf{r})\mathbf{E}(\mathbf{r}) = i\omega\mu_0 \mathbf{J}(\mathbf{r})$$
- $\mathbf{E}(\mathbf{r})$: campo eléctrico ($\text{V}\cdot\text{m}^{-1}$); $k_0 = 2\pi/\lambda$: número de onda en el vacío ($\text{m}^{-1}$); $\varepsilon_r(\mathbf{r})$: permitividad relativa ($1$); $\omega$: frecuencia angular ($\text{rad}\cdot\text{s}^{-1}$); $\mu_0$: permeabilidad del vacío ($\text{H}\cdot\text{m}^{-1}$); $\mathbf{J}(\mathbf{r})$: densidad de corriente ($\text{A}\cdot\text{m}^{-2}$).

### 1.2 Generación de Luz Comprimida (*Squeezing*) en PPLN
$$\hat{H}_{SPDC} = i\hbar g (\hat{a}^{\dagger 2} - \hat{a}^2)$$
$$\langle \Delta \hat{X}_\theta^2 \rangle = e^{-2r} \langle \Delta \hat{X}_{vac}^2 \rangle$$
- Nivel de *squeezing* del modelo LD-Chip: $6.1\ \text{dB}$ (`[MODELO]`, `[NO_CONFIRMADO: validacion_experimental_hardware]`).

### 1.3 Transferencia Angular en Red Neuronal Difractiva Cuántica (DQNN)
$$\mathbf{E}^{(l+1)} = \mathcal{F}^{-1} \left\{ \mathcal{F} \left\{ \mathbf{E}^{(l)} \cdot t_l e^{i\phi_l} \right\} \cdot H_l \right\}$$
$$H_l(f_x, f_y) = \exp \left( i \frac{2\pi d_l}{\lambda} \sqrt{1 - (\lambda f_x)^2 - (\lambda f_y)^2} \right)$$
- Separación intercapa optimizada por diseño: $d_l = 10.00\ \mu\text{m}$ (`[MODELO]`).

### 1.4 Absorbedor Saturable Híbrido NTC-Pe ($\text{CsPbBr}_3$ + Nanotubos)
$$T(I) = \exp \left( -\frac{\alpha_{10}L_1}{1 + I/I_{sat1}} - \frac{\alpha_{20}L_2}{1 + I/I_{sat2}} \right)$$

### 1.5 Eficiencia Total de Detección SNSPD ($\text{MoSi}$ a $0.3\ \text{K}$)
$$\eta = \eta_{abs} \cdot \eta_{hs} \cdot \eta_{read}$$
- Parámetros de diseño del modelo: $\eta = 98.7\%$, cuentas oscuras $= 0.008\ \text{cps}$, $g^{(2)}(0) = 0.008$, energía por inferencia $= 1.2 \times 10^{-16}\ \text{J}$, precisión MNIST $= 98.8\%$ (`[MODELO]`, pendiente de fabricación física `[NO_CONFIRMADO: validacion_experimental_hardware]`).

## 2. Acoplamiento Químico-Biológico-Metamaterial `[MODELO]`

- **Reacción-difusión multiescala:** $\partial_t c_i = D_i \nabla^2 c_i + R_i(\mathbf{c}, T_{loc})$ con $c_i$ ($\text{mol}\cdot\text{m}^{-3}$) y $D_i$ ($\text{m}^2\cdot\text{s}^{-1}$).
- **Transducción logarítmica en biosensores:** $S_{log} = \log_{10}\left(1 + \frac{c_a}{c_{ref}}\right)$ (`1`, adimensional).
- **Optimización híbrida con regularización logarítmica:** $\mathcal{L}(\boldsymbol{\theta}) = \langle \hat{H}(\boldsymbol{\theta}) \rangle + \lambda_{log} \sum_j \log(1 + \theta_j^2)$.

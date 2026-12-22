# Compendio Tabular de Ecuaciones Consolidadas (SI)

**Proyecto:** MEI-RIT v2.0 + AGs-Core v3.6.1  
**Responsable:** Lázaro López Paz (El Prat de Llobregat, Barcelona, España) & Inteligencia Artificial

| Dominio | Ecuación (SI) | Estado | Variables y Unidades |
| :--- | :--- | :--- | :--- |
| **Acoplamiento RF (MRCO v1.2)** | $$\eta(a,f,h,\xi_\omega)=\operatorname{clip}\big(G(a,f,h)\Phi(\xi_\omega)\Pi(h)L(h),\eta_{\min},\eta_{\max}\big)$$ | `[MODELO]` | $a,h\;[\text{m}]$, $f,\xi_\omega\;[\text{adim.}]$ |
| **Impedancia Compleja** | $$S_{11}(\omega)=\frac{Z_s(\omega)+Z_{\text{medio}}(\omega)-Z_0}{Z_s(\omega)+Z_{\text{medio}}(\omega)+Z_0}$$ | `[MODELO]` | $Z_s,Z_{\text{medio}},Z_0\;[\Omega]$, $S_{11}\;[\text{adim.}]$ |
| **Óptica Iónica (Child-Langmuir)** | $$J_{\max}=\frac{4\varepsilon_0}{9}\sqrt{\frac{2e}{M_i}}\frac{V_T^{3/2}}{l_e^2}$$ | `[HECHO]` | $J_{\max}\;[\text{A/m}^2]$, $V_T\;[\text{V}]$, $l_e\;[\text{m}]$, $M_i\;[\text{kg}]$ |
| **Erosión Sputtering (Yamamura)** | $$Y_n(E)=\frac{AE^{0{,}474}}{1+BE^{0{,}3}}\left(1-\sqrt{\frac{E_{\text{th}}}{E}}\right)^{2{,}5}$$ | `[MODELO]` | $E,E_{\text{th}}\;[\text{eV}]$, $Y_n\;[\text{mm}^3/\text{C}]$ `[NO_CONFIRMADO: A,B,E_th I+]` |
| **Química Cuántica (VQE)** | $$E_0(\mathbf{R},\tilde{\mathbf{E}})=\min_{\boldsymbol{\theta}}\langle\psi(\boldsymbol{\theta})|\hat{H}_0-\hat{\boldsymbol{\mu}}\cdot\operatorname{Re}(\tilde{\mathbf{E}})|\psi(\boldsymbol{\theta})\rangle$$ | `[MODELO]` | $E_0,\hat{H}_0\;[\text{J}]$, $\tilde{\mathbf{E}}\;[\text{V/m}]$, $\hat{\boldsymbol{\mu}}\;[\text{C}\cdot\text{m}]$ |
| **IA Local (AGsGPT + LoRA)** | $$\mathbf{h}=W_0\mathbf{x}+\frac{\alpha_{\text{LoRA}}}{r}BA\mathbf{x}$$ | `[HECHO]` | $W_0\in\mathbb{R}^{d\times k}$, $B\in\mathbb{R}^{d\times r}$, $A\in\mathbb{R}^{r\times k}$ |
| **Catálisis Logarítmica** | $$\ln\!\left(\frac{r_{\text{meta}}}{r_0}\right)=\frac{\alpha_r\,\Delta|\tilde{\mathbf{E}}|^2}{2k_B T}$$ | `[HIPÓTESIS]` | $k_B\;[\text{J/K}]$, $T\;[\text{K}]$, $\alpha_r\;[\text{C}\cdot\text{m}^2/\text{V}]$ `[NO_CONFIRMADO]` |
| **Biosensado Logarítmico** | $$\ln\!\left(\frac{\theta_b}{1-\theta_b}\right)=n_H\ln\!\left(\frac{C_{\text{analito}}}{K_d}\right)$$ | `[HIPÓTESIS]` | $C_{\text{analito}},K_d\;[\text{mol/m}^3]$, $n_H\;[\text{adim.}]$ `[NO_CONFIRMADO]` |

import numpy as np
import control as ct
from matplotlib import pyplot as plt
from scipy.optimize import least_squares,curve_fit
from matplotlib.ticker import MultipleLocator

# --- parámetros ajustables
fmin = 1.0           # Hz (ajustable)
fmax = 1e5           # Hz (ajustable: 100 kHz por defecto)
max_shown_freq = 1e8 # no mostrar > 1 MHz (empleado sólo como protección)

frecuencias = np.loadtxt("frecuencias.txt")
ganancias = 20*np.log10(np.abs(np.loadtxt("ganancias.txt")))
fases_raw = np.loadtxt("fases.txt")

def unwrap_phase_deg(phase_deg):
    return np.unwrap(np.deg2rad(phase_deg)) * 180.0/np.pi

fases = unwrap_phase_deg(fases_raw)

# --- limitar al rango de interés
fmax = float(fmax)
fmin = float(fmin)
mask = (frecuencias >= fmin) & (frecuencias <= fmax) & (frecuencias <= max_shown_freq)
f = frecuencias[mask]
G_meas = ganancias[mask]
phi_meas = fases[mask]

# --- modelo analítico de H(jw) para un w0 dado (w0 en rad/s)
def Hjw_from_w0(w0_rad_s, freqs_hz):
    w = 2.0*np.pi*freqs_hz
    s = 1j * w
    H = (s - w0_rad_s) / (s + w0_rad_s)
    return H

def Hjw_alta_frecuencia(c1,c2,p1,p2, freqs_hz):
    w = 2.0*np.pi*freqs_hz
    s = 1j * w
    H = (s - c1)*(s - c2) / (s + p1) / (s + p2)
    return H

phi_data = phi_meas.copy()

def residuals_w0(x):
    w0 = float(x[0])
    if w0 <= 0:
        return 1e6 * np.ones_like(phi_data)
    H = Hjw_from_w0(w0, f)
    phi_model = np.angle(H) * 180.0/np.pi
    phi_model = unwrap_phase_deg(phi_model)  # aseguramos unwrap
    return (phi_model - phi_data)


f_guess = np.sqrt(f[0]*f[-1])
w0_guess = 2.0*np.pi * f_guess
res = least_squares(residuals_w0, x0=[w0_guess], bounds=(1e-3, 1e9))
w0_fit = float(res.x[0])

f_corte_est = w0_fit / (2.0*np.pi)

# --- construir TF con control para mostrar / usar luego (coeficientes en s)
# H(s) = (s - w0)/(s + w0) -> numerador [1, -w0], denominador [1, w0]
TF_fit = ct.TransferFunction([1.0, -w0_fit], [1.0, w0_fit])

# --- calcular respuesta modelo en las mismas frecuencias (para plot)
H_model = Hjw_from_w0(w0_fit, frecuencias)
G_model_db = 20.0*np.log10(np.abs(H_model))
phi_model_deg = np.angle(H_model) * 180.0/np.pi
phi_model_deg = unwrap_phase_deg(phi_model_deg)

p_alta = (2*np.pi*np.array([6e5,1e8,1.5e6,1.5e6])).tolist()
H_alta_f = Hjw_alta_frecuencia(*p_alta, frecuencias)*H_model
H_alta_f = -1.*H_alta_f/H_alta_f[0]
G_model_db_alta_f = 20.0*np.log10(np.abs(H_alta_f))
phi_model_deg_alta_f = np.angle(H_alta_f) * 180.0/np.pi + 360
phi_model_deg_alta_f = unwrap_phase_deg(phi_model_deg_alta_f)

def H_total(frecs,c1,c2,p1,p2):
    H_alta_f = Hjw_alta_frecuencia(c1,c2,p1,p2, frecs)*H_model
    H_alta_f = -1.*H_alta_f/H_alta_f[0]
    G_model_db_alta_f = 20.0*np.log10(np.abs(H_alta_f))
    phi_model_deg_alta_f = np.angle(H_alta_f) * 180.0/np.pi + 360
    phi_model_deg_alta_f = unwrap_phase_deg(phi_model_deg_alta_f)
    return G_model_db_alta_f

coef,cov = curve_fit(H_total,frecuencias,ganancias,p0=p_alta)
print(coef)

# --- plotting (solo el rango fmin..fmax)
fig, ax = plt.subplots(2,1, figsize=(9,6), sharex=True)

ax[0].set_xscale('log')
ax[0].scatter(frecuencias, ganancias, s=8, label='Medido (ganancia)')
# ax[0].semilogx(frecuencias, G_model_db, 'r-', linewidth=1.2, label='Modelo (ganancia teórica)')
# ax[0].semilogx(frecuencias, G_model_db_alta_f, 'y-', linewidth=1.2, label='Modelo (ganancia alta f)')
# ax[0].semilogx(frecuencias, H_total(frecuencias,*coef), 'g-', linewidth=1.2, label='Modelo (ajuste)')
ax[0].set_ylabel('20 log10 |H| (dB)')
ax[0].grid(True, which='both')

ax[1].set_xscale('log')
ax[1].scatter(frecuencias, fases, s=8, label='Medido (fase)')
# ax[1].semilogx(frecuencias, phi_model_deg, 'r-', linewidth=1.2, label='Modelo (fase ajustada)')
# ax[1].semilogx(frecuencias, phi_model_deg_alta_f, 'y-', linewidth=1.2, label='Modelo (fase alta f)')
ax[1].set_xlabel('f (Hz)')
ax[1].set_ylabel('fase (º)')
ax[1].grid(True, which='both')

# marcas y anotaciones
for a in ax:
    a.axvline(f_corte_est, color='r', linestyle='--', label=f"$f_c$ = {f_corte_est/1000:.3g} kHz")

# mostrar que la ganancia teórica es plana en 0 dB (puede diferir de tus datos medidos)
ax[0].axhline(0.0, color='k', linestyle=':', label='0 dB (all-pass)')

ax[0].legend(loc='best', fontsize=9)
ax[1].legend(loc='best', fontsize=9)
ax[1].yaxis.set_major_locator(MultipleLocator(45))
plt.savefig(input("Nombre fichero: "))
plt.tight_layout()
plt.show()

print(f"Resultado del ajuste: w0 = {w0_fit:.6g} rad/s  -> f_c = {f_corte_est:.6g} Hz")
print("TF (control) = ", TF_fit)

import numpy as np
import control as ct
from matplotlib import pyplot as plt
from scipy.optimize import least_squares,curve_fit
from matplotlib.ticker import MultipleLocator

plt.rcParams['errorbar.capsize'] = 4

# --- parámetros ajustables
fmin = 1.0           # Hz (ajustable)
fmax = 20e6           # Hz (ajustable: 100 kHz por defecto)
max_shown_freq = 1e5 # no mostrar
f_primera_fc = 1e4

fiteos = False

frecuencias = np.loadtxt("frecuencias.txt")
ganancias = 20*np.log10(np.abs(np.loadtxt("ganancias.txt")))
err_ganancias = np.abs(20/ganancias/np.log(10)*np.loadtxt("err_ganancias.txt"))
fases_raw = np.loadtxt("fases.txt")
err_fases = np.abs(np.loadtxt("err_fases.txt"))

def unwrap_phase_deg(phase_deg):
    return np.unwrap(np.deg2rad(phase_deg)) * 180.0/np.pi

fases = unwrap_phase_deg(fases_raw)

rel_g = np.abs(err_ganancias/ganancias)
rel_f = np.abs(err_fases/fases)
diferencias = rel_g + rel_f
print(np.mean(diferencias),np.std(diferencias))
level_m, level_M = 0.0001,100
print(np.sum(level_m<diferencias),len(fases_raw))
print(np.sum(level_M>diferencias),len(fases_raw))

# plt.hist(diferencias,log=True)
# plt.show()
# plt.plot(frecuencias,diferencias,label="Total")
# plt.plot(frecuencias,rel_g,label="Ganancia")
# plt.plot(frecuencias,rel_f,label="Fase")
# plt.xscale("log")
# plt.yscale("log")
# plt.xlabel("$f$ (Hz)")
# plt.ylabel("Magnitud del error (u.a.)")
# plt.legend()
# plt.show()

# --- limitar al rango de interés
fmax = float(fmax)
fmin = float(fmin)
mask = (frecuencias >= fmin) & (frecuencias <= fmax) & (frecuencias <= max_shown_freq) & (level_m<diferencias) & (diferencias<level_M)
f = frecuencias[mask]
G_meas = ganancias[mask]
err_ganancias = err_ganancias[mask]
phi_meas = unwrap_phase_deg(fases_raw[mask] + 360)
err_phi = np.abs(err_fases[mask])

a_sustituir = err_phi < 1e-8
err_phi[a_sustituir] = 10

# --- modelo analítico de H(jw) para un w0 dado (w0 en rad/s)
def Hjw_from_w0(w0_rad_s, freqs_hz):
    w = 2.0*np.pi*freqs_hz
    s = 1j * w
    H = (s - w0_rad_s) / (s + w0_rad_s)
    return H

def Hjw_alta_frecuencia(c1,c2,p1,p2, freqs_hz):
    w = 2.0*np.pi*freqs_hz
    s = 1j * w
    H = (s - c1)*(s + c2) / (s + p1) / (s + p2)
    return H

if(fiteos):
    phi_data = phi_meas.copy()

    def faseAjuste(frecuencias,w0):
        h_ = Hjw_from_w0(w0,frecuencias)
        p = np.angle(h_)*180/np.pi
        return unwrap_phase_deg(p)

    f_guess = np.sqrt(f[0]*f[-1])
    w0_guess = 2.0*np.pi * f_guess
    mask = f < f_primera_fc
    coef,cov = curve_fit(faseAjuste,f[mask],phi_meas[mask],p0=[w0_guess],sigma=err_phi[mask])

    w0_fit = coef[0]
    f_corte_est = w0_fit / (2.0*np.pi)
    err_f_corte_est = np.sqrt(np.abs(cov[0,0]))/(2.*np.pi)

    # --- construir TF con control para mostrar / usar luego (coeficientes en s)
    # H(s) = (s - w0)/(s + w0) -> numerador [1, -w0], denominador [1, w0]
    TF_fit = ct.TransferFunction([1.0, -w0_fit], [1.0, w0_fit])

    # --- calcular respuesta modelo en las mismas frecuencias (para plot)
    H_model = Hjw_from_w0(w0_fit, f)
    G_model_db = 20.0*np.log10(np.abs(H_model))
    phi_model_deg = np.angle(H_model) * 180.0/np.pi
    phi_model_deg = unwrap_phase_deg(phi_model_deg)

    p_alta = (2*np.pi*np.array([6e5,1e8,1.5e6,1.5e6])).tolist()
    H_alta_f = Hjw_alta_frecuencia(*p_alta, f)*H_model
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
        # return phi_model_deg_alta_f
        # return H_alta_f
    
    # H_meas = (10**G_meas)*np.exp(1j*phi_meas)

    coef,cov = curve_fit(H_total,f,G_meas,p0=p_alta)
    print(coef/(2*np.pi))
    print(cov/(2*np.pi))

# --- plotting (solo el rango fmin..fmax)
fig, ax = plt.subplots(2,1, figsize=(9,6), sharex=True)

ax[0].set_xscale('log')
# ax[0].scatter(frecuencias, ganancias, s=8, label='Medido (ganancia)')
ax[0].errorbar(f,G_meas,yerr=err_ganancias,label="Ganancia experimental",fmt='.',alpha = 0.2)
if(fiteos):
    ax[0].semilogx(f, G_model_db, 'r-', linewidth=1.2, label='Modelo (ganancia teórica)')
    ax[0].semilogx(f, G_model_db_alta_f, 'y-', linewidth=1.2, label='Modelo (ganancia alta f)')
    ax[0].semilogx(f, H_total(f,*coef), 'g-', linewidth=1.2, label='Modelo (ajuste)')
ax[0].set_ylabel('$20\cdot\log_{10}|H(s)|$ (dB)')
ax[0].grid(True, which='both')

ax[1].set_xscale('log')
# ax[1].scatter(frecuencias, fases, s=8, label='Medido (fase)')
ax[1].errorbar(f, phi_meas, yerr=err_phi, label="Desfase experimental",fmt='.',alpha = 0.2)
if(fiteos):
    def H_total(frecs,c1,c2,p1,p2):
        H_alta_f = Hjw_alta_frecuencia(c1,c2,p1,p2, frecs)*H_model
        H_alta_f = -1.*H_alta_f/H_alta_f[0]
        G_model_db_alta_f = 20.0*np.log10(np.abs(H_alta_f))
        phi_model_deg_alta_f = np.angle(H_alta_f) * 180.0/np.pi
        phi_model_deg_alta_f = unwrap_phase_deg(phi_model_deg_alta_f)
        # return G_model_db_alta_f
        return phi_model_deg_alta_f
    ax[1].semilogx(f, phi_model_deg, 'r-', linewidth=1.2, label='Modelo (fase ajustada)')
    ax[1].semilogx(f, H_total(f,*coef), 'y-', linewidth=1.2, label='Modelo (fase alta f)')
ax[1].set_xlabel('$f$ (Hz)')
ax[1].set_ylabel('$\phi$ ($\\degree$)')
ax[1].grid(True, which='both')

# marcas y anotaciones
if(fiteos):
    for a in ax:
        a.axvline(f_corte_est, color='r', linestyle='--', label="$f_c = "+f"{f_corte_est/1000:.3f}"+"\pm"+f"{err_f_corte_est/1000:.3f}"+"$ kHz")
    for a in ax:
        C = ['b','g']
        for i,fc in enumerate(coef/2/np.pi):
            a.axvline(fc, color=C[int(i/2)], linestyle='--', label="$f_c^"+str(i+1)+" = "+f"{fc/1e6:.3f}$ MHz",alpha=0.7)

# mostrar que la ganancia teórica es plana en 0 dB (puede diferir de tus datos medidos)
ax[0].axhline(0.0, color='k', linestyle=':', label='0 dB (all-pass)')

ax[0].legend(loc='lower left', fontsize=9)
ax[1].legend(loc='best', fontsize=9)
ax[1].yaxis.set_major_locator(MultipleLocator(45))
filename = input("Nombre del fichero: ")
plt.savefig(filename)
plt.tight_layout()
plt.show()

print(f"Resultado del ajuste: w0 = {w0_fit:.6g} rad/s  -> f_c = {f_corte_est:.6g} Hz")
print("TF (control) = ", TF_fit)

import numpy as np
from matplotlib import pyplot as plt
import instrumentos as inst # type: ignore
import time

# Configuramos la conexión con el ordenador
Man = inst.Manager()
# Elegimos el osciloscopio
conexion = Man.selector(objetivo="CN59176280")
# Dotamos al osciloscopio de una estructura propia (en el código)
osc = inst.Instrument(conexion)

N_MEDIDAS = 5

def unwrap_phase_deg(phase_deg):
    return np.unwrap(np.deg2rad(phase_deg)) * 180.0/np.pi

FRECS = np.logspace(0, np.log10(20e6), num = 2000)
print(FRECS[0],FRECS[-1])
VPP = 5

G_locales = np.zeros((N_MEDIDAS,))
F_locales = np.zeros((N_MEDIDAS,))

def vpp(f):
    res = 1
    if(f < 1000):
        res = 0.7
    elif(f < 100e3):
        res = 0.9
    elif(f < 1e6):
        res = 1.
    elif(f < 2e7):
        res = 0.15
    else:
        res = 0.05
    return 3*res

osc.setVoltaje(VPP)
osc.setFrecuencia(1e3)
osc.ajuste_vertical(1,iteraciones = 10, seed = VPP)
osc.ajuste_vertical(2,iteraciones = 10, seed = VPP)

# osc.mostrar_pantalla()

ganancias, fases = [],[]
err_G, err_F = [],[]

# osc.setFrecuencia(1.)
# time.sleep(10)
# osc.mostrar_pantalla()

for f in FRECS:
    osc.promediado(0)
    # Cambiamos frecuencia
    osc.setFrecuencia(f)
    osc.setVoltaje(vpp(f))
    # Esperamos a estabilización
    time.sleep(0.1)
    # Ajustamos escalas
    osc.ajuste_vertical(1,iteraciones = 0,seed = vpp(f))
    if(f > 1000):
        osc.ajuste_vertical(2,max_ = 1)
    if(f > 1e6):
        v_seed = np.abs(vpp(f)*ganancias[-1])
        osc.ajuste_vertical(2,iteraciones = 0, max_ = v_seed*1.2, min_ = v_seed*0.8,seed = v_seed)
        osc.autoTrigger(nivel = 1e-4)
        osc.promediado(32)
        time.sleep(0.75)
        # osc.mostrar_pantalla()
    if(f < 50):
        osc.setFrecuencia(f,periodos = 2)
        osc.ajuste_vertical(2,iteraciones = 0,seed = vpp(f)*(1 + 0.1))
        # time.sleep(0.1)
        osc.promediado(2)
        print(f"Esperando {3./f} segundos para f= {f}")
        time.sleep(3./f)
        # osc.mostrar_pantalla()
    else:
        osc.promediado(4)
    
    # COSAS DE VERIFICACIÓN
    # osc.mostrar_pantalla()
    # v_dc = osc.mideDC()
    v_dc = 0
    # if(np.abs(v_dc) > 0.1):
    #     osc.autoTrigger(nivel = v_dc)
    #     osc.mostrar_pantalla()
    #     time.sleep(5)
    for i in range(N_MEDIDAS):
        # Medimos amplitudes
        V_in, V_out = osc.mideVoltajePP(canal = 1), osc.mideVoltajePP(canal = 2)
        G = V_out/V_in
        # Medimos desfase
        F = osc.mideFase()
        G_locales[i] = G
        F_locales[i] = F
        time.sleep(0.1)
    F_locales = unwrap_phase_deg(F_locales)
    ganancias.append(np.mean(G_locales))
    fases.append(np.mean(F_locales))
    err_G.append(np.std(G_locales,ddof=1))
    err_F.append(np.std(F_locales,ddof=1))
    print(f"f={f:2.5e} Hz\tG={20*np.log10(ganancias[-1]):5.2f} +- {20/ganancias[-1]/np.log(10)*err_G[-1]:.4f} dB\tphase={fases[-1]: 5.1f} +- {err_F[-1]:.4f} º\tvi={V_in:2.3f} V\tvo={V_out:2.3f} V\t vdc={v_dc:2.3f} V")

ganancias, fases = np.array(ganancias), np.array(fases)

np.savetxt("ganancias.txt",ganancias)
np.savetxt("fases.txt",fases)
np.savetxt("err_ganancias.txt",err_G)
np.savetxt("err_fases.txt",err_F)
np.savetxt("frecuencias.txt",FRECS)

osc.mostrar_pantalla()
osc.__del__()
time.sleep(1)
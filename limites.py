import instrumentos as inst
import numpy as np
import time

Man = inst.Manager()
conexion = Man.selector()
osc = inst.Instrument(conexion)

VPPs = np.linspace(0.1,15,num = 50)
vouts = np.zeros_like(VPPs)

osc.setVoltaje(5)
frec = 1e6
osc.setFrecuencia(frec)
# osc.promediado(256)

for _,v in enumerate(VPPs):
    osc.setVoltaje(v)
    osc.I.write("AUT")
    time.sleep(1)
    vout = osc.mideVoltajePP(2)
    print(v,'\t',vout)
    vouts[_] = vout
    time.sleep(0.1)

salida_max = np.max(vouts)

print("El VPP máximo es ",salida_max, " V a ", frec, " Hz")

while 1:
    osc.I.write(":WGEN:OUTP:LOAD 50")
    osc.mostrar_pantalla()
    time.sleep(0.1)
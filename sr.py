from instrumentos import Manager, Instrument
import time
import numpy as np
from scipy import stats
from matplotlib import pyplot as plt
from scipy.stats import linregress

M = Manager()
inst = M.selector()
osc = Instrument(inst)

frec, vpp = 1e2, 1

pendiente = 1. # 1 o -1

def medida_SR(pendiente):
    osc.I.write(f":CHAN1:OFFS {0}")
    osc.I.write(f":CHAN2:OFFS {0}")
    osc.config_gen(func = "SQU")
    osc.setFrecuencia(frec)
    osc.setVoltaje(vpp)
    osc.I.write("AUT")
    osc.I.write(f":CHAN1:OFFS {0}")
    osc.I.write(f":CHAN2:OFFS {0}")
    osc.autoTrigger(slope=["POS","NEG"][int(-pendiente/2 + 0.51)])
    # for canal in (1,2):
    #     osc.ajuste_vertical(canal,iteraciones = 0,seed=vpp)
    osc.promediado(0)
    osc.ajuste_vertical()
    osc.promediado(32)
    time.sleep(1)
    v = osc.mideVoltajePP(2)
    osc.promediado(0)

    tdiv = 1/frec/10./800
    osc.I.write(f":TIMebase:SCALe {tdiv}")
    osc.I.write(f":TIMebase:DEL {6*tdiv}")

    volts_div = [vpp/2,v/50]
    for canal in (1,2):
        osc.I.write(f":CHANnel{canal}:SCALe {volts_div[canal - 1]}")

    off = pendiente*v/(2. + 0.1)
    osc.I.write(f":CHAN2:OFFS {off}")

    osc.promediado(256)

    time.sleep(1)
    # print("Ya he esperado")
    # osc.I.write(":SING")
    # osc.I.query("*OPC?")

    if(pendiente == -1):
        p = "RIS"
    elif(pendiente == 1):
        p = "FALL"

    osc.I.write(f":MEASure:{p} CHAN2")
    rise_time = float(osc.I.query(f":MEASure:{p}?"))

    # dv = 300e-3
    dv = float(osc.I.query(":MEASure:VMAX?")) - float(osc.I.query(":MEASure:VMIN?"))

    print(f"dv = {dv:.3e}\t rise_t = {rise_time:.3e}")

    # Cálculo del slew rate
    slew_rate = 0.8 * dv / rise_time  # 0.8*Vpp = delta entre 10% y 90%
    print(f"Slew rate ≈ {slew_rate:.3e} V/s")

medida_SR(1)
osc.mostrar_pantalla()
osc.mostrar_pantalla()
medida_SR(-1)
osc.mostrar_pantalla()

while 1:
    osc.mostrar_pantalla()
    print(osc.I.query(":MEASure:VMAX?"))
    print(osc.I.query(":MEASure:VMIN?"))
    time.sleep(0.1)

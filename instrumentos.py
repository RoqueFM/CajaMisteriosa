'''
# Módulo `INSTRUMENTOS`
En este módulo se gestionan los instrumentos.
El objetivo del módulo es reducir el número de líneas de código en las mediciones.
Hay dos clases principales:
- `Manager`, que gestiona la conexión con los aparatos.
- `Instrment`, que gestiona la comunicación con los aparatos.
'''

import numpy as np
import pyvisa as pv
from matplotlib import pyplot as plt
import sys
import time
from io import BytesIO
from PIL import Image

fase_en_radianes = False
'''
Utilizar radianes en el análisis (true) o grados (false).
'''

class Manager:
    '''
    ## Resource Manager
    Esta clase es la que gestiona la conexión con los aparatos.
    '''
    resources = []
    resourceIds = []
    res_manager = None

    def __init__(self):
        '''
        ### Constructor Manager
        Detecta los instrumentos con `pyvisa` y crea una lista de recursos.
        '''
        print("===== INICIALIZACIÓN DEL SISTEMA =====")
        self.resourceIds = []
        self.res_manager = pv.ResourceManager()
        self.resources = self.res_manager.list_resources()
        if not self.resources:
            print("No se detecta ningún instrumento conectado.\a")
            sys.exit(1)

        print("Instrumentos detectados:")
        for i, r in enumerate(self.resources):
            try:
                inst = self.res_manager.open_resource(r)
                idn = inst.query("*IDN?").strip()
                print(f"  [{i}] {r}  →  {idn}")
                inst.close()
                self.resourceIds.append(idn)
            except Exception as e:
                print(f"  [{i}] {r}  →  (no responde correctamente)")
                self.resourceIds.append(None)

    def selector(self,objetivo = "objetivo"):
        '''
        ### Selector
        Devuelve un instrumento a seleccionar en la lista de recursos.
        '''
        print("===== SELECCIÓN DE INSTRUMENTOS =====")
        print("Instrumentos detectados anteriormente:")
        busca = -1
        for i, r in enumerate(self.resources):
            idn = self.resourceIds[i]
            if(idn != None):
                if objetivo in idn:
                    busca = i
                print(f"  [{i}] {idn}")
            else:
                print(f"  [{i}] {r}  →  (no responde correctamente)")
        if(busca == -1):
            sel = input(f"Selecciona el instrumento (0-{len(self.resources)-1}): ")
        else:
            sel = busca
        try:
            RESOURCE = self.resources[int(sel)]
            self.I = self.res_manager.open_resource(RESOURCE)
            print("IDN:", self.I.query("*IDN?").strip())
            return self.I
        except:
            print("Selección inválida, el instrumento seleccionado no existe o no responde.")
            self.selector()
            sys.exit(1)
    
class Instrument:
    '''
    ## `Instrument`
    Esta clase es la que gestiona la comunicación.
    Sirve tanto para tomar medidas como para configurar los aparatos.
    '''
    I = None
    _timeout = 50000

    def __init__(self,instrumento,nombre = ""):
        '''
        ### Constructor de instrumento
        '''
        self.I = instrumento
        self.I.timeout = self._timeout
        self.name = nombre
        print("Guardando instrumento, probando conexión...")
        try:
            print("IDN:", self.I.query("*IDN?").strip())
            self.I.write("*RST")
            self.I.write(":WGEN:DISP OFF")
            self.config_osc_gen()
        except:
            print("NO HA SIDO POSIBLE LA CONEXIÓN")

    def __del__(self):
        '''
        ### Destructor de la clase instrumento
        Cosas que por seguridad deben de ocurrirle al osciloscopio al terminar los códigos.
        Apagar el generador de señales, apagar la adquisición de datos...
        '''
        print(f"Protocolo de cierre de seguridad para {self}.")
        self.promediado(0)
        commands = [
            ":WGEN:OUTP OFF", # Apagar el generador de señales
            ":STOP"
        ]
        for command in commands:
            self.I.write(command)
  
    def __str__(self):
        '''
        ### Printeo de un instrumento
        Para que quede más mejor 
        '''
        try:
            if(self.name != ""):
                return f" {self.name}, id: {self.I.query('*IDN?').strip()} "
            else:
                return f" {self.I.query('*IDN?').strip()} "
        except:
            return f" {self.name} "

    def config_osc_gen(self,gen = True):
        # --- Asegurar offset 0 y sondas en x1 ---
        self.I.write(":RUN")
        if(gen):
            self.config_gen()
        # Osciloscopio: aseguramos configuración de sonda
        for ch in (1, 2):
            self.I.write(f":CHANnel{ch}:PROBe 1")     # factor de sonda 1x
            self.I.write(f":CHANnel{ch}:COUPling DC") # acoplo DC (para medir offset real si lo hay)
            self.I.write(f":CHANnel{ch}:DISPlay ON")  # mostrar canal
        self.autoTrigger()

    def config_gen(self,func = "SIN"):
        # Generador: sin componente continua
        self.I.write(":WGEN:VOLT:OFFS 0")    # offset a 0 V
        self.I.write(":WGEN:OUTP:LOAD 50")   # salida a 50 Ω
        self.I.write(":WGEN:OUTP ON")        # encender generador de señales
        try:
            self.I.write(f":WGEN:FUNC {func}")   # Función
        except:
            print("ESO NO ES UNA FUNCIÓN VÁLIDA")

    def setFrecuencia(self,frec,periodos = 4.):
        '''
        ### Generador de señales
        Ajustar la frecuencia
        '''
        self.I.write(f":WGEN:FREQ {frec}")
        tdiv = periodos / (10 * frec)  # ~4 periodos visibles
        self.I.write(f":TIMebase:SCALe {tdiv}")

    def setVoltaje(self,vpp):
        '''
        ### Generador de señales
        Ajustar el voltaje
        '''
        self.I.write(":WGEN:OUTP:LOAD 50")
        self.I.write(f":WGEN:VOLT {vpp}")

    def autoTrigger(self,canal = 1, nivel = 0.05, slope = "POS"):
        self.I.write(f":TRIGger:SOURce CHANnel {canal}")
        self.I.write(":TRIGger:MODE EDGE")
        self.I.write(f":TRIGger:SLOPe {slope}")
        self.I.write(f":TRIGger:LEVel {nivel}")
        time.sleep(1)

    def mideVoltajePP(self,canal):
        return float(self.I.query(f":MEASure:VPP? CHANnel{canal}"))

    def mideFase(self):
        fase = float(self.I.query(":MEASure:PHASe? CHANnel2,CHANnel1"))
        return np.deg2rad(fase) if fase_en_radianes else fase

    def promediado(self,nPromedio = 16):
        if(nPromedio == 0):
            self.I.write(":ACQ:TYPE NORMAL")
            return
        self.I.write(":ACQuire:TYPE AVERage")   # Modo de adquisición: promedio
        self.I.write(f":ACQuire:COUNt {int(nPromedio)}")        # Número de promedios

    def mideDC(self,canal = 2):
        # self.I.write(":MEAS:ITEM MEAN,CHAN1")
        try:
            dc_value = self.I.query(f":MEAS:VAV? CHAN {canal}")
        except:
            dc_value = 0
        return dc_value

    def ajuste_vertical(self,canal=2, iteraciones=3, nDivisiones = 7,verbosity = 0,seed = 0.5, min_ = 10, max_ = 0.1, dificil = False):
        '''
        Ajusta la escala vertical del canal `canal` para que ocupe `nDivisiones` en la pantalla.
        '''
        if(verbosity > 0):
            print(f"== Ajuste escala vertical canal {canal} del instrumento {self} ==")
        if(verbosity > 0):
            print(f"Actualmente vpp = {self.mideVoltajePP(canal):.3e} V")
        self.I.write(f":CHANnel{canal}:SCALe {seed/float(nDivisiones)}")       # Empezamos ajustando a seed V
        for _ in range(iteraciones):
            try:
                if(dificil):
                    self.promediado(32)
                    time.sleep(1)
                v = self.mideVoltajePP(canal)
                if(dificil):
                    self.promediado(0)
                if np.isnan(v) or v == 0:
                    print(f"Problema en la autoescala vertical del canal {canal} del instrumento {self} !!")
                    # Detener adquisición momentáneamente
                    self.I.write(":STOP")
                    print(f"LA ADQUISICIÓN DE DATOS SE DETIENE PARA EL INSTRUMENTO {self}")
                    self.mostrar_pantalla()
                    break
                volts_div = v/float(nDivisiones)
                if(volts_div > max_/float(nDivisiones)):
                    if(verbosity>1):
                        print("Se pasa (sale demasiado pequeño)")
                    volts_div = max_/float(nDivisiones)
                if(volts_div < min_/float(nDivisiones)):
                    if(verbosity>1):
                        print("Se pasa (sale demasiado grande)")
                    volts_div = min_/float(nDivisiones)
                self.I.write(f":CHANnel{canal}:SCALe {volts_div}")  # Escalamos
                if(verbosity > 0):
                    print(f"- Iteración {_+1}: vpp = {v:.3e} V y V/div = {volts_div:.3e}")
                time.sleep(0.1)
            except:
                self.I.write(f":CHANnel{canal}:SCALe {seed/float(nDivisiones)}")       # Empezamos ajustando a seed V
                self.I.write(f":CHANnel{canal}:OFFSet 0")           # Offset en 0
                # break
        if(iteraciones == 0):
            self.I.write(f":CHANnel{canal}:SCALe {seed/float(nDivisiones)}")
            
    _fig = None
    _ax = None
    _im = None

    def mostrar_pantalla(self, canal=1):
        '''
        Descarga la pantalla actual del osciloscopio y la muestra con matplotlib
        sin cerrar la ventana entre llamadas sucesivas.
        '''
        try:
            # Configurar terminadores para binario
            self.I.write_termination = ''
            self.I.read_termination = ''
            
            # Pedir la imagen al osciloscopio (Keysight/Rigol)
            self.I.write(":DISP:DATA? PNG, COLOR")
            raw_data = self.I.read_raw()  # datos binarios

            # Extraer la parte útil (a veces viene con cabecera #9xxxx...)
            if raw_data.startswith(b'#'):
                header_len = int(raw_data[1:2])
                n_bytes = int(raw_data[2:2+header_len])
                image_data = raw_data[2+header_len:2+header_len+n_bytes]
            else:
                image_data = raw_data

            # Convertir los bytes en imagen
            imagen = Image.open(BytesIO(image_data))

            # Si no existe figura, crearla
            if self._fig is None or not plt.fignum_exists(self._fig.number):
                self._fig, self._ax = plt.subplots(figsize=(6, 4))
                self._im = self._ax.imshow(imagen)
                self._ax.axis('off')
                self._ax.set_title(f'Pantalla (Canal {canal})')
                plt.show(block=False)
            else:
                # Actualizar la imagen existente
                self._im.set_data(imagen)
                self._ax.set_title(f'Pantalla (Canal {canal})')
                self._fig.canvas.draw_idle()
                plt.pause(0.1)

        except Exception as e:
            print(f"Error al obtener la imagen del osciloscopio: {e}")
"""
Probador de matriz de reed switches para tablero de ajedrez con imanes.
Requiere motor_ajedrez.py en la misma carpeta.

Formato esperado desde Arduino (una linea por fila):
    "<fila 1-8> v1 v2 v3 v4 v5 v6 v7 v8"      ej: "2 0 0 0 0 1 0 0 0"

MODOS
  1. Sensores (libre): prueba de reeds. Antirrebote, casillas inestables,
     cobertura, movimientos origen->destino y doble activacion.
  2. Solo peones legales: tablero solo con peones (filas 2 y 7). Solo se
     aceptan jugadas legales de peon (avance, doble paso, captura, al paso).
  3. Ajedrez completo: posicion inicial; solo se aceptan jugadas legales
     (jaque, clavadas, enroque, al paso, coronacion automatica a dama).

NOTA CAPTURAS: el tablero solo ve "hay iman / no hay iman". Para capturar,
retira primero la pieza capturada y luego mueve la tuya a la casilla.
"""

import threading
import time
import tkinter as tk
from collections import deque

from motorjedrez import Partida, casilla, color, GLIFOS, TURNOS

try:
    import serial
except ImportError:
    serial = None

#
PUERTO = "COM3"
BAUDIOS = 115200
INVERTIR = False          
TAM = 80                  
MARGEN = 28               
VENTANA_REBOTES = 3.0     
UMBRAL_REBOTES = 4       
FUENTE_PIEZA = ("Segoe UI Symbol", 44)

MODOS = (("1. Sensores (libre)", "sensores"),
         ("2. Solo peones legales", "peones"),
         ("3. Ajedrez completo (solo legales)", "completo"))
NOMBRE_MODO = {v: t for t, v in MODOS}


class Prueba:
    def __init__(self):
        self.lock = threading.Lock()
        self.crudo = [[False] * 8 for _ in range(8)]
        self.estable = [[False] * 8 for _ in range(8)]
        self.t_cambio = [[0.0] * 8 for _ in range(8)]
        self.cambios = [[deque(maxlen=30) for _ in range(8)] for _ in range(8)]
        self.activaciones = [[0] * 8 for _ in range(8)]
        self.visitada = [[False] * 8 for _ in range(8)]
        self.levantada = None          # modo sensores: (casilla, instante)
        self.corriendo = True
        self.ser = None
        self.simulacion = False
        self._ticks = 0

        
        self.partida = None            # None = modo sensores
        self.estado = "libre"          # libre | colocando | jugando | fin
        self.tocadas = set()
        self.t_ultimo = time.time()
        self.avisado = False

        self._conectar()
        self._ui()

        if not self.simulacion:
            threading.Thread(target=self._leer, daemon=True).start()
        self._tick()

    
    def _conectar(self):
        try:
            if serial is None:
                raise RuntimeError("pyserial no instalado")
            self.ser = serial.Serial(PUERTO, BAUDIOS, timeout=1)
        except Exception as e:
            print("Sin Arduino -> modo simulacion:", e)
            self.simulacion = True

    def _leer(self):
        filas_validas = [str(i) for i in range(1, 9)]
        while self.corriendo:
            try:
                linea = self.ser.readline().decode("utf-8", errors="ignore").strip()
                datos = linea.split()
                if len(datos) == 9 and datos[0] in filas_validas:
                    f = 8 - int(datos[0])
                    vals = [(v == "1") != INVERTIR for v in datos[1:]]
                    for c, v in enumerate(vals):
                        self._set_crudo(f, c, v)
            except Exception as e:
                print("Error serial:", e)
                break

    def _set_crudo(self, f, c, valor):
        with self.lock:
            if self.crudo[f][c] != valor:
                ahora = time.time()
                self.crudo[f][c] = valor
                self.t_cambio[f][c] = ahora
                self.cambios[f][c].append(ahora)

   
    def _ui(self):
        self.v = tk.Tk()
        self.v.title("Test tablero reed - piezas con iman")
        self.v.resizable(False, False)

        lado = TAM * 8 + MARGEN
        self.canvas = tk.Canvas(self.v, width=lado, height=TAM * 8,
                                highlightthickness=0)
        self.canvas.grid(row=0, column=0, padx=10, pady=10)
        self.canvas.bind("<Button-1>", self._clic)

        panel = tk.Frame(self.v)
        panel.grid(row=0, column=1, sticky="n", padx=(0, 10), pady=10)

        self.var_modo = tk.StringVar(value="sensores")
        for texto, valor in MODOS:
            tk.Radiobutton(panel, text=texto, value=valor,
                           variable=self.var_modo,
                           command=self._cambiar_modo).pack(anchor="w")

        self.var_deb = tk.IntVar(value=80)
        self.var_vent = tk.IntVar(value=5)
        self.var_asent = tk.DoubleVar(value=2.0)
        self.var_una = tk.BooleanVar(value=False)

        tk.Label(panel, text="Antirrebote / tolerancia (ms)").pack(anchor="w")
        tk.Scale(panel, from_=0, to=500, orient="horizontal",
                 variable=self.var_deb, length=280).pack()
        tk.Label(panel, text="[Modo 1] Ventana de movimiento (s)").pack(anchor="w")
        tk.Scale(panel, from_=1, to=15, orient="horizontal",
                 variable=self.var_vent, length=280).pack()
        tk.Label(panel, text="[Modos 2/3] Aviso de jugada ilegal tras (s)").pack(anchor="w")
        tk.Scale(panel, from_=0.5, to=6, resolution=0.5, orient="horizontal",
                 variable=self.var_asent, length=280).pack()
        tk.Checkbutton(panel, text="[Modo 1] Una sola pieza (detecta doble activacion)",
                       variable=self.var_una, wraplength=280,
                       justify="left").pack(anchor="w", pady=2)

        botones = tk.Frame(panel)
        botones.pack(pady=4)
        tk.Button(botones, text="Reiniciar",
                  command=self._reiniciar).pack(side="left", padx=2)
        tk.Button(botones, text="Limpiar log",
                  command=lambda: self.log_txt.delete("1.0", "end")).pack(side="left", padx=2)
        if self.simulacion:
            tk.Button(botones, text="Colocar posicion (sim)",
                      command=self._sim_colocar).pack(side="left", padx=2)

        self.resumen = tk.Label(panel, justify="left", anchor="w")
        self.resumen.pack(anchor="w", pady=4)

        self.log_txt = tk.Text(panel, width=50, height=12, font=("Consolas", 9))
        self.log_txt.pack()

        self.log("SIMULACION: clic en casillas para activar/desactivar"
                 if self.simulacion else f"Conectado a {PUERTO}")
        self.v.protocol("WM_DELETE_WINDOW", self._cerrar)

    def _clic(self, ev):
        if not self.simulacion:
            return
        c = (ev.x - MARGEN) // TAM
        f = ev.y // TAM
        if 0 <= f < 8 and 0 <= c < 8:
            self._set_crudo(f, c, not self.crudo[f][c])

    def _sim_colocar(self):
        """Simulacion: pone en el tablero la ocupacion que se espera."""
        if not self.partida:
            return
        for f in range(8):
            for c in range(8):
                self._set_crudo(f, c, (f, c) in self.partida.esperada)

    def _cambiar_modo(self):
        modo = self.var_modo.get()
        self.levantada = None
        self.tocadas = set()
        if modo == "sensores":
            self.partida = None
            self.estado = "libre"
            self.log("Modo: Sensores (libre)")
        else:
            self.partida = Partida(solo_peones=(modo == "peones"))
            self._nueva_partida()

    def _nueva_partida(self):
        self.partida.reiniciar()
        self.estado = "colocando"
        self.tocadas = set()
        self.avisado = False
        self.t_ultimo = time.time()
        self.log(f"Modo: {NOMBRE_MODO[self.var_modo.get()]}. Coloca las "
                 "piezas en la posicion inicial")

    def _reiniciar(self):
        if self.partida:
            self._nueva_partida()
        else:
            with self.lock:
                self.visitada = [[False] * 8 for _ in range(8)]
                self.activaciones = [[0] * 8 for _ in range(8)]
                self.cambios = [[deque(maxlen=30) for _ in range(8)]
                                for _ in range(8)]
            self.log("Cobertura reiniciada")

    def log(self, msg):
        self.log_txt.insert("end", time.strftime("%H:%M:%S ") + msg + "\n")
        self.log_txt.see("end")

    # ---------- logica ----------
    def _inestable(self, f, c, ahora):
        return sum(1 for t in self.cambios[f][c]
                   if ahora - t <= VENTANA_REBOTES) >= UMBRAL_REBOTES

    def _al_cambiar(self, f, c, activo, ahora):
        if activo:
            self.activaciones[f][c] += 1
            self.visitada[f][c] = True
        if self.partida:                       # modos de juego
            self.tocadas.add((f, c))
            self.t_ultimo = ahora
            self.avisado = False
            return

        n = casilla(f, c)                      # modo sensores
        if activo:
            if self.levantada and ahora - self.levantada[1] <= self.var_vent.get():
                origen, t0 = self.levantada
                self.levantada = None
                if origen == n:
                    self.log(f"↩ Pieza devuelta a {n}")
                else:
                    self.log(f"✔ Movimiento {origen} → {n} ({ahora - t0:.2f}s)")
            else:
                self.log(f"+ Pieza detectada en {n}")
            if self.var_una.get():
                activas = [casilla(i, j) for i in range(8) for j in range(8)
                           if self.estable[i][j]]
                if len(activas) > 1:
                    self.log(f"⚠ Doble activacion: {', '.join(activas)}")
        else:
            if self.levantada:
                self.log(f"? {self.levantada[0]} sin destino")
            self.levantada = (n, ahora)
            self.log(f"- Pieza retirada de {n}")

    def _ocupacion_medida(self):
        return frozenset((f, c) for f in range(8) for c in range(8)
                         if self.estable[f][c])

    def _evaluar(self, ahora):
        p, occ = self.partida, self._ocupacion_medida()
        if self.estado == "fin":
            return
        if occ == p.esperada:                  # posicion coherente
            if self.estado == "colocando":
                self.estado = "jugando"
                self.log("Posicion inicial correcta. Juegan Blancas")
            self.tocadas = set()
            self.avisado = False
            return

        listo = ahora - self.t_ultimo >= self.var_asent.get()
        if self.estado == "colocando":
            if listo and not self.avisado:
                self.avisado = True
                faltan, sobran = p.diferencias(occ)
                partes = []
                if faltan:
                    partes.append("faltan: " + ", ".join(casilla(*s) for s in faltan))
                if sobran:
                    partes.append("sobran: " + ", ".join(casilla(*s) for s in sobran))
                self.log("Posicion inicial incompleta (" + "; ".join(partes) + ")")
            return

        m = p.buscar(occ, self.tocadas)
        if m:
            quien, texto, fin, aviso = p.jugar(m)
            self.log(f"✔ {TURNOS[quien]}: {texto}")
            self.tocadas = set()
            self.avisado = False
            if fin:
                self.estado = "fin"
                self.log("■ " + fin)
            elif aviso:
                self.log("⚠ " + aviso)
        elif listo and not self.avisado:
            self.avisado = True
            self.log(p.explicar(occ))

    def _tick(self):
        ahora = time.time()
        deb = self.var_deb.get() / 1000.0

        with self.lock:
            for f in range(8):
                for c in range(8):
                    if (self.crudo[f][c] != self.estable[f][c]
                            and ahora - self.t_cambio[f][c] >= deb):
                        self.estable[f][c] = self.crudo[f][c]
                        self._al_cambiar(f, c, self.estable[f][c], ahora)

            if (not self.partida and self.levantada
                    and ahora - self.levantada[1] > self.var_vent.get()):
                self.log(f"? {self.levantada[0]} retirada sin destino "
                         f"(captura o fallo de reed)")
                self.levantada = None

        if self.partida:
            self._evaluar(ahora)

        self._ticks += 1
        if self._ticks % 5 == 0:
            self._dibujar(ahora)
        if self.corriendo:
            self.v.after(20, self._tick)

    # ---------- dibujo ----------
    def _pieza(self, cx, cy, p, fantasma=False):
        cv, g = self.canvas, GLIFOS[p.upper()]
        if fantasma:                            # esperada pero sin iman
            cv.create_text(cx, cy, text=g, font=FUENTE_PIEZA, fill="#9a9a9a")
            return
        blanca = p.isupper()
        if blanca:
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                cv.create_text(cx + dx, cy + dy, text=g, font=FUENTE_PIEZA,
                               fill="#111")
        cv.create_text(cx, cy, text=g, font=FUENTE_PIEZA,
                       fill="#ffffff" if blanca else "#000000")

    def _dibujar(self, ahora):
        cv = self.canvas
        cv.delete("all")
        with self.lock:
            est = [r[:] for r in self.estable]
            crudo = [r[:] for r in self.crudo]
            vis = [r[:] for r in self.visitada]
            inest = [[self._inestable(f, c, ahora) for c in range(8)]
                     for f in range(8)]
            acts = [r[:] for r in self.activaciones]

        p = self.partida
        occ = frozenset((f, c) for f in range(8) for c in range(8) if est[f][c])
        faltan = sobran = ()
        if p:
            faltan, sobran = p.diferencias(occ)

        for f in range(8):
            for c in range(8):
                x1, y1 = MARGEN + c * TAM, f * TAM
                x2, y2 = x1 + TAM, y1 + TAM
                cx, cy = x1 + TAM / 2, y1 + TAM / 2
                clara = (f + c) % 2 == 0
                if not p and vis[f][c]:
                    color_c = "#A8D5A2" if clara else "#7FB57A"
                else:
                    color_c = "#F0D9B5" if clara else "#B58863"
                cv.create_rectangle(x1, y1, x2, y2, fill=color_c, outline=color_c)

                if p and p.ultimo and (f, c) in p.ultimo:
                    cv.create_rectangle(x1 + 4, y1 + 4, x2 - 4, y2 - 4,
                                        outline="#3A86FF", width=3)
                if inest[f][c]:
                    cv.create_rectangle(x1 + 2, y1 + 2, x2 - 2, y2 - 2,
                                        outline="#D62828", width=3)

                if p:
                    pz = p.pos.board[f][c]
                    if pz:
                        self._pieza(cx, cy, pz, fantasma=(f, c) not in occ)
                    elif (f, c) in sobran:
                        cv.create_oval(x1 + 22, y1 + 22, x2 - 22, y2 - 22,
                                       fill="#FF9F1C", outline="")
                else:
                    if est[f][c]:
                        cv.create_text(cx, cy, text="♟", font=FUENTE_PIEZA,
                                       fill="#1a1a1a")
                    elif crudo[f][c]:           # activo, sin pasar antirrebote
                        cv.create_oval(x1 + 30, y1 + 30, x2 - 30, y2 - 30,
                                       fill="#FFD60A", outline="")
                    if acts[f][c]:
                        cv.create_text(x2 - 6, y2 - 8, text=str(acts[f][c]),
                                       anchor="e", font=("Consolas", 8),
                                       fill="#333")

        # pista: destinos legales de la pieza levantada
        if p and self.estado == "jugando" and len(faltan) == 1:
            a = faltan[0]
            for m in p.legales:
                if (m[0], m[1]) != a:
                    continue
                cx = MARGEN + m[3] * TAM + TAM / 2
                cy = m[2] * TAM + TAM / 2
                if p.pos.board[m[2]][m[3]] or (m[3] != m[1] and
                                               p.pos.board[m[0]][m[1]].lower() == "p"):
                    cv.create_oval(cx - 32, cy - 32, cx + 32, cy + 32,
                                   outline="#2D9F4B", width=4)
                else:
                    cv.create_oval(cx - 9, cy - 9, cx + 9, cy + 9,
                                   fill="#2D9F4B", outline="")

        for i in range(8):
            cv.create_text(MARGEN / 2, i * TAM + TAM / 2, text=str(8 - i))

        n_inest = sum(1 for f in range(8) for c in range(8) if inest[f][c])
        if p:
            turno = TURNOS[p.pos.turn]
            self.resumen.config(
                text=f"Modo: {NOMBRE_MODO[self.var_modo.get()]}\n"
                     f"Estado: {self.estado}   Turno: {turno}   "
                     f"Jugadas: {p.jugadas}\n"
                     f"Faltan: {len(faltan)}   Sobran: {len(sobran)}   "
                     f"Inestables: {n_inest}")
        else:
            sin_probar = sum(1 for f in range(8) for c in range(8)
                             if not vis[f][c])
            self.resumen.config(
                text=f"Piezas detectadas: {len(occ)}\n"
                     f"Casillas inestables (rojo): {n_inest}\n"
                     f"Casillas sin probar: {sin_probar}/64  (verde = probada)")

    def _cerrar(self):
        self.corriendo = False
        try:
            if self.ser:
                self.ser.close()
        except Exception:
            pass
        self.v.destroy()

    def run(self):
        self.v.mainloop()


if __name__ == "__main__":
    Prueba().run()

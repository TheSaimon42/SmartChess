"""
Motor minimo de ajedrez (sin dependencias) para el probador del tablero reed.

Coordenadas (f, c): f=0 es la fila 8 (negras), f=7 es la fila 1 (blancas);
c=0 es la columna 'a'. Piezas: mayuscula = blancas, minuscula = negras.

El tablero solo detecta OCUPACION (hay iman / no hay), no el tipo de pieza,
asi que la clase Partida compara la ocupacion medida contra la ocupacion que
resultaria de cada movimiento legal.
"""

PROMOCIONES = ("q",)     # el tablero no distingue la pieza: se corona dama

DIR_N = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]
DIR_K = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
DIR_B = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
DIR_R = [(-1, 0), (1, 0), (0, -1), (0, 1)]

NOMBRES = {"p": "peon", "n": "caballo", "b": "alfil",
           "r": "torre", "q": "dama", "k": "rey"}
TURNOS = {"w": "Blancas", "b": "Negras"}
GLIFOS = {"K": "♚", "Q": "♛", "R": "♜", "B": "♝", "N": "♞", "P": "♟"}


def casilla(f, c):
    return "abcdefgh"[c] + str(8 - f)


def color(p):
    return None if p is None else ("w" if p.isupper() else "b")


def otro(t):
    return "b" if t == "w" else "w"


class Pos:
    def __init__(self, board, turn="w", castling=None, ep=None):
        self.board = board
        self.turn = turn
        self.castling = set(castling or ())
        self.ep = ep                      # casilla destino de captura al paso

    def copy(self):
        return Pos([r[:] for r in self.board], self.turn,
                   set(self.castling), self.ep)


def pos_inicial(solo_peones=False):
    def fila(s):
        return [None if ch == "." else ch for ch in s]
    if solo_peones:
        b = [fila("........"), fila("pppppppp")] + \
            [fila("........") for _ in range(4)] + \
            [fila("PPPPPPPP"), fila("........")]
        return Pos(b, "w", set())
    b = [fila("rnbqkbnr"), fila("pppppppp")] + \
        [fila("........") for _ in range(4)] + \
        [fila("PPPPPPPP"), fila("RNBQKBNR")]
    return Pos(b, "w", {"K", "Q", "k", "q"})


def ocupacion(board):
    return frozenset((f, c) for f in range(8) for c in range(8)
                     if board[f][c])


def _dentro(f, c):
    return 0 <= f < 8 and 0 <= c < 8


def atacada(board, f, c, por):
    """True si la casilla (f, c) esta atacada por el color 'por'."""
    df = 1 if por == "w" else -1
    peon = "P" if por == "w" else "p"
    for dc in (-1, 1):
        ff, cc = f + df, c + dc
        if _dentro(ff, cc) and board[ff][cc] == peon:
            return True
    cab = "N" if por == "w" else "n"
    for d in DIR_N:
        ff, cc = f + d[0], c + d[1]
        if _dentro(ff, cc) and board[ff][cc] == cab:
            return True
    rey = "K" if por == "w" else "k"
    for d in DIR_K:
        ff, cc = f + d[0], c + d[1]
        if _dentro(ff, cc) and board[ff][cc] == rey:
            return True
    for dirs, tipos in ((DIR_B, "bq"), (DIR_R, "rq")):
        for d in dirs:
            ff, cc = f + d[0], c + d[1]
            while _dentro(ff, cc):
                p = board[ff][cc]
                if p:
                    if color(p) == por and p.lower() in tipos:
                        return True
                    break
                ff += d[0]
                cc += d[1]
    return False


def buscar_rey(board, t):
    rey = "K" if t == "w" else "k"
    for f in range(8):
        for c in range(8):
            if board[f][c] == rey:
                return f, c
    return None


def en_jaque(pos):
    r = buscar_rey(pos.board, pos.turn)
    return bool(r) and atacada(pos.board, r[0], r[1], otro(pos.turn))


def _agregar_peon(res, f, c, f2, c2, ultima):
    if f2 == ultima:
        for pr in PROMOCIONES:
            res.append((f, c, f2, c2, pr))
    else:
        res.append((f, c, f2, c2, None))


def pseudo(pos):
    b, t, res = pos.board, pos.turn, []
    for f in range(8):
        for c in range(8):
            p = b[f][c]
            if not p or color(p) != t:
                continue
            k = p.lower()
            if k == "p":
                d = -1 if t == "w" else 1
                inicio = 6 if t == "w" else 1
                ultima = 0 if t == "w" else 7
                f2 = f + d
                if not _dentro(f2, c):
                    continue
                if b[f2][c] is None:
                    _agregar_peon(res, f, c, f2, c, ultima)
                    if f == inicio and b[f + 2 * d][c] is None:
                        res.append((f, c, f + 2 * d, c, None))
                for dc in (-1, 1):
                    c2 = c + dc
                    if not _dentro(f2, c2):
                        continue
                    q = b[f2][c2]
                    if q and color(q) != t:
                        _agregar_peon(res, f, c, f2, c2, ultima)
                    elif q is None and pos.ep == (f2, c2):
                        res.append((f, c, f2, c2, None))
            elif k in "nk":
                for d in (DIR_N if k == "n" else DIR_K):
                    f2, c2 = f + d[0], c + d[1]
                    if _dentro(f2, c2) and color(b[f2][c2]) != t:
                        res.append((f, c, f2, c2, None))
                if k == "k":
                    _enroques(pos, f, c, res)
            else:
                dirs = (DIR_B if k == "b" else DIR_R if k == "r"
                        else DIR_B + DIR_R)
                for d in dirs:
                    f2, c2 = f + d[0], c + d[1]
                    while _dentro(f2, c2):
                        q = b[f2][c2]
                        if q is None:
                            res.append((f, c, f2, c2, None))
                        else:
                            if color(q) != t:
                                res.append((f, c, f2, c2, None))
                            break
                        f2 += d[0]
                        c2 += d[1]
    return res


def _enroques(pos, f, c, res):
    b, t = pos.board, pos.turn
    fila = 7 if t == "w" else 0
    if f != fila or c != 4:
        return
    rival = otro(t)
    if atacada(b, fila, 4, rival):
        return
    torre = "R" if t == "w" else "r"
    corto, largo = ("K", "Q") if t == "w" else ("k", "q")
    if (corto in pos.castling and b[fila][7] == torre
            and b[fila][5] is None and b[fila][6] is None
            and not atacada(b, fila, 5, rival)
            and not atacada(b, fila, 6, rival)):
        res.append((fila, 4, fila, 6, None))
    if (largo in pos.castling and b[fila][0] == torre
            and b[fila][1] is None and b[fila][2] is None
            and b[fila][3] is None
            and not atacada(b, fila, 3, rival)
            and not atacada(b, fila, 2, rival)):
        res.append((fila, 4, fila, 2, None))


_ESQUINAS = {(7, 0): "Q", (7, 7): "K", (0, 0): "q", (0, 7): "k"}


def aplicar(pos, m):
    f1, c1, f2, c2, promo = m
    n = pos.copy()
    b = n.board
    p = b[f1][c1]
    k = p.lower()
    destino = b[f2][c2]
    b[f1][c1] = None
    if k == "p" and c1 != c2 and destino is None:      # captura al paso
        b[f1][c2] = None
    if promo:
        b[f2][c2] = promo.upper() if p.isupper() else promo.lower()
    else:
        b[f2][c2] = p
    if k == "k" and abs(c2 - c1) == 2:                  # enroque
        if c2 > c1:
            b[f1][5], b[f1][7] = b[f1][7], None
        else:
            b[f1][3], b[f1][0] = b[f1][0], None
    if k == "k":
        n.castling -= ({"K", "Q"} if p.isupper() else {"k", "q"})
    for sq in ((f1, c1), (f2, c2)):
        n.castling.discard(_ESQUINAS.get(sq))
    n.ep = ((f1 + f2) // 2, c1) if k == "p" and abs(f2 - f1) == 2 else None
    n.turn = otro(pos.turn)
    return n


def legales(pos, solo_peones=False):
    res = []
    for m in pseudo(pos):
        if solo_peones and pos.board[m[0]][m[1]].lower() != "p":
            continue
        n = aplicar(pos, m)
        rey = buscar_rey(n.board, pos.turn)
        if rey and atacada(n.board, rey[0], rey[1], otro(pos.turn)):
            continue
        res.append(m)
    return res


def describir(pos, m):
    f1, c1, f2, c2, promo = m
    p = pos.board[f1][c1]
    k = p.lower()
    if k == "k" and abs(c2 - c1) == 2:
        return "Enroque corto" if c2 > c1 else "Enroque largo"
    al_paso = k == "p" and c1 != c2 and pos.board[f2][c2] is None
    cap = pos.board[f2][c2] is not None or al_paso
    txt = (f"{NOMBRES[k].capitalize()} {casilla(f1, c1)}"
           f"{'x' if cap else '-'}{casilla(f2, c2)}")
    if al_paso:
        txt += " (al paso)"
    if promo:
        txt += " (corona dama)"
    return txt


class Partida:
    """Estado logico de la partida y comparacion con la ocupacion medida."""

    def __init__(self, solo_peones=False):
        self.solo_peones = solo_peones
        self.reiniciar()

    def reiniciar(self):
        self.pos = pos_inicial(self.solo_peones)
        self.jugadas = 0
        self.ultimo = None
        self._preparar()

    def _preparar(self):
        self.legales = legales(self.pos, self.solo_peones)
        self.esperada = ocupacion(self.pos.board)
        self.cands = []
        for m in self.legales:
            occ = ocupacion(aplicar(self.pos, m).board)
            # casillas que deben haberse "tocado": origen, destino y las que
            # cambian de ocupacion (captura al paso, torre al enrocar)
            req = {(m[0], m[1]), (m[2], m[3])} | (occ ^ self.esperada)
            self.cands.append((m, occ, frozenset(req)))

    def buscar(self, occ, tocadas):
        """Movimiento legal que explica la ocupacion medida (o None)."""
        for m, o, req in self.cands:
            if o == occ and req <= tocadas:
                return m
        return None

    def jugar(self, m):
        quien = self.pos.turn
        texto = describir(self.pos, m)
        n = aplicar(self.pos, m)
        self.pos = n
        self.jugadas += 1
        self.ultimo = ((m[0], m[1]), (m[2], m[3]))
        self._preparar()
        fin = aviso = None
        if not self.legales:
            if self.solo_peones:
                fin = (f"{TURNOS[n.turn]} no tiene movimientos de peon. "
                       "Fin de la prueba")
            elif en_jaque(n):
                fin = f"Jaque mate. Ganan {TURNOS[otro(n.turn)]}"
            else:
                fin = "Tablas por ahogado"
        elif not self.solo_peones and en_jaque(n):
            aviso = "Jaque"
        return quien, texto, fin, aviso

    def diferencias(self, occ):
        faltan = sorted(self.esperada - occ)
        sobran = sorted(occ - self.esperada)
        return faltan, sobran

    def explicar(self, occ):
        faltan, sobran = self.diferencias(occ)
        nom = lambda lst: ", ".join(casilla(*s) for s in lst)
        if len(faltan) == 1 and len(sobran) == 1:
            a, b = faltan[0], sobran[0]
            p = self.pos.board[a[0]][a[1]]
            t = self.pos.turn
            if color(p) != t:
                motivo = f"es el turno de {TURNOS[t]}"
            elif self.solo_peones and p.lower() != "p":
                motivo = "en este modo solo se mueven peones"
            elif any((m[0], m[1], m[2], m[3]) == (*a, *b)
                     for m in pseudo(self.pos)):
                motivo = "deja o deja sin resolver el jaque al rey"
            else:
                motivo = f"{NOMBRES[p.lower()]} no puede ir ahi"
            return f"✖ Ilegal: {casilla(*a)}→{casilla(*b)} ({motivo})"
        if len(faltan) == 1 and not sobran:
            a = faltan[0]
            cap = any((m[0], m[1]) == a and
                      self.pos.board[m[2]][m[3]] is not None
                      for m in self.legales)
            extra = (" Si es una captura, retira primero la pieza rival."
                     if cap else "")
            return f"… Pieza de {casilla(*a)} levantada sin colocar.{extra}"
        partes = []
        if faltan:
            partes.append("faltan: " + nom(faltan))
        if sobran:
            partes.append("sobran: " + nom(sobran))
        return "✖ Posicion no valida (" + "; ".join(partes) + ")"
# Mouse Volante: o mouse vira um controle de Xbox 360 (Windows)
# Instalar uma vez:  pip install vgamepad   (aceite a instalacao do driver ViGEmBus)
# F8 liga/desliga | F9 centraliza o volante | F10 fecha

import ctypes
import json
import os
import threading
import time
import tkinter as tk
from ctypes import wintypes as w
from tkinter import messagebox


def erro(texto):
    raiz = tk.Tk()
    raiz.withdraw()
    messagebox.showerror("Mouse Volante", texto)
    raise SystemExit(1)


try:
    import vgamepad as vg
    gamepad = vg.VX360Gamepad()
except Exception as e:
    erro("Nao consegui criar o controle virtual.\n\n"
         "Rode no CMD:  pip install vgamepad\n"
         "e aceite a instalacao do ViGEmBus.\n\n" + str(e))

ARQ_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mouse_volante.json")
config = {"sens": 100, "retorno": 0, "travar": 1}
try:
    with open(ARQ_CONFIG) as f:
        config.update(json.load(f))
except (OSError, ValueError):
    pass

trava = threading.Lock()
ligado = False
rodando = True
volante = 0.0          # -1 (esquerda) a 1 (direita)
acel = freio = 0.0
botoes = set()         # botoes do mouse pressionados
marchas = []           # giros da rodinha pendentes

# ---------------- Gancho do mouse: lê o mouse e, se marcado, esconde do jogo ----------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.SetProcessDPIAware()  # posições em pixels reais, sem a escala do Windows
LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, w.WPARAM, w.LPARAM)


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", w.POINT), ("mouseData", w.DWORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, w.HINSTANCE, w.DWORD]
user32.SetWindowsHookExW.restype = w.HHOOK
user32.CallNextHookEx.argtypes = [w.HHOOK, ctypes.c_int, w.WPARAM, w.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]
kernel32.GetModuleHandleW.restype = w.HMODULE

# mensagem: (botão, apertou)
CLIQUES = {0x201: ("esq", True), 0x202: ("esq", False), 0x204: ("dir", True),
           0x205: ("dir", False), 0x207: ("meio", True), 0x208: ("meio", False)}
escondidos = set()  # botões cujo aperto o jogo não recebeu
erro_gancho = False


def gancho(codigo, msg, lp):
    global volante
    if codigo < 0:
        return user32.CallNextHookEx(None, codigo, msg, lp)
    info = ctypes.cast(lp, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
    alto = info.mouseData >> 16
    with trava:
        esconder = ligado and config["travar"]
        if msg == 0x200:  # movimento
            atual = w.POINT()
            if ligado and user32.GetCursorPos(ctypes.byref(atual)):
                # sens 100 = 600 pixels do centro ao batente
                volante += (info.pt.x - atual.x) * config["sens"] / 100 / 600
                volante = max(-1.0, min(1.0, volante))
        elif msg == 0x20A:  # rodinha
            if ligado:
                marchas.append(ctypes.c_short(alto).value > 0)
        elif msg in CLIQUES or msg in (0x20B, 0x20C):
            if msg in CLIQUES:
                nome, apertou = CLIQUES[msg]
            else:
                nome, apertou = ("x1" if alto == 1 else "x2"), msg == 0x20B
            if apertou:
                botoes.add(nome)
                if esconder:
                    escondidos.add(nome)
            else:
                botoes.discard(nome)
                # só esconde o soltar se o aperto foi escondido, para nada ficar preso
                esconder = nome in escondidos
                escondidos.discard(nome)
    if esconder:
        return 1  # não repassa ao Windows nem ao jogo
    return user32.CallNextHookEx(None, codigo, msg, lp)


ponteiro_gancho = HOOKPROC(gancho)


def thread_mouse():
    global erro_gancho
    if not user32.SetWindowsHookExW(14, ponteiro_gancho, kernel32.GetModuleHandleW(None), 0):
        erro_gancho = True
        return
    msg = w.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        pass


# ---------------- Driver Interception (opcional): segura o mouse antes do Windows ----------------
# Precisa do driver instalado e do interception.dll (x64 ou x86, igual ao Python) nesta pasta
class TRACO(ctypes.Structure):
    _fields_ = [("state", w.USHORT), ("flags", w.USHORT), ("rolling", ctypes.c_short),
                ("x", ctypes.c_int), ("y", ctypes.c_int), ("information", w.UINT)]


BITS = {"esq": (0x01, 0x02), "dir": (0x04, 0x08), "meio": (0x10, 0x20),
        "x1": (0x40, 0x80), "x2": (0x100, 0x200)}


def abrir_interception():
    try:
        dll = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       "interception.dll"))
    except OSError:
        return None, None
    predicado = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int)
    dll.interception_create_context.restype = ctypes.c_void_p
    dll.interception_set_filter.argtypes = [ctypes.c_void_p, predicado, w.USHORT]
    dll.interception_wait.argtypes = [ctypes.c_void_p]
    dll.interception_receive.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                         ctypes.POINTER(TRACO), w.UINT]
    dll.interception_send.argtypes = dll.interception_receive.argtypes
    contexto = dll.interception_create_context()  # vazio se o driver não está instalado
    return (dll, contexto) if contexto else (None, None)


def tratar_traco(t):
    """Atualiza o volante e diz se o traço ainda deve ser repassado ao Windows."""
    global volante
    with trava:
        esconder = ligado and config["travar"]
        if ligado and not t.flags & 1:  # movimento relativo
            volante += t.x * config["sens"] / 100 / 600
            volante = max(-1.0, min(1.0, volante))
        if ligado and t.state & 0x400:  # rodinha
            marchas.append(t.rolling > 0)
        repassar = 0
        for nome, (desce, sobe) in BITS.items():
            if t.state & desce:
                botoes.add(nome)
                if esconder:
                    escondidos.add(nome)
                else:
                    repassar |= desce
            if t.state & sobe:
                botoes.discard(nome)
                if nome not in escondidos:
                    repassar |= sobe
                escondidos.discard(nome)
    if not esconder:
        return True
    # escondendo: só deixa passar o soltar de um botão que o jogo já tinha recebido
    t.state, t.rolling, t.x, t.y, t.flags = repassar, 0, 0, 0, 0
    return repassar != 0


def thread_interception(dll, contexto):
    eh_mouse = ctypes.cast(dll.interception_is_mouse, dll.interception_set_filter.argtypes[1])
    dll.interception_set_filter(contexto, eh_mouse, 0xFFFF)
    traco = TRACO()
    while True:
        aparelho = dll.interception_wait(contexto)
        if dll.interception_receive(contexto, aparelho, ctypes.byref(traco), 1) <= 0:
            continue
        repassar = True
        try:
            repassar = tratar_traco(traco)
        finally:  # mesmo com erro, o mouse continua funcionando
            if repassar:
                dll.interception_send(contexto, aparelho, ctypes.byref(traco), 1)


# ---------------- Controle virtual e atalhos ----------------
B = vg.XUSB_BUTTON
EXTRAS = {"meio": B.XUSB_GAMEPAD_A, "x1": B.XUSB_GAMEPAD_B, "x2": B.XUSB_GAMEPAD_Y}


def thread_controle():
    global ligado, rodando, volante, acel, freio
    antes = {0x77: False, 0x78: False, 0x79: False}  # F8, F9, F10
    marcha_botao, marcha_fim, proxima = None, 0.0, 0.0
    ultimo = time.perf_counter()
    while rodando:
        agora = time.perf_counter()
        dt, ultimo = agora - ultimo, agora

        apertou = {}
        for tecla in antes:
            estado = bool(user32.GetAsyncKeyState(tecla) & 0x8000)
            apertou[tecla] = estado and not antes[tecla]
            antes[tecla] = estado

        with trava:
            if apertou[0x77]:
                ligado = not ligado
                volante = acel = freio = 0.0
                marchas.clear()
            if apertou[0x78]:
                volante = 0.0
            if apertou[0x79]:
                rodando = False

            gamepad.reset()
            if ligado:
                if config["retorno"]:
                    volante -= volante * min(1.0, config["retorno"] / 100 * 5 * dt)
                # pedais sobem em ~0,15 s e soltam em ~0,08 s
                acel = min(1.0, acel + dt / 0.15) if "esq" in botoes else max(0.0, acel - dt / 0.08)
                freio = min(1.0, freio + dt / 0.15) if "dir" in botoes else max(0.0, freio - dt / 0.08)
                gamepad.left_joystick_float(volante, 0.0)
                gamepad.right_trigger_float(acel)
                gamepad.left_trigger_float(freio)
                for nome, botao in EXTRAS.items():
                    if nome in botoes:
                        gamepad.press_button(botao)
                # rodinha: pulso no RB (sobe marcha) ou LB (desce)
                if marchas and agora >= proxima:
                    marcha_botao = (B.XUSB_GAMEPAD_RIGHT_SHOULDER if marchas.pop(0)
                                    else B.XUSB_GAMEPAD_LEFT_SHOULDER)
                    marcha_fim, proxima = agora + 0.08, agora + 0.16
                if marcha_botao is not None and agora < marcha_fim:
                    gamepad.press_button(marcha_botao)
        gamepad.update()
        time.sleep(0.004)
    gamepad.reset()
    gamepad.update()


# ---------------- Janela ----------------
janela = tk.Tk()
janela.title("Mouse Volante")
janela.resizable(False, False)

status = tk.Label(janela, font=("Segoe UI", 14, "bold"), width=24)
status.pack(padx=10, pady=(10, 4))
barra = tk.Canvas(janela, width=300, height=24, bg="#222", highlightthickness=0)
barra.pack(padx=10)
barra.create_line(150, 0, 150, 24, fill="#666")
ponteiro = barra.create_rectangle(146, 2, 154, 22, fill="#3c6")


def slider(texto, chave, minimo, maximo):
    s = tk.Scale(janela, label=texto, from_=minimo, to=maximo, orient="horizontal",
                 length=300, command=lambda v: config.update({chave: int(float(v))}))
    s.set(config[chave])
    s.pack(padx=10)


slider("Sensibilidade do volante", "sens", 20, 300)
slider("Volta ao centro sozinho (0 = nao volta)", "retorno", 0, 100)
travar = tk.IntVar(value=config["travar"])
tk.Checkbutton(janela, text="Esconder o mouse do jogo enquanto ligado", variable=travar,
               command=lambda: config.update(travar=travar.get())).pack(pady=4)
tk.Label(janela, justify="left", text=(
    "F8 liga/desliga    F9 centraliza    F10 fecha\n"
    "Esquerdo: acelera (RT)    Direito: freia (LT)\n"
    "Rodinha: marcha (RB/LB)    Meio: A    Laterais: B e Y")).pack(padx=10, pady=8)


def fechar():
    global rodando
    rodando = False


def atualizar():
    if not rodando:
        controle.join(timeout=1)
        try:
            with open(ARQ_CONFIG, "w") as f:
                json.dump(config, f)
        except OSError:
            pass
        janela.destroy()
        return
    texto = "LIGADO" if ligado else "DESLIGADO (F8)"
    status.config(text="Falha ao ler o mouse" if erro_gancho else texto,
                  fg="#1a8f3c" if ligado and not erro_gancho else "#b00")
    x = 150 + volante * 145
    barra.coords(ponteiro, x - 4, 2, x + 4, 22)
    janela.after(30, atualizar)


janela.protocol("WM_DELETE_WINDOW", fechar)
dll, contexto = abrir_interception()
if contexto:
    threading.Thread(target=thread_interception, args=(dll, contexto), daemon=True).start()
else:
    threading.Thread(target=thread_mouse, daemon=True).start()
tk.Label(janela, fg="#666",
         text="Modo: " + ("driver Interception" if contexto else "Windows (sem driver)")).pack()
controle = threading.Thread(target=thread_controle, daemon=True)
controle.start()
atualizar()
janela.mainloop()

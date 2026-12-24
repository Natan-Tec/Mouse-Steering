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
config = {"sens": 100, "retorno": 0}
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

# ---------------- Raw Input: le o mouse mesmo com o jogo prendendo o cursor ----------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", w.HINSTANCE), ("hIcon", w.HICON),
                ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH),
                ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [("usUsagePage", w.USHORT), ("usUsage", w.USHORT),
                ("dwFlags", w.DWORD), ("hwndTarget", w.HWND)]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [("dwType", w.DWORD), ("dwSize", w.DWORD),
                ("hDevice", w.HANDLE), ("wParam", w.WPARAM)]


class BOTOES(ctypes.Structure):
    _fields_ = [("flags", w.USHORT), ("data", w.USHORT)]


class UNIAO(ctypes.Union):
    _fields_ = [("ulButtons", w.ULONG), ("b", BOTOES)]


class RAWMOUSE(ctypes.Structure):
    _fields_ = [("usFlags", w.USHORT), ("u", UNIAO), ("ulRawButtons", w.ULONG),
                ("lLastX", w.LONG), ("lLastY", w.LONG), ("ulExtra", w.ULONG)]


class RAWINPUT(ctypes.Structure):
    _fields_ = [("header", RAWINPUTHEADER), ("mouse", RAWMOUSE)]


user32.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASS)]
user32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND,
                                   w.HMENU, w.HINSTANCE, w.LPVOID]
user32.CreateWindowExW.restype = w.HWND
user32.RegisterRawInputDevices.argtypes = [ctypes.POINTER(RAWINPUTDEVICE), w.UINT, w.UINT]
user32.GetRawInputData.argtypes = [w.HANDLE, w.UINT, w.LPVOID, ctypes.POINTER(w.UINT), w.UINT]
user32.GetRawInputData.restype = w.UINT
kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]
kernel32.GetModuleHandleW.restype = w.HMODULE

MAPA = {"esq": (0x01, 0x02), "dir": (0x04, 0x08), "meio": (0x10, 0x20),
        "x1": (0x40, 0x80), "x2": (0x100, 0x200)}


def wndproc(hwnd, msg, wp, lp):
    global volante
    if msg == 0x00FF:  # WM_INPUT
        dados = RAWINPUT()
        tam = w.UINT(ctypes.sizeof(dados))
        lidos = user32.GetRawInputData(lp, 0x10000003, ctypes.byref(dados),
                                       ctypes.byref(tam), ctypes.sizeof(RAWINPUTHEADER))
        if lidos != 0xFFFFFFFF and dados.header.dwType == 0:
            m = dados.mouse
            flags = m.u.b.flags
            with trava:
                if ligado and not m.usFlags & 1:  # so movimento relativo
                    # sens 100 = 600 pontos do mouse do centro ao batente
                    volante += m.lLastX * config["sens"] / 100 / 600
                    volante = max(-1.0, min(1.0, volante))
                for nome, (desce, sobe) in MAPA.items():
                    if flags & desce:
                        botoes.add(nome)
                    if flags & sobe:
                        botoes.discard(nome)
                if ligado and flags & 0x0800:  # rodinha
                    marchas.append(ctypes.c_short(m.u.b.data).value > 0)
    return user32.DefWindowProcW(hwnd, msg, wp, lp)


ponteiro_wndproc = WNDPROC(wndproc)


def thread_mouse():
    inst = kernel32.GetModuleHandleW(None)
    classe = WNDCLASS(lpfnWndProc=ponteiro_wndproc, hInstance=inst, lpszClassName="MouseVolante")
    user32.RegisterClassW(ctypes.byref(classe))
    hwnd = user32.CreateWindowExW(0, "MouseVolante", None, 0, 0, 0, 0, 0,
                                  w.HWND(-3), None, inst, None)
    disp = RAWINPUTDEVICE(1, 2, 0x100, hwnd)  # mouse, recebe mesmo em segundo plano
    if not user32.RegisterRawInputDevices(ctypes.byref(disp), 1, ctypes.sizeof(disp)):
        return
    msg = w.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.DispatchMessageW(ctypes.byref(msg))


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
    status.config(text="LIGADO" if ligado else "DESLIGADO (F8)",
                  fg="#1a8f3c" if ligado else "#b00")
    x = 150 + volante * 145
    barra.coords(ponteiro, x - 4, 2, x + 4, 22)
    janela.after(30, atualizar)


janela.protocol("WM_DELETE_WINDOW", fechar)
threading.Thread(target=thread_mouse, daemon=True).start()
controle = threading.Thread(target=thread_controle, daemon=True)
controle.start()
atualizar()
janela.mainloop()

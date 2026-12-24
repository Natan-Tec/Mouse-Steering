#!/usr/bin/env python3
# Mouse Volante (Linux): o mouse vira um controle de Xbox 360, reconhecido pelo Wine/Proton
# F8 liga/desliga | F9 centraliza o volante | F10 fecha
import json
import os
import select
import threading
import time
import tkinter as tk
from tkinter import messagebox


def erro(texto):
    raiz = tk.Tk()
    raiz.withdraw()
    messagebox.showerror("Mouse Volante", texto)
    raise SystemExit(1)


try:
    import evdev
    from evdev import AbsInfo, UInput, ecodes as e
except ImportError:
    erro("Falta o python3-evdev. Rode o instalar.sh.")

ARQ_CONFIG = os.path.expanduser("~/.config/mouse_volante.json")
config = {"sens": 100, "retorno": 0, "travar": 1}
try:
    with open(ARQ_CONFIG) as f:
        config.update(json.load(f))
except (OSError, ValueError):
    pass

# ---------------- Controle virtual (mesma identidade de um Xbox 360 com fio) ----------------
BOTOES_X360 = [e.BTN_A, e.BTN_B, e.BTN_X, e.BTN_Y, e.BTN_TL, e.BTN_TR,
               e.BTN_SELECT, e.BTN_START, e.BTN_MODE, e.BTN_THUMBL, e.BTN_THUMBR]
stick = AbsInfo(value=0, min=-32768, max=32767, fuzz=0, flat=0, resolution=0)
gatilho = AbsInfo(value=0, min=0, max=255, fuzz=0, flat=0, resolution=0)
hat = AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0)
try:
    pad = UInput(
        {e.EV_KEY: BOTOES_X360,
         e.EV_ABS: [(e.ABS_X, stick), (e.ABS_Y, stick), (e.ABS_Z, gatilho),
                    (e.ABS_RX, stick), (e.ABS_RY, stick), (e.ABS_RZ, gatilho),
                    (e.ABS_HAT0X, hat), (e.ABS_HAT0Y, hat)]},
        name="Microsoft X-Box 360 pad",
        vendor=0x045E, product=0x028E, version=0x0110, bustype=e.BUS_USB)
except Exception as ex:
    erro("Sem acesso ao /dev/uinput.\nRode o instalar.sh e reinicie o PC.\n\n" + str(ex))

# ---------------- Mouse e teclado reais ----------------
mouses, teclados = [], []
for caminho in evdev.list_devices():
    try:
        d = evdev.InputDevice(caminho)
    except OSError:
        continue
    caps = d.capabilities()
    teclas = caps.get(e.EV_KEY, [])
    if e.REL_X in caps.get(e.EV_REL, []) and e.BTN_LEFT in teclas:
        mouses.append(d)
    if e.KEY_F8 in teclas:
        teclados.append(d)

if not mouses or not teclados:
    erro("Não achei o mouse ou o teclado.\nRode o instalar.sh e reinicie o PC.\n"
         "(Touchpad não serve: use um mouse.)")

ligado = False
rodando = True
travado = []          # mouses presos (o jogo não recebe o mouse)
volante = 0.0
aviso = ""


def soltar():
    while travado:
        try:
            travado.pop().ungrab()
        except OSError:
            pass


def prender():
    global aviso
    for m in mouses:
        # receptor que junta teclado e mouse não é preso, para não travar o teclado
        if m in travado or e.KEY_A in m.capabilities().get(e.EV_KEY, []):
            continue
        try:
            m.grab()
            travado.append(m)
        except OSError:
            aviso = "Outro programa está prendendo o mouse"


def laco():
    global ligado, rodando, volante, aviso
    seguros = set()          # botões do mouse pressionados
    marchas = []
    acel = freio = 0.0
    marcha, marcha_fim, proxima = None, 0.0, 0.0
    ultimo = time.perf_counter()
    dispositivos = {d.fd: d for d in mouses + teclados}
    try:
        while rodando:
            prontos = select.select(list(dispositivos), [], [], 0.004)[0]
            for fd in prontos:
                try:
                    eventos = list(dispositivos[fd].read())
                except BlockingIOError:
                    continue
                except OSError:      # desconectado
                    d = dispositivos.pop(fd)
                    if d in travado:
                        travado.remove(d)
                    aviso = "Dispositivo desconectado: reabra o programa"
                    continue
                for ev in eventos:
                    if ev.type == e.EV_REL and ev.code == e.REL_X and ligado:
                        volante += ev.value * config["sens"] / 100 / 600
                        volante = max(-1.0, min(1.0, volante))
                    elif ev.type == e.EV_REL and ev.code == e.REL_WHEEL and ligado:
                        marchas.append(ev.value > 0)
                    elif ev.type == e.EV_KEY:
                        if e.BTN_LEFT <= ev.code <= e.BTN_TASK:
                            if ev.value:
                                seguros.add(ev.code)
                            else:
                                seguros.discard(ev.code)
                        elif ev.value == 1 and ev.code == e.KEY_F8:
                            ligado = not ligado
                            volante = acel = freio = 0.0
                            marchas.clear()
                            aviso = ""
                        elif ev.value == 1 and ev.code == e.KEY_F9:
                            volante = 0.0
                        elif ev.value == 1 and ev.code == e.KEY_F10:
                            rodando = False

            # só prende o mouse com todos os botões soltos, para nenhum ficar "grudado"
            if ligado and config["travar"]:
                if not travado and not seguros:
                    prender()
            elif travado and not seguros:
                soltar()

            agora = time.perf_counter()
            dt, ultimo = agora - ultimo, agora
            if ligado:
                if config["retorno"]:
                    volante -= volante * min(1.0, config["retorno"] / 100 * 5 * dt)
                acel = min(1.0, acel + dt / 0.15) if e.BTN_LEFT in seguros else max(0.0, acel - dt / 0.08)
                freio = min(1.0, freio + dt / 0.15) if e.BTN_RIGHT in seguros else max(0.0, freio - dt / 0.08)
                if marchas and agora >= proxima:
                    marcha = e.BTN_TR if marchas.pop(0) else e.BTN_TL
                    marcha_fim, proxima = agora + 0.08, agora + 0.16

            trocando = ligado and agora < marcha_fim
            pad.write(e.EV_ABS, e.ABS_X, int(volante * 32767))
            pad.write(e.EV_ABS, e.ABS_RZ, int(acel * 255))
            pad.write(e.EV_ABS, e.ABS_Z, int(freio * 255))
            pad.write(e.EV_KEY, e.BTN_TR, int(trocando and marcha == e.BTN_TR))
            pad.write(e.EV_KEY, e.BTN_TL, int(trocando and marcha == e.BTN_TL))
            pad.write(e.EV_KEY, e.BTN_A, int(ligado and e.BTN_MIDDLE in seguros))
            pad.write(e.EV_KEY, e.BTN_B, int(ligado and e.BTN_SIDE in seguros))
            pad.write(e.EV_KEY, e.BTN_Y, int(ligado and e.BTN_EXTRA in seguros))
            pad.syn()
    finally:
        soltar()
        rodando = False


# ---------------- Janela ----------------
janela = tk.Tk()
janela.title("Mouse Volante")
janela.resizable(False, False)
status = tk.Label(janela, font=("Sans", 14, "bold"), width=24)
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
slider("Volta ao centro sozinho (0 = não volta)", "retorno", 0, 100)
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
        thread.join(timeout=1)
        try:
            os.makedirs(os.path.dirname(ARQ_CONFIG), exist_ok=True)
            with open(ARQ_CONFIG, "w") as f:
                json.dump(config, f)
        except OSError:
            pass
        pad.close()
        janela.destroy()
        return
    status.config(text=aviso or ("LIGADO" if ligado else "DESLIGADO (F8)"),
                  font=("Sans", 9 if aviso else 14, "bold"),
                  fg="#1a8f3c" if ligado and not aviso else "#b00")
    x = 150 + volante * 145
    barra.coords(ponteiro, x - 4, 2, x + 4, 22)
    janela.after(30, atualizar)


janela.protocol("WM_DELETE_WINDOW", fechar)
thread = threading.Thread(target=laco, daemon=True)
thread.start()
atualizar()
janela.mainloop()

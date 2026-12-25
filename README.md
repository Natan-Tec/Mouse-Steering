# Mouse Steering (Mouse Volante)

Faz o mouse virar um controle de Xbox 360, para usar mouse steering em jogos sem suporte.

## Linux (Mint, Ubuntu, Debian)
Testado no 18 Wheels of Steel Haulin'.

1. Na pasta `linux`, rode `bash instalar.sh` (sem sudo).
2. Saia da sessão e entre de novo, ou reinicie.
3. Abra **Mouse Volante** pelo menu.

No Wine, confira o controle com `wine control joy.cpl`. O instalador coloca o usuário no grupo `input`, o que permite a qualquer programa seu ler teclado e mouse. Touchpad não serve.

## Windows
**Em ajuste.** A opção **Esconder o mouse do jogo enquanto ligado** ainda não foi confirmada em jogo. Se o jogo rodar como administrador, abra o programa também como administrador.

1. Instale o Python.
2. Rode `pip install vgamepad` e aceite a instalação do driver ViGEmBus.
3. Abra `windows/mouse_volante.pyw`.

### Se o mouse continuar mexendo no jogo
1. Baixe o [Interception](https://github.com/oblitum/Interception/releases) e extraia.
2. Abra o CMD como administrador na pasta `command line installer`, rode `install-interception.exe /install` e reinicie o PC.
3. Copie `library\\x64\\interception.dll` (ou `x86`, se o seu Python for de 32 bits) para a pasta do `mouse_volante.pyw`.
4. Abra o programa e confira se aparece **Modo: driver Interception**.

Para remover: `install-interception.exe /uninstall` e reinicie. Alguns anti-cheats bloqueiam esse driver.

## Controles
| Mouse / tecla | Ação |
|---|---|
| Mover para os lados | Volante |
| Botão esquerdo | Acelerar (RT) |
| Botão direito | Freio (LT) |
| Rodinha | Marcha (RB / LB) |
| Botão do meio | A |
| Botões laterais | B e Y |
| F8 | Liga / desliga |
| F9 | Centraliza o volante |
| F10 | Fecha |

Abra o programa antes do jogo. Alguns anti-cheats de jogos online não aceitam controle virtual.

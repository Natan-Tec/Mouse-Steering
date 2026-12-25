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

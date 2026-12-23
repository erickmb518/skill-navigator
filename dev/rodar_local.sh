#!/usr/bin/env bash
# dev/rodar_local.sh - Roda o console de teste da Navegação Auxiliada no seu computador (Linux), com o navegador
# local: o site vê a sua internet direto. A primeira vez instala tudo em .venv (uns 400 MB com o navegador); as
# seguintes só sobem.
#
#   bash dev/rodar_local.sh        # depois abra http://127.0.0.1:8792
#
# Portas: CONSOLE_PORT (padrão 8792) e BROWSER_PORT (padrão 3995). Ctrl+C para tudo.
set -euo pipefail
cd "$(dirname "$0")/.."

PORT="${CONSOLE_PORT:-8792}"
BROWSER_PORT="${BROWSER_PORT:-3995}"

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
  echo "Falta o Python 3.10 ou mais novo. Instale com: sudo apt install python3" >&2
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo "Criando o ambiente em .venv ..."
  if ! python3 -m venv .venv; then
    rm -rf .venv
    echo "Não deu para criar o ambiente. Instale com: sudo apt install python3-venv  (e rode de novo)" >&2
    exit 1
  fi
fi

if ! .venv/bin/python -c 'import playwright, fastmcp, starlette, uvicorn' 2>/dev/null; then
  echo "Instalando as dependências (alguns minutos na primeira vez) ..."
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
fi

echo "Conferindo o navegador ..."
.venv/bin/playwright install chromium-headless-shell >/dev/null
if ! .venv/bin/python - <<'EOF' 2>/dev/null
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        await (await p.chromium.launch()).close()
asyncio.run(main())
EOF
then
  echo "O navegador não abre: faltam bibliotecas do sistema. Instale com:" >&2
  echo "  sudo $(pwd)/.venv/bin/playwright install-deps chromium" >&2
  echo "e rode este script de novo." >&2
  exit 1
fi

.venv/bin/playwright run-server --port "$BROWSER_PORT" --host 127.0.0.1 >/dev/null 2>&1 &
BROWSER_PID=$!
trap 'kill "$BROWSER_PID" 2>/dev/null || true' EXIT
sleep 2

echo
echo "Pronto. Abra http://127.0.0.1:$PORT no seu navegador (Ctrl+C aqui para parar)."
echo "Digite a sua chave de IA em Minhas Chaves: ela fica só na memória da página."
CONSOLE_PORT="$PORT" BROWSER_WS_ENDPOINT="ws://127.0.0.1:$BROWSER_PORT/" .venv/bin/python dev/console.py

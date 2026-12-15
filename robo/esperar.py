"""Espera o próximo horário da fila e aciona o robô (workflow Instagram).

O agendamento (cron) do GitHub atrasa horas. Este script roda no workflow "Acionar no horário", que começa quando a
fila recebe posts novos: lê fila/fila.json na main, dorme até o próximo "quando" e aciona instagram.yml uma vez.
Não publica nada: quem publica é robo/postar.py.

Uso: python robo/esperar.py          espera o próximo post
     python robo/esperar.py teste    aciona na hora (com nada vencido na fila, o robô não posta nada)
"""
import base64
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

BRT = timezone(timedelta(hours=-3))
LIMITE = timedelta(hours=5, minutes=45)  # cada job do GitHub dura no máximo 6 h
API = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}"
H = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}


def horarios():
    """Horários da fila como está agora na main."""
    r = requests.get(f"{API}/contents/fila/fila.json", params={"ref": "main"}, headers=H, timeout=30)
    r.raise_for_status()
    return [datetime.fromisoformat(i["quando"]) for i in json.loads(base64.b64decode(r.json()["content"]))]


def acionar():
    r = requests.post(f"{API}/actions/workflows/instagram.yml/dispatches", headers=H, json={"ref": "main"}, timeout=30)
    r.raise_for_status()
    print(f"[caze] robô acionado às {datetime.now(BRT):%d/%m %H:%M:%S}", flush=True)


def main():
    if "teste" in sys.argv[1:]:
        acionar()
        return
    inicio = datetime.now(BRT)
    futuros = sorted(q for q in horarios() if q > inicio)
    if not futuros:
        print("[caze] nenhum post futuro na fila")
        return
    alvo = futuros[0] + timedelta(seconds=45)
    fim = min(alvo, inicio + LIMITE)
    print(f"[caze] próximo post: {futuros[0].astimezone(BRT):%d/%m %H:%M}; esperando até {fim.astimezone(BRT):%H:%M}", flush=True)
    while (falta := (fim - datetime.now(BRT)).total_seconds()) > 0:
        time.sleep(min(falta, 300))
    if fim == alvo:
        acionar()
    else:
        print("[caze] ainda não é a hora: o próximo job continua a espera")


if __name__ == "__main__":
    main()

"""Publica no Instagram @cazeshoes os itens da FILA (fila/fila.json), cada um no seu horário.

A tarefa diária de criação (Claude) gera os criativos, copia para fila/ e acrescenta os itens em fila/fila.json.
O GitHub Pages publica a pasta fila/ (o Instagram baixa as mídias por endereço público) e este robô,
rodando a cada 30 min no GitHub Actions, posta pela API oficial da Meta o que já chegou na hora.

Formato de cada item:
  {"id": "2026-12-09-reels-kits-natal", "tipo": "reels" | "feed" | "carrossel" | "story",
   "arquivos": ["2026-12-09-reels-kits-natal.mp4"], "capa": "<jpg opcional do reels>",
   "legenda": "...", "quando": "2026-12-09T12:30:00-03:00"}

Segredos/variáveis do repositório (Settings > Secrets and variables > Actions):
  IG_TOKEN    (segredo)  token do usuário do sistema com instagram_content_publish
  IG_USER_ID  (variável) ID da conta do Instagram @cazeshoes
Sem IG_TOKEN, não posta nada. O que já foi postado fica em dados/postados.json (não repete).
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
FILA = RAIZ / "fila"
ESTADO = RAIZ / "dados" / "postados.json"
BRT = timezone(timedelta(hours=-3))
GRAPH = "https://graph.facebook.com/v21.0"
URL = os.environ.get("BASE_URL", "").rstrip("/")
VIDEO = (".mp4", ".mov")


def ler(p, padrao):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def _graph(metodo, caminho, token, **params):
    r = requests.request(metodo, f"{GRAPH}/{caminho}", params={**params, "access_token": token}, timeout=90)
    try:
        corpo = r.json()
    except ValueError:
        corpo = {}
    if not r.ok or "error" in corpo:
        raise RuntimeError(f"{caminho}: {r.status_code} {(corpo.get('error') or {}).get('message') or r.text[:200]}")
    return corpo


def no_ar(url, tentativas=8):
    for _ in range(tentativas):
        try:
            if requests.head(url, timeout=20, allow_redirects=True).status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(20)
    return False


def _pronto(token, cont, voltas=40):
    for _ in range(voltas):
        st = _graph("GET", cont, token, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {cont}: {st}")
        time.sleep(10)
    raise RuntimeError(f"container {cont}: demorou demais")


def publicar(token, conta, **campos):
    cont = _graph("POST", f"{conta}/media", token, **campos)["id"]
    _pronto(token, cont)
    return _graph("POST", f"{conta}/media_publish", token, creation_id=cont)["id"]


def _midia(url):
    return {"media_type": "VIDEO", "video_url": url} if url.lower().endswith(VIDEO) else {"image_url": url}


def postar_item(token, conta, it):
    urls = [f"{URL}/{a}" for a in it["arquivos"]]
    for u in urls:
        if not no_ar(u):
            raise RuntimeError(f"arquivo ainda não está no ar: {u}")
    leg = it.get("legenda", "")[:2200]
    tipo = it["tipo"]
    if tipo == "reels":
        extra = {"cover_url": f"{URL}/{it['capa']}"} if it.get("capa") else {}
        return publicar(token, conta, media_type="REELS", video_url=urls[0], caption=leg, share_to_feed="true", **extra)
    if tipo == "story":
        m = _midia(urls[0])
        m["media_type"] = "STORIES"
        return publicar(token, conta, **m)
    if tipo == "feed":
        return publicar(token, conta, caption=leg, **_midia(urls[0]))
    if tipo == "carrossel":
        filhos = []
        for u in urls[:10]:
            c = _graph("POST", f"{conta}/media", token, is_carousel_item="true", **_midia(u))["id"]
            _pronto(token, c)
            filhos.append(c)
        return publicar(token, conta, media_type="CAROUSEL", children=",".join(filhos), caption=leg)
    raise RuntimeError(f"tipo desconhecido: {tipo}")


def main():
    token = os.environ.get("IG_TOKEN", "")
    conta = os.environ.get("IG_USER_ID", "")
    if not token or not conta or not URL:
        print("[caze] sem IG_TOKEN, IG_USER_ID ou BASE_URL: nada postado")
        return
    arq = FILA / "fila.json"
    itens = ler(arq, [])
    estado = ler(ESTADO, {"feitos": []})
    feitos = estado.setdefault("feitos", [])
    agora = datetime.now(BRT)
    ficam, saem, n = [], [], 0
    for it in sorted(itens, key=lambda x: x.get("quando", "")):
        try:
            quando = datetime.fromisoformat(it["quando"])
        except (KeyError, ValueError):
            quando = agora
        if it.get("id") in feitos:
            saem.append(it)
        elif quando > agora or n >= 3:
            ficam.append(it)
        elif agora - quando > timedelta(hours=20):
            print(f"[caze] {it.get('id')} passou da hora, descartado")
            saem.append(it)
        else:
            n += 1
            try:
                mid = postar_item(token, conta, it)
                print(f"[caze] {it['id']} publicado ({mid})")
                feitos.append(it["id"])
                estado.setdefault("log", []).append({"id": it["id"], "tipo": it["tipo"], "quando": agora.isoformat(timespec="minutes"), "midia": mid})
                saem.append(it)
            except (RuntimeError, KeyError, requests.RequestException) as e:
                it["tentativas"] = it.get("tentativas", 0) + 1
                print(f"[caze] {it.get('id')} falhou ({it['tentativas']}ª vez): {e}")
                (saem if it["tentativas"] >= 3 else ficam).append(it)
    del feitos[:-300]
    estado["log"] = estado.get("log", [])[-300:]
    usados = {a for it in ficam for a in it.get("arquivos", []) + ([it["capa"]] if it.get("capa") else [])}
    for it in saem:
        for a in it.get("arquivos", []) + ([it["capa"]] if it.get("capa") else []):
            if a not in usados:
                (FILA / a).unlink(missing_ok=True)
    arq.write_text(json.dumps(ficam, ensure_ascii=False, indent=1), encoding="utf-8")
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

"""Publica no Instagram @cazeshoes os itens da FILA (fila/fila.json), cada um no seu horário.

A tarefa diária de criação (Claude) gera os criativos, copia para fila/ e acrescenta os itens em fila/fila.json.
O GitHub Pages publica a pasta fila/ (o Instagram baixa as mídias por endereço público) e este robô,
rodando a cada 30 min no GitHub Actions, posta pela API oficial da Meta o que já chegou na hora.

Formato de cada item:
  {"id": "2026-12-09-reels-kits-natal", "tipo": "reels" | "feed" | "carrossel" | "story",
   "arquivos": ["2026-12-09-reels-kits-natal.mp4"], "capa": "<jpg opcional do reels>",
   "legenda": "...", "quando": "2026-12-09T12:30:00-03:00"}

Segredos/variáveis do repositório (Settings > Secrets and variables > Actions):
  IG_TOKEN    (segredo)  token da conta @cazeshoes gerado no app "Caze Publicador" (Instagram API, login do Instagram)
  IG_USER_ID  (variável) ID da conta do Instagram @cazeshoes (17841447218028074)
  GH_PAT      (segredo, opcional) token do GitHub com permissão de escrever segredos neste repositório:
              se a Meta devolver um token NOVO na renovação, o robô grava sozinho no IG_TOKEN.
O token do Instagram vale 60 dias; o robô renova toda semana (endpoint refresh_access_token) e guarda só a
validade em dados/token.json (nunca o token). Sem IG_TOKEN, não posta nada.
O que já foi postado fica em dados/postados.json (não repete).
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
GRAPH = os.environ.get("IG_GRAPH", "")  # vazio = descobre sozinho (graph.instagram.com ou graph.facebook.com)
TOKEN_INFO = RAIZ / "dados" / "token.json"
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


def _gravar_segredo(novo):
    """Grava o token renovado no segredo IG_TOKEN (precisa de GH_PAT e PyNaCl)."""
    pat, repo = os.environ.get("GH_PAT", ""), os.environ.get("GITHUB_REPOSITORY", "")
    if not pat or not repo:
        return False
    try:
        from base64 import b64encode
        from nacl import encoding, public
        h = {"Authorization": f"Bearer {pat}", "Accept": "application/vnd.github+json"}
        chave = requests.get(f"https://api.github.com/repos/{repo}/actions/secrets/public-key", headers=h, timeout=30).json()
        caixa = public.SealedBox(public.PublicKey(chave["key"].encode(), encoding.Base64Encoder()))
        cifrado = b64encode(caixa.encrypt(novo.encode())).decode()
        r = requests.put(f"https://api.github.com/repos/{repo}/actions/secrets/IG_TOKEN", headers=h, timeout=30,
                         json={"encrypted_value": cifrado, "key_id": chave["key_id"]})
        return r.status_code in (201, 204)
    except Exception as e:  # noqa: BLE001
        print(f"[caze] não consegui gravar o token novo: {e}")
        return False


def escolher_host(token, conta):
    """O token do app pode valer em graph.instagram.com ou em graph.facebook.com: testa os dois."""
    global GRAPH
    if GRAPH:
        return True
    for host in ("https://graph.instagram.com/v21.0", "https://graph.facebook.com/v21.0"):
        try:
            r = requests.get(f"{host}/{conta}", params={"fields": "username", "access_token": token}, timeout=30)
            if r.ok and "username" in r.json():
                GRAPH = host
                print(f"[caze] API: {host} (@{r.json()['username']})")
                return True
        except (requests.RequestException, ValueError):
            pass
    print("[caze] ERRO: o token não abriu a conta em nenhuma das APIs (token inválido ou sem permissão)")
    info = ler(TOKEN_INFO, {})
    info["erro"] = "token inválido ou sem permissão"
    TOKEN_INFO.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return False


def renovar_token(token):
    """Renova o token de 60 dias uma vez por semana. Guarda só a validade (nunca o token)."""
    info = ler(TOKEN_INFO, {})
    agora = datetime.now(BRT)
    try:
        ultimo = datetime.fromisoformat(info.get("renovado_em", "2000-01-01T00:00:00-03:00"))
    except ValueError:
        ultimo = datetime(2000, 1, 1, tzinfo=BRT)
    if agora - ultimo < timedelta(days=6) or info.get("nunca_vence") or "graph.instagram.com" not in GRAPH:
        if "graph.facebook.com" in GRAPH and not info.get("nunca_vence"):
            TOKEN_INFO.write_text(json.dumps({"nunca_vence": True, "conferido_em": agora.isoformat(timespec="minutes")},
                                             ensure_ascii=False, indent=1), encoding="utf-8")
        return token
    try:
        r = requests.get("https://graph.instagram.com/refresh_access_token", timeout=60,
                         params={"grant_type": "ig_refresh_token", "access_token": token}).json()
    except (requests.RequestException, ValueError) as e:
        print(f"[caze] renovação do token falhou: {e}")
        return token
    if "access_token" not in r:
        # token de usuário do sistema (nunca vence) não se renova: só registra
        print(f"[caze] token não precisa/aceita renovação: {(r.get('error') or {}).get('message', r)}")
        TOKEN_INFO.write_text(json.dumps({"nunca_vence": True, "conferido_em": agora.isoformat(timespec="minutes")},
                                         ensure_ascii=False, indent=1), encoding="utf-8")
        return token
    novo = r["access_token"]
    info = {"renovado_em": agora.isoformat(timespec="minutes"),
            "vence_em": (agora + timedelta(seconds=int(r.get("expires_in", 0)))).date().isoformat(),
            "token_mudou": novo != token}
    if novo != token:
        info["gravado_no_segredo"] = _gravar_segredo(novo)
        if not info["gravado_no_segredo"]:
            print("[caze] ATENÇÃO: a Meta devolveu um token novo e ele não foi gravado no IG_TOKEN. Gere outro no app.")
    TOKEN_INFO.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[caze] token renovado; vence em {info['vence_em']}")
    return novo


def main():
    token = os.environ.get("IG_TOKEN", "")
    conta = os.environ.get("IG_USER_ID", "")
    if not token or not conta or not URL:
        print("[caze] sem IG_TOKEN, IG_USER_ID ou BASE_URL: nada postado")
        return
    if not escolher_host(token, conta):
        return
    token = renovar_token(token)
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

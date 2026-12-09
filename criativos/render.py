"""Gera a arte (PNG/JPG) ou o vídeo (MP4 H.264 + AAC mudo) de um modelo HTML de criativos/.

Uso:
  python3 criativos/render.py <arquivo.html> <largura> <altura> still   -> PNG ao lado do HTML (mesmo nome)
  python3 criativos/render.py <arquivo.html> 1080 1920 frames:1.5,4,12   -> JPGs de conferência em /tmp/prev
  python3 criativos/render.py <arquivo.html> 1080 1920 video             -> MP4 ao lado do HTML

Modelos animados usam GSAP com timeline pausada e expõem window.DUR (segundos) e window.setT(t).
"""
import asyncio, os, shutil, subprocess, sys
from pathlib import Path
from playwright.async_api import async_playwright

html = Path(sys.argv[1]).resolve(); W, H = int(sys.argv[2]), int(sys.argv[3]); modo = sys.argv[4] if len(sys.argv) > 4 else "video"
saida = html.with_suffix("")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": W, "height": H})
        await pg.goto(html.as_uri(), wait_until="load"); await pg.evaluate("document.fonts.ready"); await pg.wait_for_timeout(400)
        if modo == "still":
            await pg.screenshot(path=f"{saida}.png"); await b.close(); print(f"{saida}.png"); return
        if modo.startswith("frames"):
            os.makedirs("/tmp/prev", exist_ok=True)
            for t in [float(x) for x in modo.split(":")[1].split(",")]:
                await pg.evaluate(f"window.setT({t})"); f = f"/tmp/prev/{html.stem}_{t}.jpg"
                await pg.screenshot(path=f, type="jpeg", quality=80); print(f)
            await b.close(); return
        dur = await pg.evaluate("window.DUR"); fd = Path(f"/tmp/frames_{html.stem}"); shutil.rmtree(fd, ignore_errors=True); fd.mkdir()
        for i in range(int(round(dur * 30))):
            await pg.evaluate(f"window.setT({i/30})"); await pg.screenshot(path=fd / f"{i:05d}.jpg", type="jpeg", quality=92)
        await b.close()
        tmp = f"{saida}.tmp.mp4"
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{fd}/%05d.jpg", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                            "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", tmp])
        shutil.rmtree(fd, ignore_errors=True)
        if r.returncode == 0:
            os.replace(tmp, f"{saida}.mp4"); print(f"{saida}.mp4")
        else:
            sys.exit("ffmpeg falhou")

asyncio.run(main())

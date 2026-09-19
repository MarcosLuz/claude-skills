#!/usr/bin/env python3
"""
realismo.py - tira o aspecto de plastico de imagens e videos gerados por IA.

Contraste local + microtextura + dessaturacao leve + grao + vinheta.
Tudo via ffmpeg, sem modelo de IA, sem upload, roda offline.

Uso:
    python realismo.py <arquivo-ou-pasta> [--nivel medio] [--comparar] [--so-comparar]
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

IMAGENS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEOS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}

# Cadeias validadas em 19/09/2026 sobre material real da fabrica de anuncios.
# A vinheta fica (decisao do Marcos). O padrao e "medio".
FILTROS_IMAGEM = {
    "suave": ("unsharp=11:11:0.35:11:11:0.0,cas=strength=0.20,"
              "eq=contrast=1.02:saturation=0.97,"
              "smartblur=lr=1:ls=0:lt=0:cr=2:cs=0.5:ct=0,"
              "noise=alls=5:allf=u,vignette=PI/7"),
    "medio": ("unsharp=11:11:0.50:11:11:0.0,cas=strength=0.30,"
              "eq=contrast=1.03:saturation=0.95,"
              "smartblur=lr=1:ls=0:lt=0:cr=2:cs=0.5:ct=0,"
              "noise=alls=8:allf=u,vignette=PI/6"),
    "forte": ("unsharp=11:11:0.70:11:11:0.0,cas=strength=0.45,"
              "eq=contrast=1.05:saturation=0.93,"
              "smartblur=lr=1:ls=0:lt=0:cr=2:cs=0.5:ct=0,"
              "noise=alls=12:allf=u,vignette=PI/5"),
}

FILTROS_VIDEO = {
    "suave": ("unsharp=9:9:0.40:9:9:0.0,cas=strength=0.22,"
              "eq=contrast=1.02:saturation=0.97,"
              "noise=alls=4:allf=t+u,vignette=PI/8"),
    "medio": ("unsharp=9:9:0.60:9:9:0.0,cas=strength=0.35,"
              "eq=contrast=1.04:saturation=0.96,"
              "noise=alls=7:allf=t+u,vignette=PI/7"),
    "forte": ("unsharp=9:9:0.80:9:9:0.0,cas=strength=0.50,"
              "eq=contrast=1.06:saturation=0.94,"
              "noise=alls=11:allf=t+u,vignette=PI/6"),
}

# Recorte heuristico do rosto no comparativo (UGC vertical: rosto no alto/centro).
ROSTO_PADRAO = (0.25, 0.08, 0.50, 0.35)  # x, y, w, h em fracao do quadro

ALTURA_PAINEL = 900


def erro(msg):
    print("ERRO: " + msg, file=sys.stderr)
    sys.exit(1)


def checar_ffmpeg():
    for exe in ("ffmpeg", "ffprobe"):
        if not shutil.which(exe):
            erro(exe + " nao encontrado no PATH. Instale com: winget install Gyan.FFmpeg")


def achar_fonte():
    candidatos = [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for c in candidatos:
        if os.path.exists(c):
            # ffmpeg exige escapar os dois-pontos do drive dentro do filtro
            return c.replace("\\", "/").replace(":", "\\:")
    return None


def rodar(args):
    p = subprocess.run(args, capture_output=True, text=True, errors="replace")
    return p.returncode == 0, (p.stderr or "").strip()


def sondar(caminho):
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-show_entries", "format=duration",
         "-of", "json", str(caminho)],
        capture_output=True, text=True, errors="replace",
    )
    if p.returncode != 0:
        return None
    try:
        d = json.loads(p.stdout)
        st = (d.get("streams") or [{}])[0]
        dur = float((d.get("format") or {}).get("duration") or 0)
        return int(st.get("width", 0)), int(st.get("height", 0)), dur
    except Exception:
        return None


def tem_audio(caminho):
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(caminho)],
        capture_output=True, text=True, errors="replace",
    )
    return bool(p.stdout.strip())


def rotulo(texto, fonte, tam=30):
    """Trecho de drawtext para colar no fim de uma cadeia de filtros."""
    if not fonte:
        return ""
    return (",drawtext=fontfile='" + fonte + "':text='" + texto + "'"
            ":x=(w-tw)/2:y=h-" + str(tam + 28) +
            ":fontsize=" + str(tam) +
            ":fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=12")


def caixa_rosto(w, h, recorte):
    fx, fy, fw, fh = recorte
    cw = max(16, (int(w * fw) // 2) * 2)
    ch = max(16, (int(h * fh) // 2) * 2)
    cx = max(0, min(w - cw, int(w * fx)))
    cy = max(0, min(h - ch, int(h * fy)))
    return cw, ch, cx, cy


def painel_quadruplo(vf, cw, ch, cx, cy, fonte, nivel, nitido_no_zoom=False):
    """ANTES | DEPOIS | ANTES rosto | DEPOIS rosto, lado a lado."""
    escala_zoom = "scale=-2:" + str(ALTURA_PAINEL)
    if nitido_no_zoom:
        escala_zoom += ":flags=neighbor"
    return (
        "[0:v]split=4[o1][o2][p1][p2];"
        "[o1]scale=-2:" + str(ALTURA_PAINEL) + rotulo("ANTES", fonte) + "[a];"
        "[p1]" + vf + ",scale=-2:" + str(ALTURA_PAINEL) +
        rotulo("DEPOIS " + nivel.upper(), fonte) + "[b];"
        "[o2]crop=" + str(cw) + ":" + str(ch) + ":" + str(cx) + ":" + str(cy) + "," +
        escala_zoom + rotulo("ANTES rosto", fonte) + "[c];"
        "[p2]" + vf + ",crop=" + str(cw) + ":" + str(ch) + ":" + str(cx) + ":" + str(cy) + "," +
        escala_zoom + rotulo("DEPOIS rosto", fonte) + "[d];"
        "[a][b][c][d]hstack=inputs=4"
    )


# ---------------------------------------------------------------- imagem

def tratar_imagem(entrada, saida, nivel):
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(entrada), "-vf", FILTROS_IMAGEM[nivel]]
    if saida.suffix.lower() in (".jpg", ".jpeg"):
        args += ["-q:v", "2"]
    args += [str(saida)]
    return rodar(args)


def comparar_imagem(entrada, destino, nivel, fonte, recorte):
    info = sondar(entrada)
    if not info:
        return False, "nao consegui ler as dimensoes"
    w, h, _ = info
    cw, ch, cx, cy = caixa_rosto(w, h, recorte)
    saida = destino / ("_comparativo_" + entrada.stem + ".jpg")
    fc = painel_quadruplo(FILTROS_IMAGEM[nivel], cw, ch, cx, cy, fonte, nivel)
    ok, err = rodar(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                     "-i", str(entrada), "-filter_complex", fc, "-q:v", "2", str(saida)])
    return ok, (str(saida) if ok else err)


# ---------------------------------------------------------------- video

def tratar_video(entrada, saida, nivel):
    base = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(entrada),
            "-vf", FILTROS_VIDEO[nivel], "-c:v", "libx264", "-crf", "17",
            "-preset", "medium", "-pix_fmt", "yuv420p",
            "-metadata", "comment=realismo=" + nivel]
    if tem_audio(entrada):
        ok, err = rodar(base + ["-c:a", "copy", str(saida)])
        if ok:
            return True, ""
        # alguns codecs de audio nao cabem em mp4: reencoda
        return rodar(base + ["-c:a", "aac", "-b:a", "192k", str(saida)])
    return rodar(base + ["-an", str(saida)])


def comparar_video(entrada, destino, nivel, fonte, recorte, segundos, inicio):
    info = sondar(entrada)
    if not info:
        return False, "nao consegui ler as dimensoes"
    w, h, dur = info
    if inicio is None:
        inicio = max(0.0, min(dur / 3.0, max(0.0, dur - segundos)))
    cw, ch, cx, cy = caixa_rosto(w, h, recorte)
    saida = destino / ("_comparativo_" + entrada.stem + ".mp4")
    fc = painel_quadruplo(FILTROS_VIDEO[nivel], cw, ch, cx, cy, fonte, nivel,
                          nitido_no_zoom=True)
    ok, err = rodar(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                     "-ss", "%.2f" % inicio, "-t", str(segundos), "-i", str(entrada), "-an",
                     "-filter_complex", fc, "-c:v", "libx264", "-crf", "16",
                     "-preset", "medium", "-pix_fmt", "yuv420p", str(saida)])
    return ok, (str(saida) if ok else err)


# ---------------------------------------------------------------- main

def coletar(alvo):
    p = Path(alvo)
    if not p.exists():
        erro("nao encontrei: " + str(alvo))
    if p.is_file():
        return p.parent, [p]
    arquivos = sorted(
        f for f in p.iterdir()
        if f.is_file()
        and f.suffix.lower() in (IMAGENS | VIDEOS)
        and not f.name.startswith("_comparativo_")
    )
    return p, arquivos


def main():
    ap = argparse.ArgumentParser(
        description="Deixa imagem e video de IA com cara de captura real.")
    ap.add_argument("alvo", help="arquivo ou pasta")
    ap.add_argument("--nivel", choices=["suave", "medio", "forte"], default="medio")
    ap.add_argument("--comparar", action="store_true",
                    help="gera tambem o antes/depois lado a lado")
    ap.add_argument("--so-comparar", dest="so_comparar", action="store_true",
                    help="gera so o comparativo, nao processa o lote")
    ap.add_argument("--saida", help="pasta de saida (padrao: subpasta 'realista')")
    ap.add_argument("--rosto",
                    help="recorte do zoom em fracao: x,y,w,h (padrao 0.25,0.08,0.50,0.35)")
    ap.add_argument("--segundos", type=float, default=6.0,
                    help="duracao do trecho no comparativo de video")
    ap.add_argument("--inicio", type=float, default=None,
                    help="segundo inicial do trecho comparado")
    args = ap.parse_args()

    checar_ffmpeg()
    fonte = achar_fonte()

    recorte = ROSTO_PADRAO
    if args.rosto:
        try:
            partes = [float(x) for x in args.rosto.split(",")]
            if len(partes) != 4:
                raise ValueError
            recorte = tuple(partes)
        except ValueError:
            erro("--rosto espera quatro numeros: x,y,w,h (ex: 0.25,0.08,0.50,0.35)")

    raiz, arquivos = coletar(args.alvo)
    if not arquivos:
        print("Nenhuma imagem ou video encontrado.")
        return

    destino = Path(args.saida) if args.saida else raiz / "realista"
    destino.mkdir(parents=True, exist_ok=True)

    print("nivel: " + args.nivel + " | " + str(len(arquivos)) +
          " arquivo(s) | saida: " + str(destino))
    if not fonte:
        print("  (fonte nao encontrada, os comparativos saem sem rotulo)")

    ok = falha = 0
    registro = []

    for f in arquivos:
        eh_video = f.suffix.lower() in VIDEOS

        if args.comparar or args.so_comparar:
            if eh_video:
                sucesso, res = comparar_video(f, destino, args.nivel, fonte, recorte,
                                              args.segundos, args.inicio)
            else:
                sucesso, res = comparar_imagem(f, destino, args.nivel, fonte, recorte)
            print("  " + ("ok      " if sucesso else "FALHOU  ") + "comparativo  " + f.name
                  + ("" if sucesso else "\n      " + res.splitlines()[-1]))

        if args.so_comparar:
            continue

        saida = destino / (f.stem + (".mp4" if eh_video else f.suffix.lower()))
        if saida.resolve() == f.resolve():
            saida = destino / (f.stem + "_realista" + saida.suffix)

        sucesso, err = (tratar_video if eh_video else tratar_imagem)(f, saida, args.nivel)
        if sucesso:
            ok += 1
            registro.append(f.name + " -> " + saida.name)
            print("  ok      " + f.name)
        else:
            falha += 1
            print("  FALHOU  " + f.name + "\n      " +
                  (err.splitlines()[-1] if err else ""))

    if not args.so_comparar:
        with open(destino / "_realismo.log", "a", encoding="utf-8") as fh:
            fh.write("\n[" + datetime.now().strftime("%Y-%m-%d %H:%M") +
                     "] nivel=" + args.nivel + " vinheta=sim\n")
            fh.write("  filtro imagem: " + FILTROS_IMAGEM[args.nivel] + "\n")
            fh.write("  filtro video : " + FILTROS_VIDEO[args.nivel] + "\n")
            for linha in registro:
                fh.write("  " + linha + "\n")
        print("\n" + str(ok) + " pronta(s)" +
              (", " + str(falha) + " com falha" if falha else "") +
              " em: " + str(destino))


if __name__ == "__main__":
    main()

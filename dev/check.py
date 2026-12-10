#!/usr/bin/env python3
"""Chequeo automático del sitio. Correr desde cualquier carpeta: python3 dev/check.py"""
import base64, hashlib, re, subprocess, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
read = lambda p: (root / p).read_text(encoding="utf-8")
pages = {p: read(p) for p in ("index.html", "privacidad.html")}
html, js, data, css = pages["index.html"], read("js/main.js"), read("js/data.js"), read("css/style.css")
errors = []

def check(ok, msg):
    if not ok:
        errors.append(msg)

# Sintaxis
for f in ("js/main.js", "js/data.js"):
    check(subprocess.run(["node", "--check", str(root / f)]).returncode == 0, f"Error de sintaxis en {f}")

# Seguridad
csp = read(".htaccess")
for script in re.findall(r"<script>(.*?)</script>", html, re.S):
    h = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    check(f"'sha256-{h}'" in csp, f"CSP: falta 'sha256-{h}' en .htaccess (GTM no va a cargar)")
for page, s in pages.items():
    for tag in re.findall(r"<a\b[^>]*target=\"_blank\"[^>]*>", s):
        check("noopener" in tag, f"{page}: link target=_blank sin noopener: {tag[:80]}")
    check(not re.search(r"\son\w+=\"", s), f"{page}: handler inline (la CSP lo bloquea)")
    check(not re.search(r"(src|srcset)=\"http://", s), f"{page}: recurso por http://")
check("innerHTML" not in js, "js/main.js usa innerHTML")

# Consistencia
todo = html + js + data + pages["privacidad.html"]
for n in re.findall(r"(?:phone=|wa\.me/|tel:\+)(\d+)", todo):
    check(n in ("5491159397079", "541159397079"), f"Teléfono distinto: {n}")
msgs = set(re.findall(r"api\.whatsapp\.com/send/\?phone=\d+&(?:amp;)?text=([^&\"]+)", html + js))
check(len(msgs) == 1, f"Los links de WhatsApp tienen mensajes distintos: {msgs}")
for street in ("Navarro", "Terrada"):
    nums = set(re.findall(street + r" (\d+)", todo))
    check(len(nums) == 1, f"{street}: números distintos {nums}")

# Archivos referenciados y peso
refs = set(re.findall(r"(?:src|href)=\"((?:assets|css|js)/[^\"]+|favicon\.ico|privacidad\.html)\"", html))
refs |= set(re.findall(r"\"(assets/[^\"]+)\"", data))
refs |= set(re.findall(r"url\([\"']?\.\./([^\"')]+)", css))
for r in sorted(refs):
    check((root / r.split("?")[0]).is_file(), f"No existe: {r}")
for img in (root / "assets/img").iterdir():
    check(img.stat().st_size <= 150_000, f"Imagen de más de 150 KB: {img.name}")


# Condiciones del 2x1: el mismo texto en todas las notas visibles
notas = set(re.findall(r'<p class="promo-nota">(.*?)</p>', html, re.S))
check(len(notas) == 1, f"Las notas del 2x1 (promo-nota) no coinciden o faltan: {len(notas)} textos distintos")

print("\n".join("FALLA: " + e for e in errors) or "OK: chequeo automático sin fallas")
sys.exit(1 if errors else 0)

#!/usr/bin/env python3
"""Build, render and check comic books described by a comic.json file.

Standard library only. Pillow is needed for `sheets` and `cutout`; run those as
`uv run --with pillow python3 comic.py ...`.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SIZES = {"A4": (595.28, 841.89), "Letter": (612.0, 792.0), "A5": (419.53, 595.28)}
IMG_SIZES = {"landscape": "1536x1024", "square": "1024x1024", "portrait": "1024x1536"}
FONT_FILES = {
    "Bangers": ("Bangers-Regular.ttf", "ofl/bangers/Bangers-Regular.ttf", 400),
    "Comic Neue": ("ComicNeue-Regular.ttf", "ofl/comicneue/ComicNeue-Regular.ttf", 400),
    "Comic Neue Bold": ("ComicNeue-Bold.ttf", "ofl/comicneue/ComicNeue-Bold.ttf", 700),
    "Patrick Hand": ("PatrickHand-Regular.ttf", "ofl/patrickhand/PatrickHand-Regular.ttf", 400),
}
FONT_BASE = "https://github.com/google/fonts/raw/main/"
FONT_DIR = Path.home() / ".cache" / "comic-skill" / "fonts"
TEXT_TYPES = {"caption", "bubble", "box", "label", "sfx"}
SPEAKING = {"speech", "shout", "thought", "whisper"}
TAIL_TILE_PT = 220
CAPTION_STYLES = {"yellow", "dark", "white"}
DEFAULT_THEME = {
    "paper": "#fffdf6",
    "ink": "#1c1c1f",
    "accent": "#c0262d",
    "caption": "#ffe680",
    "dark_caption_text": "#ffe680",
    "badge": "#d52b1e",
    "quiz_paper": "#fff6f5",
    "margin": 22,
    "gutter": 9,
    "min_font_pt": 7.5,
    "bubble_font_pt": 9.4,
    "caption_font_pt": 9,
}
DEFAULT_LABELS = {
    "chapter": "Chapter",
    "points": "pts",
    "true": "T",
    "false": "F",
    "key_title": "Answer key",
    "total": "Total",
    "your_points": "My points",
}
CHROME_NAMES = ["google-chrome-stable", "google-chrome", "chromium", "chromium-browser"]
YEAR_RE = re.compile(r"(?<![\d.,])(1[0-9]{3}|20[0-9]{2})(?![\d.,]*\s*(?:%|Mio|km|€|\$))")


class SpecError(Exception):
    pass


# ---------------------------------------------------------------- spec


def load_spec(path: Path, pages: bool = True) -> dict:
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SpecError(f"{path}: invalid JSON: {e}") from e
    errs = validate_spec(spec, pages)
    if errs:
        raise SpecError("comic.json has problems:\n  - " + "\n  - ".join(errs))
    return spec


def validate_spec(spec: dict, check_pages: bool = True) -> list[str]:
    errs: list[str] = []
    meta = spec.get("meta")
    if not isinstance(meta, dict) or not meta.get("title"):
        errs.append("meta.title is required")
        meta = meta or {}
    size = meta.get("page_size", "A4")
    if not (size in SIZES or (isinstance(size, list) and len(size) == 2)):
        errs.append(f"meta.page_size must be one of {sorted(SIZES)} or [w, h] in pt")
    chars = {c.get("id") for c in spec.get("characters", [])}
    images = {i.get("id") for i in spec.get("images", [])}
    ids: set[str] = set()
    for c in spec.get("characters", []):
        if not c.get("id") or not c.get("name"):
            errs.append("every character needs an id and a name")
    for im in spec.get("images", []):
        if not im.get("id") or not im.get("prompt"):
            errs.append("every image needs an id and a prompt")
        elif im["id"] in ids:
            errs.append(f"duplicate image id {im['id']}")
        ids.add(im.get("id", ""))
        if im.get("size", "landscape") not in IMG_SIZES:
            errs.append(f"image {im.get('id')}: size must be one of {sorted(IMG_SIZES)}")
        for r in im.get("refs", []):
            if r not in chars:
                errs.append(f"image {im.get('id')}: unknown character ref {r}")
    pages = spec.get("pages")
    if not isinstance(pages, list) or not pages:
        errs.append("pages must be a non-empty list")
        return errs
    if not check_pages:
        return errs
    for pi, pg in enumerate(pages, 1):
        kind = pg.get("kind", "comic")
        where = f"page {pi}"
        if kind not in {"cover", "comic", "text", "quiz"}:
            errs.append(f"{where}: kind must be cover, comic, text or quiz")
        if kind in {"cover", "comic"}:
            panels = list(iter_panels(pg))
            if not panels:
                errs.append(f"{where}: a {kind} page needs rows of panels")
            for pj, pan in enumerate(panels):
                img = pan.get("img")
                if img and img not in images:
                    errs.append(f"{where} panel {pj}: image {img} is not in images")
                prev_bubble = False
                for it in pan.get("items", []):
                    errs += validate_item(it, f"{where} panel {pj}", chars, prev_bubble)
                    if it.get("link") and not prev_bubble:
                        errs.append(
                            f"{where} panel {pj}: a linked bubble needs an earlier bubble in the same panel"
                        )
                    prev_bubble = prev_bubble or it.get("type") == "bubble"
        for it in pg.get("items", []):
            errs += validate_item(it, where, chars, False)
        if kind == "quiz":
            qs = pg.get("questions") or []
            if not qs:
                errs.append(f"{where}: a quiz page needs questions")
            for qi, q in enumerate(qs, 1):
                if not isinstance(q.get("points"), (int, float)) or q["points"] <= 0:
                    errs.append(f"{where} question {qi}: points must be a positive number")
                if q.get("answer") in (None, "", []):
                    errs.append(
                        f"{where} question {qi}: every question needs an answer for the key"
                    )
                if q.get("type", "short") not in {
                    "short",
                    "mc",
                    "truefalse",
                    "match",
                    "fill",
                    "order",
                    "table",
                }:
                    errs.append(f"{where} question {qi}: unknown type {q.get('type')}")
        if kind == "text":
            for b in pg.get("blocks", []):
                if b.get("type") == "timeline":
                    for ev in b.get("events", []):
                        if not isinstance(ev.get("year"), (int, float)) or not ev.get("label"):
                            errs.append(f"{where}: every timeline event needs a year and a label")
    return errs


def validate_item(it: dict, where: str, chars: set, prev_bubble: bool = False) -> list[str]:
    errs = []
    t = it.get("type")
    if t not in TEXT_TYPES | {"cutout"}:
        return [f"{where}: unknown item type {t}"]
    for k in ("x", "y"):
        v = it.get(k)
        if not isinstance(v, (int, float)) or not -0.05 <= v <= 1.05:
            errs.append(f"{where} {t}: {k} must be a fraction between 0 and 1")
    if t in {"caption", "bubble", "box", "label", "sfx"} and not it.get("text"):
        errs.append(f"{where} {t}: text is required")
    if t == "caption" and it.get("look", "yellow") not in CAPTION_STYLES:
        errs.append(f"{where} caption: look must be one of {sorted(CAPTION_STYLES)}")
    w = it.get("w")
    if w is not None and (not isinstance(w, (int, float)) or not 0 < w <= 1):
        errs.append(f"{where} {t}: w must be a fraction between 0 and 1")
    if t == "bubble":
        kind = it.get("kind", "speech")
        if kind not in SPEAKING:
            errs.append(f"{where} bubble: kind must be one of {sorted(SPEAKING)}")
        if not it.get("w"):
            errs.append(f"{where} bubble: w is required")
        if it.get("speaker") and it["speaker"] not in chars and it["speaker"] != "extra":
            errs.append(
                f"{where} bubble: unknown speaker {it['speaker']} (use a character id or 'extra')"
            )
        to = it.get("to")
        if to is None and not it.get("tailless") and not it.get("link"):
            errs.append(
                f"{where} bubble '{it.get('text', '')[:30]}': needs 'to' (the speaker's mouth) or 'tailless': true"
            )
        if to is not None and not (isinstance(to, list) and len(to) == 2):
            errs.append(f"{where} bubble: to must be [fx, fy]")
    if t == "cutout" and not it.get("img"):
        errs.append(f"{where} cutout: img is required")
    if it.get("anchor", "left") not in {"left", "center", "right"}:
        errs.append(f"{where} {t}: anchor must be left, center or right")
    return errs


def iter_panels(pg: dict):
    for row in pg.get("rows", []):
        yield from row.get("panels", [])


def page_dims(meta: dict) -> tuple[float, float]:
    size = meta.get("page_size", "A4")
    return SIZES[size] if isinstance(size, str) else (float(size[0]), float(size[1]))


def theme_of(spec: dict) -> dict:
    return {**DEFAULT_THEME, **spec.get("meta", {}).get("theme", {})}


def labels_of(spec: dict) -> dict:
    return {**DEFAULT_LABELS, **spec.get("meta", {}).get("labels", {})}


# ---------------------------------------------------------------- layout

HEADER_H = 44
FOOTER_H = 18


def layout_panels(pg: dict, W: float, H: float, theme: dict) -> list[tuple]:
    """Return [(panel, (x, y, w, h))] in pt for a cover or comic page."""
    m, gut = theme["margin"], theme["gutter"]
    if pg.get("kind") == "cover":
        top, bottom = m, H - m
    else:
        top = m + (HEADER_H if pg.get("header") else 0)
        bottom = H - m - FOOTER_H
    rows = pg.get("rows", [])
    avail = bottom - top - gut * (len(rows) - 1)
    total_h = sum(r.get("h", 1) for r in rows) or 1
    out, y = [], top
    for r in rows:
        rh = avail * r.get("h", 1) / total_h
        panels = r.get("panels", [])
        aw = W - 2 * m - gut * (len(panels) - 1)
        total_w = sum(p.get("w", 1) for p in panels) or 1
        x = m
        for p in panels:
            pw = aw * p.get("w", 1) / total_w
            out.append((p, (round(x, 2), round(y, 2), round(pw, 2), round(rh, 2))))
            x += pw + gut
        y += rh + gut
    return out


def number_pages(spec: dict) -> list[dict]:
    """Attach page numbers and auto chapter numbers. Returns per-page info dicts."""
    info, chapter, n = [], 0, spec["meta"].get("start_number", 1)
    for pg in spec["pages"]:
        d: dict[str, int | None] = {"number": None, "chapter": None}
        if pg.get("kind", "comic") != "cover":
            d["number"] = n
        n += 1
        hdr = pg.get("header")
        if hdr and hdr.get("chapter"):
            chapter += 1
            d["chapter"] = chapter
        info.append(d)
    return info


# ---------------------------------------------------------------- images in panels


def jpg_size(path: Path) -> tuple[int, int] | None:
    try:
        d = path.read_bytes()
    except OSError:
        return None
    i = 2
    while i < len(d) - 9 and d[:2] == b"\xff\xd8":
        if d[i] != 0xFF:
            return None
        marker, seg = d[i + 1], struct.unpack(">H", d[i + 2 : i + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", d[i + 5 : i + 9])
            return w, h
        i += 2 + seg
    return None


def image_dims(root: Path, name: str, spec: dict) -> tuple[int, int]:
    for ext, fn in ((".png", png_size), (".jpg", jpg_size)):
        dims = fn(root / "img" / f"{name}{ext}")
        if dims:
            return dims
    size = next(
        (i.get("size", "landscape") for i in spec.get("images", []) if i.get("id") == name),
        "landscape",
    )
    w, h = IMG_SIZES[size].split("x")
    return int(w), int(h)


def cover_map(rect: tuple, dims: tuple[int, int], pos: str) -> tuple[float, float, float, float]:
    """Where the whole image lands under object-fit:cover: (left, top, width, height) in pt."""
    x0, y0, pw, ph = rect
    iw, ih = dims
    sc = max(pw / iw, ph / ih)
    rw, rh = iw * sc, ih * sc
    parts = (pos or "50% 50%").split()
    fx, fy = (float(v.rstrip("%")) / 100 if v.endswith("%") else 0.5 for v in (parts + ["50%"])[:2])
    return x0 + (pw - rw) * fx, y0 + (ph - rh) * fy, rw, rh


# ---------------------------------------------------------------- html

ALLOWED = re.compile(r"&lt;(/?)(b|i|r|u|br)&gt;")


def css_val(v) -> str:
    """A spec value placed inside a style attribute: no quotes or tags."""
    return re.sub(r'[<>"]', "", str(v))


def rich(text: str) -> str:
    t = html.escape(str(text), quote=False).replace("\n", " ").replace("//", "<br>")
    t = ALLOWED.sub(lambda m: f"<{m.group(1)}{m.group(2)}>", t)
    return t.replace("<r>", '<span class="r">').replace("</r>", "</span>")


ROLE_FAMILY = {"body": "Comic Neue", "display": "Bangers", "hand": "Patrick Hand"}


def role_files(meta: dict) -> dict[str, Path]:
    """Font file per role. meta.fonts may replace any role with another TTF/OTF file."""
    files = {
        "body": FONT_DIR / "ComicNeue-Bold.ttf",
        "display": FONT_DIR / "Bangers-Regular.ttf",
        "hand": FONT_DIR / "PatrickHand-Regular.ttf",
    }
    for role, path in (meta.get("fonts") or {}).items():
        if role in files:
            files[role] = Path(path).expanduser()
    return files


def font_faces(meta: dict) -> str:
    over = meta.get("fonts") or {}
    rules = []
    for fam, (fname, _url, weight) in FONT_FILES.items():
        family = "Comic Neue" if fam.startswith("Comic Neue") else fam
        role = next(r for r, f in ROLE_FAMILY.items() if f == family)
        if role in over:
            continue
        rules.append(
            f"@font-face{{font-family:'{family}';font-weight:{weight};src:url(fonts/{fname})}}"
        )
    for role, path in over.items():
        if role in ROLE_FAMILY:
            name = f"{role}{Path(path).suffix}"
            for weight in (400, 700):
                rules.append(
                    f"@font-face{{font-family:'{ROLE_FAMILY[role]}';font-weight:{weight};src:url(fonts/{name})}}"
                )
    return "".join(rules)


def css(W: float, H: float, th: dict) -> str:
    return f"""
@page{{size:{W}pt {H}pt;margin:0}}
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:{th["paper"]}}}
body{{font-family:'Comic Neue',sans-serif;font-weight:700;color:{th["ink"]}}}
.page{{position:relative;width:{W}pt;height:{H}pt;overflow:hidden;background:{th["paper"]};break-after:page}}
.page.quiz{{background:{th["quiz_paper"]}}}
.panel{{position:absolute;border:1.5pt solid {th["ink"]};border-radius:3pt;overflow:hidden;background:#fff}}
.panel>img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.it{{position:absolute;z-index:5}}
.r{{color:{th["accent"]}}}
.cap{{background:{th["caption"]};border:1.5pt solid {th["ink"]};padding:3pt 5pt;font-size:{th["caption_font_pt"]}pt;line-height:1.2}}
.capk{{background:{th["ink"]};border:1.5pt solid {th["ink"]};padding:3pt 6pt;font-family:Bangers;font-weight:400;color:{th["dark_caption_text"]};font-size:12pt;letter-spacing:.3pt;line-height:1.15}}
.capk .r{{color:#ff6b6b}}
.box{{background:#fff;border:1.5pt solid {th["ink"]};padding:3pt 5pt;font-size:{th["caption_font_pt"]}pt;line-height:1.22}}
.bub{{background:#fff;border:1.3pt solid {th["ink"]};border-radius:13pt;padding:4pt 7pt;font-size:{th["bubble_font_pt"]}pt;line-height:1.18;text-align:center}}
.bub.shout{{font-family:Bangers;font-weight:400;font-size:12.5pt;letter-spacing:.3pt;line-height:1.12}}
.bub.thought{{font-family:'Patrick Hand';font-weight:400;font-size:11pt;line-height:1.12}}
.bub.whisper{{font-weight:400;font-style:italic}}
.sfx{{font-family:Bangers;font-weight:400;color:#ffde3b;-webkit-text-stroke:1.6pt {th["ink"]};paint-order:stroke fill;letter-spacing:1pt;white-space:nowrap}}
.lbl{{font-family:Bangers;font-weight:400;white-space:nowrap;text-align:center}}
svg.tails{{position:absolute;left:0;top:0;width:{W}pt;height:{H}pt;z-index:5;pointer-events:none;overflow:visible}}
.hdr{{position:absolute;left:{th["margin"]}pt;right:{th["margin"]}pt;top:{th["margin"] - 6}pt;height:{HEADER_H - 6}pt;display:flex;align-items:center;gap:10pt;border-bottom:2.5pt solid {th["ink"]}}}
.badge{{background:{th["badge"]};color:#fff;font-family:Bangers;font-weight:400;font-size:13pt;padding:1pt 6pt;border:2pt solid {th["ink"]};transform:rotate(-2deg);white-space:nowrap}}
.htitle{{font-family:Bangers;font-weight:400;font-size:24pt;line-height:1.3;flex:1;white-space:nowrap;overflow:hidden}}
.hperiod{{font-weight:400;font-size:9pt;white-space:nowrap}}
.pnum{{position:absolute;bottom:{th["margin"] - 10}pt;left:0;right:0;text-align:center;font-family:Bangers;font-weight:400;font-size:11pt;color:#777}}
.flow{{position:absolute;left:{th["margin"]}pt;right:{th["margin"]}pt;top:{th["margin"]}pt;bottom:{th["margin"] + FOOTER_H}pt;overflow:hidden;display:flex;flex-direction:column;gap:8pt}}
.flow.hashdr{{top:{th["margin"] + HEADER_H}pt}}
.flow h2{{font-family:Bangers;font-weight:400;font-size:20pt;margin:0;line-height:1.05}}
.flow p{{margin:0;font-weight:400;font-size:10pt;line-height:1.4}}
.cards{{display:grid;gap:7pt}}
.card{{border:1.5pt solid {th["ink"]};border-radius:5pt;padding:6pt 8pt;font-weight:400;font-size:9.5pt;line-height:1.35}}
.card b.t{{display:block;font-family:Bangers;font-weight:400;font-size:13pt;margin-bottom:2pt}}
.note{{display:flex;align-items:center;gap:8pt;border:1.5pt solid {th["ink"]};border-radius:6pt;background:#eef3fb;padding:6pt 9pt;font-weight:400;font-size:10pt;line-height:1.35}}
.note img{{width:46pt;height:46pt;object-fit:contain;flex:none}}
.figure{{border:1.5pt solid {th["ink"]};border-radius:3pt;overflow:hidden;position:relative}}
.figure img{{width:100%;height:100%;object-fit:cover;display:block}}
.tl{{position:relative;border:1.5pt solid {th["ink"]};border-radius:4pt;background:#fff;flex:none}}
.tl .axis{{position:absolute;height:3pt;background:{th["ink"]}}}
.tl .dot{{position:absolute;width:8pt;height:8pt;border-radius:50%;border:1.3pt solid {th["ink"]};margin:-4pt 0 0 -4pt}}
.tl .con{{position:absolute;width:1.1pt;margin-left:-.55pt}}
.tl .lab{{position:absolute;font-weight:700;font-size:7.5pt;line-height:1.2;text-align:center;white-space:nowrap}}
.qhead{{display:flex;align-items:center;gap:10pt}}
.qhead .stop{{width:52pt;height:52pt;border-radius:50%;background:{th["badge"]};color:#fff;font-family:Bangers;font-weight:400;font-size:15pt;display:flex;align-items:center;justify-content:center;border:2.5pt solid {th["ink"]};flex:none}}
.qhead h2{{font-size:24pt}}
.qhead .sub{{font-weight:400;font-size:9.5pt}}
.q{{position:relative;border:1.6pt solid {th["ink"]};border-radius:6pt;background:#fff;padding:7pt 9pt 7pt 14pt;font-weight:400;font-size:9.5pt;line-height:1.35}}
.q .n{{position:absolute;left:-8pt;top:-7pt;width:19pt;height:19pt;border-radius:50%;background:#2a52be;color:#fff;font-family:Bangers;font-size:12pt;display:flex;align-items:center;justify-content:center;border:1.5pt solid {th["ink"]}}}
.q .pts{{float:right;font-size:8.5pt;color:#666;margin-left:8pt}}
.q .prompt{{font-weight:700;margin-bottom:4pt}}
.q .line{{border-bottom:.8pt solid #888;height:17pt}}
.q .opts{{display:grid;grid-template-columns:1fr 1fr;gap:2pt 14pt}}
.q .cb{{display:inline-block;width:9pt;height:9pt;border:1pt solid {th["ink"]};margin-right:5pt;vertical-align:-1pt;background:#fff}}
.q table{{border-collapse:collapse;width:100%}}
.q td,.q th{{border:.8pt solid {th["ink"]};padding:3pt 5pt;text-align:left;font-weight:400}}
.q th{{font-weight:700}}
.q .dot{{display:inline-block;width:6pt;height:6pt;border:1pt solid {th["ink"]};border-radius:50%;margin:0 5pt}}
.q .blank{{display:inline-block;min-width:60pt;border-bottom:.8pt solid {th["ink"]};height:11pt}}
.score{{background:#fff8c4;border:1.6pt solid {th["ink"]};border-radius:6pt;padding:7pt 10pt;font-family:Bangers;font-weight:400;font-size:15pt}}
.grid{{position:absolute;inset:0;z-index:4;pointer-events:none}}
"""


JS = r"""
const PT=96/72, NS='http://www.w3.org/2000/svg';
const el=(n,a)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);return e;};
function boxOf(pg){const pr=pg.getBoundingClientRect();return e=>{const r=e.getBoundingClientRect();
 return [(r.left-pr.left)/PT,(r.top-pr.top)/PT,(r.right-pr.left)/PT,(r.bottom-pr.top)/PT];};}
// One SVG outline per bubble: rounded rect with the tail cut into the chosen edge,
// so the tail stroke never shows inside the bubble.
function tails(){
 const MAXL=100, SW=1.3, h=SW/2, dbg=document.body.classList.contains('debug');
 document.querySelectorAll('.page').forEach(pg=>{
  const box=boxOf(pg), W=+pg.dataset.w, H=+pg.dataset.h;
  const bubs=[...pg.querySelectorAll('.bub')];
  bubs.forEach((b,i)=>{
   const [X0,Y0,X1,Y1]=box(b);
   const x0=X0+h,y0=Y0+h,x1=X1-h,y1=Y1-h,w=x1-x0,ht=y1-y0;
   let r=Math.min(13,ht/2), tail=null;
   const thought=b.classList.contains('thought');
   if(b.dataset.t){
    let [tx,ty]=b.dataset.t.split(',').map(Number);
    const cx=(x0+x1)/2,cy=(y0+y1)/2,dx=tx-cx,dy=ty-cy;
    let Wd=Math.min(8,w/4),edge,bx,by;
    const sx=Math.abs(w/2/(dx||1e-9)), sy=Math.abs(ht/2/(dy||1e-9));
    if(sy>sx && ht-12>=6){
     edge=dx>0?'r':'l'; Wd=Math.min(Wd,(ht-12)/2); r=Math.min(r,(ht-2*Wd)/2);
     bx=dx>0?x1:x0; by=Math.max(y0+r+Wd,Math.min(y1-r-Wd,cy+dy*sx));
    } else {
     edge=dy>0?'b':'t'; by=dy>0?y1:y0;
     bx=Math.max(x0+r+Wd,Math.min(x1-r-Wd,cx+dx*sy));
    }
    const nx=edge=='r'?1:edge=='l'?-1:0, ny=edge=='b'?1:edge=='t'?-1:0;
    const L=Math.hypot(tx-bx,ty-by);
    b.dataset.base=bx.toFixed(2)+','+by.toFixed(2);
    if((tx-bx)*nx+(ty-by)*ny<4){b.dataset.tail='inside';}
    else{
     let l=L;
     if(l>MAXL){b.dataset.tail='capped:'+Math.round(l);l=MAXL;} else b.dataset.tail=String(Math.round(l));
     const ux=(tx-bx)/L,uy=(ty-by)/L; tx=bx+ux*l; ty=by+uy*l;
     b.dataset.tip=tx.toFixed(2)+','+ty.toFixed(2);
     tail={edge,bx,by,W:Wd,tx,ty,ux,uy,l};
    }
   }
   const T=(p1,p2)=>{const {tx,ty,ux,uy,l}=tail,bend=l*0.12,px=-uy,py=ux;
    const q1=[(p1[0]+tx)/2+px*bend,(p1[1]+ty)/2+py*bend],q2=[(p2[0]+tx)/2+px*bend,(p2[1]+ty)/2+py*bend];
    return ` L${p1} Q${q1} ${tx},${ty} Q${q2} ${p2}`;};
   const has=e=>tail&&!thought&&tail.edge==e;
   let d=`M${x0+r},${y0}`;
   if(has('t'))d+=T([tail.bx-tail.W,y0],[tail.bx+tail.W,y0]);
   d+=` L${x1-r},${y0} A${r},${r} 0 0 1 ${x1},${y0+r}`;
   if(has('r'))d+=T([x1,tail.by-tail.W],[x1,tail.by+tail.W]);
   d+=` L${x1},${y1-r} A${r},${r} 0 0 1 ${x1-r},${y1}`;
   if(has('b'))d+=T([tail.bx+tail.W,y1],[tail.bx-tail.W,y1]);
   d+=` L${x0+r},${y1} A${r},${r} 0 0 1 ${x0},${y1-r}`;
   if(has('l'))d+=T([x0,tail.by+tail.W],[x0,tail.by-tail.W]);
   d+=` L${x0},${y0+r} A${r},${r} 0 0 1 ${x0+r},${y0} Z`;
   const svg=el('svg',{class:'tails',viewBox:`0 0 ${W} ${H}`});
   const attrs={d,fill:'#fff',stroke:getComputedStyle(b).borderTopColor,'stroke-width':SW,'stroke-linejoin':'round'};
   if(b.classList.contains('whisper'))attrs['stroke-dasharray']='3 2';
   svg.appendChild(el('path',attrs));
   if(tail&&thought){[[.3,4],[.62,3],[.9,2]].forEach(([f,rr])=>svg.appendChild(el('circle',{
     cx:tail.bx+(tail.tx-tail.bx)*f,cy:tail.by+(tail.ty-tail.by)*f,r:rr,fill:'#fff',stroke:attrs.stroke,'stroke-width':SW})));}
   if(b.dataset.link&&i>0){
    const [a0,a1,a2,a3]=box(bubs[i-1]), cw=4.5;
    const ox=Math.min(a2,X1)-Math.max(a0,X0), oy=Math.min(a3,Y1)-Math.max(a1,Y0);
    if(ox>=28||(ox>=oy&&ox>0)){ // stacked: vertical connector
     const up=a3<=Y0, top=up?a3:Y1, bot=up?Y0:a1, x=(Math.max(a0,X0)+Math.min(a2,X1))/2;
     svg.appendChild(el('rect',{x:x-cw,y:top-2.5,width:2*cw,height:bot-top+5,fill:'#fff'}));
     [x-cw,x+cw].forEach(lx=>svg.appendChild(el('line',{x1:lx,x2:lx,y1:top-h,y2:bot+h,stroke:attrs.stroke,'stroke-width':SW})));
    } else if(oy>0){ // side by side: horizontal connector
     const lf=a2<=X0, l=lf?a2:X1, rr=lf?X0:a0, y=(Math.max(a1,Y0)+Math.min(a3,Y1))/2;
     svg.appendChild(el('rect',{x:l-2.5,y:y-cw,width:rr-l+5,height:2*cw,fill:'#fff'}));
     [y-cw,y+cw].forEach(ly=>svg.appendChild(el('line',{x1:l-h,x2:rr+h,y1:ly,y2:ly,stroke:attrs.stroke,'stroke-width':SW})));
    } else b.dataset.linkbad='1';
   }
   if(dbg&&b.dataset.t){const [ox,oy]=b.dataset.t.split(',').map(Number);svg.appendChild(el('circle',{cx:ox,cy:oy,r:2.5,fill:'#f0f'}));}
   b.style.background='transparent'; b.style.borderColor='transparent';
   b.parentNode.insertBefore(svg,b);
  });
 });
}
// Timeline: labels alternate above and below the axis and climb levels until
// neither their box nor their connector touches anything already placed.
function timelines(){
 document.querySelectorAll('.tl').forEach(tl=>{
  const ev=JSON.parse(tl.dataset.events), Wt=tl.clientWidth/PT, Ht=tl.clientHeight/PT;
  const pad=16, ax=Ht/2, lv=13, gap=10;
  const ys=ev.map(e=>e.year), y0=Math.min(...ys), y1=Math.max(...ys);
  const X=y=>pad+((y-y0)/((y1-y0)||1))*(Wt-2*pad);
  const axis=document.createElement('div'); axis.className='axis';
  Object.assign(axis.style,{left:pad-6+'pt',width:(Wt-2*pad+12)+'pt',top:(ax-1.5)+'pt'}); tl.appendChild(axis);
  const placed=[], cons=[]; let bad=0;
  const hit=(a,b)=>a[0]<b[2]+7&&b[0]<a[2]+7&&a[1]<b[3]+2&&b[1]<a[3]+2;
  ev.forEach((e,i)=>{
   const x=X(e.year), col=e.color||'#1c1c1f';
   const lab=document.createElement('div'); lab.className='lab'; lab.style.color=col;
   lab.innerHTML=e.html; tl.appendChild(lab);
   const lw=lab.offsetWidth/PT, lh=lab.offsetHeight/PT;
   let lx=Math.max(2,Math.min(Wt-2-lw,x-lw/2)), ok=null;
   for(let k=0;k<12&&!ok;k++){
    for(const side of (i%2?[1,-1]:[-1,1])){
     const off=gap+k*lv, top=side<0?ax-off-lh:ax+off;
     if(top<2||top+lh>Ht-2)continue;
     const r=[lx,top,lx+lw,top+lh];
     const c=side<0?[x,top+lh,x,ax]:[x,ax,x,top];
     if(placed.some(p=>hit(p,r)))continue;
     if(cons.some(q=>q[0]>r[0]-3&&q[0]<r[2]+3&&Math.min(q[1],q[3])<r[3]&&Math.max(q[1],q[3])>r[1]))continue;
     if(placed.some(p=>x>p[0]-2&&x<p[2]+2&&Math.min(c[1],c[3])<p[3]&&Math.max(c[1],c[3])>p[1]))continue;
     ok={r,c};break;
    }
   }
   if(!ok){bad++;ok={r:[lx,2,lx+lw,2+lh],c:[x,2+lh,x,ax]};tl.dataset.overflow='1';}
   placed.push(ok.r); cons.push(ok.c);
   Object.assign(lab.style,{left:ok.r[0]+'pt',top:ok.r[1]+'pt'});
   const con=document.createElement('div'); con.className='con';
   Object.assign(con.style,{left:x+'pt',top:Math.min(ok.c[1],ok.c[3])+'pt',height:Math.abs(ok.c[3]-ok.c[1])+'pt',background:col});
   tl.appendChild(con);
   const dot=document.createElement('div'); dot.className='dot';
   Object.assign(dot.style,{left:x+'pt',top:ax+'pt',background:col}); tl.appendChild(dot);
  });
  tl.dataset.unplaced=String(bad);
 });
}
function measure(){
 const out={fonts:{},pages:[]};
 for(const f of FONTS)out.fonts[f]=document.fonts.check(`12pt "${f}"`);
 document.querySelectorAll('.page').forEach((pg,pi)=>{
  const box=boxOf(pg), rd=v=>Math.round(v*100)/100, R=e=>box(e).map(rd);
  const flow=pg.querySelector('.flow');
  const P={id:pg.id,index:pi,w:+pg.dataset.w,h:+pg.dataset.h,kind:pg.dataset.kind,items:[],panels:[],
   overflow:!!flow&&flow.scrollHeight>flow.clientHeight+1, timelines:[]};
  pg.querySelectorAll('.panel').forEach(p=>P.panels.push({id:p.dataset.pid,rect:R(p),img:p.dataset.img||null,vis:+p.dataset.vis||1,
   ok:[...p.querySelectorAll('img')].every(i=>i.complete&&i.naturalWidth>0)}));
  pg.querySelectorAll('.tl').forEach(t=>P.timelines.push({unplaced:+t.dataset.unplaced||0}));
  pg.querySelectorAll('[data-type]').forEach(e=>{
   let mf=99; [e,...e.querySelectorAll('*')].forEach(n=>{if([...n.childNodes].some(c=>c.nodeType==3&&c.textContent.trim()))
     mf=Math.min(mf,parseFloat(getComputedStyle(n).fontSize)*0.75);});
   const o={id:e.dataset.id,type:e.dataset.type,rect:R(e),panel:e.dataset.pid||null,
    text:(e.innerText||'').replace(/\s+/g,' ').trim(),minfont:mf==99?null:rd(mf),
    overflow:e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1};
   if(e.dataset.type=='bubble'){Object.assign(o,{kind:e.dataset.kind,speaker:e.dataset.speaker||null,
    target:e.dataset.t?e.dataset.t.split(',').map(Number):null,tail:e.dataset.tail||null,
    base:e.dataset.base?e.dataset.base.split(',').map(Number):null,tip:e.dataset.tip?e.dataset.tip.split(',').map(Number):null,
    link:!!e.dataset.link,linkbad:!!e.dataset.linkbad,tailless:!!e.dataset.tailless});}
   if(e.tagName=='IMG')o.ok=e.complete&&e.naturalWidth>0;
   P.items.push(o);
  });
  out.pages.push(P);
 });
 document.getElementById('geom').textContent=JSON.stringify(out);
 document.body.dataset.ready='1';
}
Promise.all(FONTS.map(f=>document.fonts.load(`12pt "${f}"`))).catch(()=>{}).then(()=>document.fonts.ready).then(()=>{timelines();tails();measure();});
"""


class Builder:
    def __init__(self, spec: dict, root: Path, debug: bool = False):
        self.spec, self.root, self.debug = spec, root, debug
        self.meta = spec["meta"]
        self.W, self.H = page_dims(self.meta)
        self.th = theme_of(spec)
        self.lab = labels_of(spec)
        self.chars = {c["id"]: c for c in spec.get("characters", [])}

    def img_src(self, name: str, cutout: bool = False) -> str:
        d = self.root / "img"
        exts = [".png"] if cutout else [".jpg", ".png"]
        for ext in exts:
            if (d / f"{name}{ext}").exists():
                return f"../img/{name}{ext}"
        return f"../img/{name}{exts[0]}"

    def item(
        self, it: dict, rect: tuple, iid: str, pid: str | None, imap: tuple | None = None
    ) -> str:
        x0, y0, pw, ph = rect
        x, y = x0 + it["x"] * pw, y0 + it["y"] * ph
        style = f"left:{x:.2f}pt;top:{y:.2f}pt;"
        if it.get("w"):
            style += f"width:{it['w'] * pw:.2f}pt;"
        if it.get("size") and it["type"] in {"caption", "box", "bubble"}:
            style += f"font-size:{it['size']}pt;"
        if it.get("color"):
            style += f"color:{css_val(it['color'])};"
        shift = {"left": "", "center": "translateX(-50%) ", "right": "translateX(-100%) "}[
            it.get("anchor", "left")
        ]
        if shift and it["type"] not in {"label", "sfx"}:
            style += f"transform:{shift.strip()};"
        style += css_val(it.get("style", ""))
        data = f' data-id="{iid}"' + (f' data-pid="{pid}"' if pid else "")
        t = it["type"]
        if t == "cutout":
            h = f"height:{it['h'] * ph:.2f}pt;" if it.get("h") else ""
            flip = "transform:scaleX(-1);" if it.get("flip") else ""
            return (
                f'<img class="it" data-type="cutout"{data} src="{self.img_src(it["img"], True)}" '
                f'style="{style}{h}object-fit:contain;{flip}">'
            )
        text = rich(it["text"])
        if t == "caption":
            cls = {"yellow": "cap", "dark": "capk", "white": "box"}[it.get("look", "yellow")]
            extra = f' data-date="{html.escape(str(it["date"]))}"' if it.get("date") else ""
            extra += ' data-flashback="1"' if it.get("flashback") else ""
            return f'<div class="it {cls}" data-type="caption"{data}{extra} style="{style}">{text}</div>'
        if t == "box":
            return f'<div class="it box" data-type="box"{data} style="{style}">{text}</div>'
        if t == "bubble":
            kind = it.get("kind", "speech")
            attrs = f' data-kind="{kind}"'
            if it.get("speaker"):
                attrs += f' data-speaker="{it["speaker"]}"'
            if it.get("to") is not None:
                ox, oy, ow, oh = imap or rect
                tx, ty = ox + it["to"][0] * ow, oy + it["to"][1] * oh
                attrs += f' data-t="{tx:.2f},{ty:.2f}"'
            if it.get("tailless"):
                attrs += ' data-tailless="1"'
            if it.get("link"):
                attrs += ' data-link="1"'
            return f'<div class="it bub {kind}" data-type="bubble"{data}{attrs} style="{style}">{text}</div>'
        if t == "sfx":
            style += (
                f"font-size:{it.get('size', 30)}pt;transform:{shift}rotate({it.get('rot', -8)}deg);"
            )
            return f'<div class="it sfx" data-type="sfx"{data} style="{style}">{text}</div>'
        style += f"font-size:{it.get('size', 10)}pt;transform:{shift}rotate({it.get('rot', 0)}deg);"
        return f'<div class="it lbl" data-type="label"{data} style="{style}">{text}</div>'

    def grid(self, rect: tuple, imap: tuple | None) -> str:
        """Blue lines: image fractions, for 'to'. Orange ticks on the panel edge: panel fractions, for x/y/w.

        Lines sit under the lettering; labels sit above it with a white halo so captions never hide them.
        """
        x0, y0, pw, ph = rect
        lines, labels = [], []
        halo = 'stroke="#fff" stroke-width="2" paint-order="stroke" font-family="sans-serif" font-weight="700"'
        for k in range(1, 10):
            f = k / 10
            if imap:
                ox, oy, ow, oh = imap
                gx, gy = ox + f * ow, oy + f * oh
                if x0 < gx < x0 + pw:
                    lines.append(
                        f'<line x1="{gx}" y1="{y0}" x2="{gx}" y2="{y0 + ph}" stroke="#00b4ff" stroke-width=".6"/>'
                    )
                    for ty in (y0 + 0.35 * ph, y0 + 0.75 * ph):
                        labels.append(
                            f'<text x="{gx + 1.5}" y="{ty}" font-size="8" fill="#0050e0" {halo}>.{k}</text>'
                        )
                if y0 < gy < y0 + ph:
                    lines.append(
                        f'<line x1="{x0}" y1="{gy}" x2="{x0 + pw}" y2="{gy}" stroke="#00b4ff" stroke-width=".6"/>'
                    )
                    for tx in (x0 + 0.35 * pw, x0 + 0.75 * pw):
                        labels.append(
                            f'<text x="{tx}" y="{gy - 1.5}" font-size="8" fill="#0050e0" {halo}>.{k}</text>'
                        )
            px, py = x0 + f * pw, y0 + f * ph
            lines.append(
                f'<line x1="{px}" y1="{y0}" x2="{px}" y2="{y0 + 6}" stroke="#ff7a00" stroke-width="1.2"/>'
            )
            lines.append(
                f'<line x1="{x0}" y1="{py}" x2="{x0 + 6}" y2="{py}" stroke="#ff7a00" stroke-width="1.2"/>'
            )
            labels.append(
                f'<text x="{px + 1}" y="{y0 + 8}" font-size="7" fill="#e06000" {halo}>{k}</text>'
            )
            labels.append(
                f'<text x="{x0 + 7}" y="{py + 3}" font-size="7" fill="#e06000" {halo}>{k}</text>'
            )
        svg = f'<svg class="grid" viewBox="0 0 {self.W} {self.H}" style="width:{self.W}pt;height:{self.H}pt{{z}}">'
        return (
            svg.replace("{z}", "")
            + "".join(lines)
            + "</svg>"
            + svg.replace("{z}", ";z-index:7")
            + "".join(labels)
            + "</svg>"
        )

    def header(self, pg: dict, info: dict) -> str:
        hdr = pg.get("header")
        if not hdr:
            return ""
        badge = hdr.get("badge") or (
            f"{self.lab['chapter']} {info['chapter']}" if info["chapter"] else ""
        )
        b = f'<div class="badge">{rich(badge)}</div>' if badge else ""
        period = f'<div class="hperiod">{rich(hdr["period"])}</div>' if hdr.get("period") else ""
        return f'<div class="hdr" data-type="label" data-id="{pg["_id"]}/hdr">{b}<div class="htitle">{rich(hdr.get("title", ""))}</div>{period}</div>'

    def page(self, pi: int, pg: dict, info: dict) -> str:
        kind = pg.get("kind", "comic")
        pg["_id"] = f"p{pi + 1}"
        parts = []
        if kind in {"cover", "comic"}:
            parts.append(self.header(pg, info))
            for pj, (pan, rect) in enumerate(layout_panels(pg, self.W, self.H, self.th)):
                pid = f"{pg['_id']}/{pj}"
                x, y, w, h = rect
                img = (
                    f'<img src="{self.img_src(pan["img"])}" style="object-position:{css_val(pan.get("pos", "50% 50%"))}">'
                    if pan.get("img")
                    else ""
                )
                bg = css_val(pan.get("bg", "#fff"))
                imap, vis = None, 1.0
                if pan.get("img"):
                    imap = cover_map(
                        rect,
                        image_dims(self.root, pan["img"], self.spec),
                        pan.get("pos", "50% 50%"),
                    )
                    vis = round(min(w / imap[2], h / imap[3]), 3)
                parts.append(
                    f'<div class="panel" data-pid="{pid}" data-img="{pan.get("img", "")}" data-vis="{vis}" '
                    f'style="left:{x}pt;top:{y}pt;width:{w}pt;height:{h}pt;background:{bg}">{img}</div>'
                )
                for k, it in enumerate(pan.get("items", [])):
                    parts.append(self.item(it, rect, f"{pid}/{k}", pid, imap))
                if self.debug:
                    parts.append(self.grid(rect, imap))
        elif kind == "text":
            parts.append(self.header(pg, info))
            parts.append(
                f'<div class="flow{" hashdr" if pg.get("header") else ""}">'
                + "".join(self.block(b, pg, k) for k, b in enumerate(pg.get("blocks", [])))
                + "</div>"
            )
        elif kind == "quiz":
            parts.append(self.quiz(pg))
        for k, it in enumerate(pg.get("items", [])):
            parts.append(self.item(it, (0, 0, self.W, self.H), f"{pg['_id']}/x{k}", None))
        if info["number"] is not None and self.meta.get("page_numbers", True):
            parts.append(f'<div class="pnum">{info["number"]}</div>')
        return (
            f'<section class="page {kind}" id="{pg["_id"]}" data-kind="{kind}" data-w="{self.W}" data-h="{self.H}">'
            + "".join(parts)
            + "</section>"
        )

    def block(self, b: dict, pg: dict, k: int) -> str:
        t = b.get("type")
        bid = f"{pg['_id']}/b{k}"
        if t == "heading":
            return f'<h2 data-type="label" data-id="{bid}">{rich(b["text"])}</h2>'
        if t == "paragraph":
            return f'<p data-type="box" data-id="{bid}">{rich(b["text"])}</p>'
        if t == "cards":
            cols = b.get("columns", 3)
            cards = "".join(
                f'<div class="card" style="background:{c.get("color", "#fff")}"><b class="t">{rich(c.get("title", ""))}</b>{rich(c.get("text", ""))}</div>'
                for c in b.get("cards", [])
            )
            return (
                f'<div class="cards" style="grid-template-columns:repeat({cols},1fr)">{cards}</div>'
            )
        if t == "note":
            img = f'<img src="{self.img_src(b["img"], True)}">' if b.get("img") else ""
            return f'<div class="note" data-type="box" data-id="{bid}">{img}<div>{rich(b["text"])}</div></div>'
        if t == "figure":
            return (
                f'<div class="figure" style="height:{b.get("height", 200)}pt"><img src="{self.img_src(b["img"])}" '
                f'style="object-position:{css_val(b.get("pos", "50% 50%"))}"></div>'
            )
        if t == "timeline":
            evs = sorted(b.get("events", []), key=lambda e: e["year"])
            data = [
                {"year": e["year"], "html": rich(e["label"]), "color": e.get("color")} for e in evs
            ]
            title = f"<h2>{rich(b['title'])}</h2>" if b.get("title") else ""
            return (
                f"{title}<div class=\"tl\" data-events='{html.escape(json.dumps(data), quote=True)}' "
                f'style="height:{b.get("height", 190)}pt"></div>'
            )
        if t == "list":
            lis = "".join(f"<li>{rich(x)}</li>" for x in b.get("items", []))
            return f'<ul data-type="box" data-id="{bid}" style="margin:0;font-weight:400;font-size:10pt;line-height:1.4">{lis}</ul>'
        if t == "score":
            return f'<div class="score">{self.score_line()}</div>'
        raise SpecError(f"unknown block type {t}")

    def quizzes(self) -> list[dict]:
        return [p for p in self.spec["pages"] if p.get("kind") == "quiz"]

    def score_line(self) -> str:
        bits = [
            f"{rich(q.get('short', q.get('title', 'Quiz')))} ___ / {quiz_total(q):g}"
            for q in self.quizzes()
            if not q.get("no_score")
        ]
        return f"{rich(self.lab['your_points'])}: " + " · ".join(bits)

    def quiz(self, pg: dict) -> str:
        pts = self.lab["points"]
        icon = rich(pg.get("icon", "STOP"))
        head = (
            f'<div class="qhead"><div class="stop">{icon}</div><div><h2>{rich(pg.get("title", "Quiz"))}</h2>'
            f'<div class="sub">{rich(pg.get("intro", ""))} ({quiz_total(pg):g} {pts})</div></div></div>'
        )
        qs = []
        for n, q in enumerate(pg["questions"], 1):
            qs.append(
                f'<div class="q" data-type="box" data-id="{pg["_id"]}/q{n}"><div class="n">{n}</div>'
                f'<span class="pts">{q["points"]:g} {pts}</span><div class="prompt">{rich(q["prompt"])}</div>'
                f"{self.question_body(q)}</div>"
            )
        score = f'<div class="score">{self.score_line()}</div>' if pg.get("score_summary") else ""
        return f'<div class="flow">{head}{"".join(qs)}{score}</div>'

    def question_body(self, q: dict) -> str:
        t = q.get("type", "short")
        if t == "short":
            return '<div class="line"></div>' * q.get("lines", 2)
        if t == "mc":
            return (
                '<div class="opts">'
                + "".join(f'<div><span class="cb"></span>{rich(o)}</div>' for o in q["options"])
                + "</div>"
            )
        if t == "order":
            return (
                '<div class="opts">'
                + "".join(f'<div><span class="cb"></span>{rich(o)}</div>' for o in q["items"])
                + "</div>"
            )
        if t == "truefalse":
            rows = "".join(
                f'<tr><td>{rich(s)}</td><td style="width:22pt;text-align:center"><span class="cb"></span></td>'
                f'<td style="width:22pt;text-align:center"><span class="cb"></span></td></tr>'
                for s in q["statements"]
            )
            return (
                f'<table><tr><th></th><th style="text-align:center">{self.lab["true"]}</th>'
                f'<th style="text-align:center">{self.lab["false"]}</th></tr>{rows}</table>'
            )
        if t == "match":
            rows = "".join(
                f"<tr><td>{rich(a)}</td><td style='width:44pt;text-align:center;white-space:nowrap'><span class=dot></span><span class=dot></span></td><td>{rich(b)}</td></tr>"
                for a, b in zip(q["left"], q["right"], strict=True)
            )
            return f"<table>{rows}</table>"
        if t == "fill":
            return f"<div style='line-height:2'>{rich(q['text']).replace('___', '<span class=blank></span>')}</div>"
        if t == "table":
            head = "".join(f"<th>{rich(h)}</th>" for h in q["headers"])
            body = "".join(
                "<tr>"
                + "".join(f"<td>{rich(c) if c else '<span class=blank></span>'}</td>" for c in row)
                + "</tr>"
                for row in q["rows"]
            )
            return f"<table><tr>{head}</tr>{body}</table>"
        return ""

    def html(self) -> str:
        info = number_pages(self.spec)
        pages = "".join(self.page(i, p, info[i]) for i, p in enumerate(self.spec["pages"]))
        fonts = json.dumps(["Comic Neue", "Bangers", "Patrick Hand"])
        return (
            f"<!doctype html><html lang='{self.meta.get('language', 'en')}'><head><meta charset='utf-8'>"
            f"<title>{html.escape(self.meta['title'])}</title><style>{font_faces(self.meta)}{css(self.W, self.H, self.th)}</style></head>"
            f"<body{' class=debug' if self.debug else ''}>{pages}<pre id='geom' style='display:none'></pre>"
            f"<script>const FONTS={fonts};{JS}</script></body></html>"
        )

    def key_html(self) -> str:
        quizzes = self.quizzes()
        if not quizzes:
            return ""
        pts, th = self.lab["points"], self.th
        total = sum(quiz_total(q) for q in quizzes)
        secs = []
        for q in quizzes:
            rows = "".join(
                f"<tr><td class='n'>{n} ({x['points']:g} {pts})</td><td><div class='qp'>{rich(x['prompt'])}</div>"
                f"{format_answer(x, self.lab)}</td></tr>"
                for n, x in enumerate(q["questions"], 1)
            )
            secs.append(
                f"<h2>{rich(q.get('title', 'Quiz'))} ({quiz_total(q):g} {pts})</h2><table>{rows}</table>"
            )
        notes = "".join(f"<li>{rich(n)}</li>" for n in self.meta.get("key_notes", []))
        notes = f"<div class='notes'><ul>{notes}</ul></div>" if notes else ""
        return (
            f"<!doctype html><html lang='{self.meta.get('language', 'en')}'><head><meta charset='utf-8'>"
            f"<title>{html.escape(self.meta['title'])} – {html.escape(self.lab['key_title'])}</title><style>{font_faces(self.meta)}"
            f"@page{{size:{self.W}pt {self.H}pt;margin:40pt 44pt}}body{{font-family:'Comic Neue',sans-serif;color:{th['ink']};font-weight:400;font-size:9.5pt}}"
            f"h1{{font-family:Bangers;font-weight:400;font-size:28pt;margin:0}}h2{{font-family:Bangers;font-weight:400;font-size:16pt;background:{th['ink']};color:{th['dark_caption_text']};padding:4pt 9pt;margin:16pt 0 6pt}}"
            f"table{{border-collapse:collapse;width:100%}}td{{border:.8pt solid #bbb;padding:5pt 7pt;vertical-align:top;line-height:1.4}}tr{{break-inside:avoid}}"
            f"td.n{{width:62pt;font-weight:700;white-space:nowrap}}.qp{{font-size:8.5pt;color:#555;margin-bottom:2pt}}.r{{color:{th['accent']}}}.notes{{background:#fff8c4;border:1.5pt solid {th['ink']};border-radius:5pt;padding:4pt 10pt;margin-top:8pt}}"
            f"</style></head><body><h1>{rich(self.meta['title'])}: {rich(self.lab['key_title'])}</h1>"
            f"<div>{rich(self.lab['total'])}: {total:g} {pts}</div>{notes}{''.join(secs)}</body></html>"
        )


def quiz_total(q: dict) -> float:
    return sum(x["points"] for x in q.get("questions", []))


def format_answer(q: dict, lab: dict | None = None) -> str:
    lab = lab or DEFAULT_LABELS
    a = q["answer"]
    if q.get("type") == "truefalse" and isinstance(a, list):
        return "<br>".join(
            f"{rich(st)} &nbsp;<b>{rich(lab['true'] if v else lab['false'])}</b>"
            for st, v in zip(q.get("statements", []), a, strict=False)
        )
    if isinstance(a, list):
        return " · ".join(rich(x) for x in a)
    return rich(a)


# ---------------------------------------------------------------- tools


def find_chrome() -> str | None:
    for n in CHROME_NAMES:
        p = shutil.which(n)
        if p:
            return p
    return None


def chrome(args: list[str], timeout: int = 180) -> subprocess.CompletedProcess:
    exe = find_chrome()
    if not exe:
        raise SystemExit(
            "error: Chrome or Chromium not found (tried " + ", ".join(CHROME_NAMES) + ")"
        )
    base = [
        exe,
        "--headless=new",
        "--disable-gpu",
        "--allow-file-access-from-files",
        "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget=20000",
    ]
    if os.environ.get("COMIC_CHROME_NO_SANDBOX") == "1":
        base.append("--no-sandbox")  # only for containers that run as root
    return subprocess.run(base + args, capture_output=True, text=True, timeout=timeout)


def ensure_fonts(build_dir: Path, meta: dict | None = None) -> None:
    meta = meta or {}
    missing = [f for f, *_ in FONT_FILES.values() if not (FONT_DIR / f).exists()]
    missing += [str(p) for p in role_files(meta).values() if not p.exists()]
    if missing:
        raise SystemExit(
            f"error: fonts missing: {', '.join(sorted(set(missing)))}. Run `comic.py fonts` first, or fix meta.fonts. "
            "A fallback font changes every text measurement, so the build stops."
        )
    dst = build_dir / "fonts"
    dst.mkdir(parents=True, exist_ok=True)
    for f, *_ in FONT_FILES.values():
        if not (dst / f).exists():
            shutil.copy2(FONT_DIR / f, dst / f)
    for role, path in (meta.get("fonts") or {}).items():
        if role in ROLE_FAMILY:
            shutil.copy2(Path(path).expanduser(), dst / f"{role}{Path(path).suffix}")


def project(args) -> tuple[Path, dict]:
    root = Path(args.dir).resolve()
    spec_path = root / "comic.json"
    if not spec_path.exists():
        raise SystemExit(f"error: {spec_path} not found")
    try:
        return root, load_spec(spec_path, pages=getattr(args, "cmd", "") != "gen")
    except SpecError as e:
        raise SystemExit(f"error: {e}") from e


def select_pages(spec: dict, pages: str | None) -> dict:
    if not pages:
        return spec
    keep = set()
    for part in pages.split(","):
        a, _, b = part.partition("-")
        keep.update(range(int(a), int(b or a) + 1))
    out = dict(spec)
    out["pages"] = [p for i, p in enumerate(spec["pages"], 1) if i in keep]
    return out


def cmd_build(args) -> int:
    root, spec = project(args)
    build = root / "build"
    build.mkdir(exist_ok=True)
    ensure_fonts(build, spec["meta"])
    b = Builder(select_pages(spec, args.pages), root, debug=args.debug)
    name = (
        ("debug" if args.debug else "comic")
        if not args.pages
        else ("partial-debug" if args.debug else "partial")
    )
    name += ".html"
    (build / name).write_text(b.html(), encoding="utf-8")
    print(f"wrote {build / name}")
    if not args.debug and not args.pages:
        k = Builder(spec, root).key_html()
        if k:
            (build / "key.html").write_text(k, encoding="utf-8")
            print(f"wrote {build / 'key.html'}")
    return 0


def print_pdf(html_path: Path, pdf_path: Path) -> None:
    r = chrome(["--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", html_path.as_uri()])
    if not pdf_path.exists() or pdf_path.stat().st_size == 0:
        raise SystemExit(f"error: Chrome did not write {pdf_path}\n{r.stderr[-2000:]}")


def cmd_render(args) -> int:
    root, _ = project(args)
    cmd_build(args)
    build = root / "build"
    stem = (
        ("debug" if args.debug else "comic")
        if not args.pages
        else ("partial-debug" if args.debug else "partial")
    )
    print_pdf(build / f"{stem}.html", build / f"{stem}.pdf")
    print(f"wrote {build / f'{stem}.pdf'}")
    if not args.debug and not args.pages and (build / "key.html").exists():
        print_pdf(build / "key.html", build / "key.pdf")
        print(f"wrote {build / 'key.pdf'}")
    return 0


def dump_geometry(html_path: Path) -> dict:
    r = chrome(["--dump-dom", html_path.as_uri()])
    m = re.search(r"<pre id=\"geom\"[^>]*>(.*?)</pre>", r.stdout, re.DOTALL)
    if not m or not m.group(1).strip():
        raise SystemExit(
            "error: could not read layout geometry from Chrome (page script did not finish)"
        )
    return json.loads(html.unescape(m.group(1)))


# ---------------------------------------------------------------- checks


def rect_overlap(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def seg_hits_rect(p, q, r, shrink: float = 1.0) -> bool:
    x0, y0, x1, y1 = r[0] + shrink, r[1] + shrink, r[2] - shrink, r[3] - shrink
    if x0 >= x1 or y0 >= y1:
        return False
    steps = 40
    for i in range(steps + 1):
        t = i / steps
        x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
        if x0 < x < x1 and y0 < y < y1:
            return True
    return False


def inside(r, outer, tol: float = 1.0) -> bool:
    return (
        r[0] >= outer[0] - tol
        and r[1] >= outer[1] - tol
        and r[2] <= outer[2] + tol
        and r[3] <= outer[3] + tol
    )


def to_box(rect) -> list[float]:
    x, y, w, h = rect
    return [x, y, x + w, y + h]


def analyze(geom: dict, spec: dict) -> list[dict]:
    """Turn measured geometry into findings. Pure function, so tests can feed it fixtures."""
    th = theme_of(spec)
    F: list[dict] = []

    def add(sev, page, iid, msg):
        F.append({"severity": sev, "page": page, "id": iid, "message": msg})

    for fam, ok in geom.get("fonts", {}).items():
        if not ok:
            add(
                "error",
                None,
                None,
                f"font {fam} did not load; every measurement is wrong until it does",
            )
    for P in geom["pages"]:
        pno = P["index"] + 1
        W, H = P["w"], P["h"]
        panels = {p["id"]: p for p in P["panels"]}
        for p in P["panels"]:
            if p["img"] and not p["ok"]:
                add("error", pno, p["id"], f"image {p['img']} is missing or did not load")
            if p["img"] and p.get("vis", 1) < 0.6:
                add(
                    "warning",
                    pno,
                    p["id"],
                    f"panel shows only {round(p['vis'] * 100)}% of image {p['img']}; pick an image size that matches the panel shape or change the row heights",
                )
        if P.get("overflow"):
            add("error", pno, None, "content overflows the page; split the page or cut text")
        for t in P.get("timelines", []):
            if t["unplaced"]:
                add(
                    "error",
                    pno,
                    None,
                    f"timeline: {t['unplaced']} label(s) found no free spot; make it taller or shorten labels",
                )
        texts = [it for it in P["items"] if it["type"] in TEXT_TYPES]
        for it in P["items"]:
            r = it["rect"]
            label = f"{it['type']} '{it['text'][:40]}'"
            if it["type"] == "cutout" and not it.get("ok", True):
                add("error", pno, it["id"], "cutout image is missing or did not load")
            if r[0] < 0 or r[1] < 0 or r[2] > W or r[3] > H:
                add("error", pno, it["id"], f"{label} runs off the page")
            elif it["type"] in TEXT_TYPES and (
                r[0] < 8 or r[1] < 8 or r[2] > W - 8 or r[3] > H - 8
            ):
                add(
                    "warning",
                    pno,
                    it["id"],
                    f"{label} is within 8pt of the page edge and may be trimmed",
                )
            if it.get("panel") and it["panel"] in panels and it["type"] in TEXT_TYPES:
                if not inside(r, panels[it["panel"]]["rect"], 0.5):
                    add("error", pno, it["id"], f"{label} crosses its panel border")
            if it.get("overflow") and it["type"] in TEXT_TYPES:
                add("error", pno, it["id"], f"{label}: text overflows its box")
            if it.get("minfont") and it["minfont"] < th["min_font_pt"] - 0.01:
                add(
                    "error",
                    pno,
                    it["id"],
                    f"{label}: font {it['minfont']}pt is below the {th['min_font_pt']}pt minimum",
                )
            if it["type"] == "bubble":
                check_bubble(it, texts, panels, pno, add)
        for i, a in enumerate(texts):
            for b in texts[i + 1 :]:
                if rect_overlap(a["rect"], b["rect"]) > 2:
                    add(
                        "error",
                        pno,
                        a["id"],
                        f"{a['type']} '{a['text'][:30]}' overlaps {b['type']} '{b['text'][:30]}'",
                    )
        check_reading_order(P, pno, add)
    return F


def check_bubble(it, texts, panels, pno, add):
    label = f"bubble '{it['text'][:40]}'"
    tail = it.get("tail")
    if it.get("linkbad"):
        add(
            "error",
            pno,
            it["id"],
            f"{label}: a linked bubble must sit directly below or beside the one it continues",
        )
    if it.get("link") and not it.get("target"):
        return
    if it.get("kind") in SPEAKING and not it.get("target") and not it.get("tailless"):
        add("error", pno, it["id"], f"{label} has no tail; set 'to' at the speaker's mouth")
        return
    if not it.get("target"):
        return
    tx, ty = it["target"]
    if it.get("panel") in panels:
        pr = panels[it["panel"]]["rect"]
        if not (pr[0] <= tx <= pr[2] and pr[1] <= ty <= pr[3]):
            add("error", pno, it["id"], f"{label}: tail target is outside its panel")
    if tail == "inside":
        add(
            "error",
            pno,
            it["id"],
            f"{label}: target lies inside or behind the bubble, so no tail can be drawn; move the bubble off the speaker",
        )
        return
    if tail and tail.startswith("capped"):
        add(
            "error",
            pno,
            it["id"],
            f"{label}: speaker is {tail.split(':')[1]}pt away, tail stops short; move the bubble closer",
        )
    elif tail and tail.isdigit() and int(tail) < 6:
        add(
            "warning",
            pno,
            it["id"],
            f"{label}: tail is only {tail}pt; bubble may sit on the speaker's head",
        )
    if it.get("base") and it.get("tip"):
        for o in texts:
            if o is it:
                continue
            if seg_hits_rect(it["base"], it["tip"], o["rect"]):
                add("error", pno, it["id"], f"{label}: tail crosses {o['type']} '{o['text'][:30]}'")


def check_reading_order(P, pno, add):
    by_panel: dict[str, list] = {}
    for it in P["items"]:
        if it["type"] == "bubble" and it.get("panel"):
            by_panel.setdefault(it["panel"], []).append(it)
    for bubs in by_panel.values():
        for a, b in zip(bubs, bubs[1:]):
            ra, rb = a["rect"], b["rect"]
            above = rb[3] < ra[1] - 2
            left_same_row = rb[2] < ra[0] and min(ra[3], rb[3]) > max(ra[1], rb[1])
            if above or left_same_row:
                add(
                    "warning",
                    pno,
                    b["id"],
                    f"reading order: '{b['text'][:30]}' comes after '{a['text'][:30]}' but sits "
                    + ("above it" if above else "left of it")
                    + "; readers go left to right, top to bottom",
                )


def spec_findings(spec: dict) -> list[dict]:
    """Checks that need only the spec: chronology, introductions, quizzes."""
    F: list[dict] = []
    chron = chronology(spec)
    running = None
    for c in chron:
        y = c["year"]
        if running is not None and y < running and not c["flashback"]:
            F.append(
                {
                    "severity": "warning",
                    "page": c["page"],
                    "id": c["id"],
                    "message": f"time jumps back from {running} to {y} in '{c['text'][:50]}'; reorder, or mark the caption as a flashback and say so in its text",
                }
            )
        if not c["flashback"]:
            running = y if running is None else max(running, y)
    names = {c["id"]: c["name"] for c in spec.get("characters", [])}
    seen_text = ""
    introduced: set[str] = set()
    for pi, pg in enumerate(spec["pages"], 1):
        page_text = " ".join(all_texts(pg))
        seen_text += " " + page_text
        for pan in iter_panels(pg):
            for it in pan.get("items", []):
                sp = it.get("speaker")
                if it.get("type") == "bubble" and sp in names and sp not in introduced:
                    introduced.add(sp)
                    if names[sp].lower() not in seen_text.lower():
                        F.append(
                            {
                                "severity": "warning",
                                "page": pi,
                                "id": None,
                                "message": f"{names[sp]} speaks before any text names or introduces them",
                            }
                        )
    return F


def all_texts(pg: dict) -> list[str]:
    out = []
    hdr = pg.get("header") or {}
    out += [hdr.get("title", ""), hdr.get("period", "")]
    for pan in iter_panels(pg):
        out += [it.get("text", "") for it in pan.get("items", [])]
    out += [it.get("text", "") for it in pg.get("items", [])]
    for b in pg.get("blocks", []):
        out += [b.get("text", ""), b.get("title", "")]
        out += [c.get("title", "") + " " + c.get("text", "") for c in b.get("cards", [])]
        out += [e.get("label", "") for e in b.get("events", [])]
        out += list(b.get("items", []))
    return [re.sub(r"<[^>]+>|//", " ", str(t)) for t in out if t]


def chronology(spec: dict) -> list[dict]:
    """Dated captions and headers of story pages, in reading order."""
    out = []
    for pi, pg in enumerate(spec["pages"], 1):
        if pg.get("kind", "comic") not in {"comic", "cover"}:
            continue
        cands = []
        hdr = pg.get("header") or {}
        if hdr.get("period"):
            cands.append((f"p{pi}/hdr", hdr["period"], False, None))
        for pj, pan in enumerate(iter_panels(pg)):
            for k, it in enumerate(pan.get("items", [])):
                if it.get("type") == "caption":
                    cands.append(
                        (f"p{pi}/{pj}/{k}", it["text"], bool(it.get("flashback")), it.get("date"))
                    )
        for cid, text, fb, date in cands:
            plain = re.sub(r"<[^>]+>|//", " ", text)
            years = [int(y) for y in YEAR_RE.findall(plain)]
            if date:
                years = [int(str(date)[:4])] + years
            if years:
                out.append(
                    {
                        "page": pi,
                        "id": cid,
                        "year": years[0],
                        "last": max(years),
                        "text": plain.strip(),
                        "flashback": fb,
                    }
                )
    return out


def font_cmap(path: Path) -> set[int]:
    """Code points a TrueType font maps (cmap formats 4 and 12)."""
    d = path.read_bytes()
    n = struct.unpack(">H", d[4:6])[0]
    tables = {
        d[12 + 16 * i : 16 + 16 * i].decode("latin1"): struct.unpack(
            ">II", d[20 + 16 * i : 28 + 16 * i]
        )
        for i in range(n)
    }
    off = tables["cmap"][0]
    cps: set[int] = set()
    for i in range(struct.unpack(">H", d[off + 2 : off + 4])[0]):
        sub = off + struct.unpack(">I", d[off + 8 + 8 * i : off + 12 + 8 * i])[0]
        fmt = struct.unpack(">H", d[sub : sub + 2])[0]
        if fmt == 4:
            seg2 = struct.unpack(">H", d[sub + 6 : sub + 8])[0]
            ends = struct.unpack(f">{seg2 // 2}H", d[sub + 14 : sub + 14 + seg2])
            starts = struct.unpack(f">{seg2 // 2}H", d[sub + 16 + seg2 : sub + 16 + 2 * seg2])
            for a, b in zip(starts, ends, strict=True):
                if a != 0xFFFF:
                    cps.update(range(a, b + 1))
        elif fmt == 12:
            for g in range(struct.unpack(">I", d[sub + 12 : sub + 16])[0]):
                a, b, _ = struct.unpack(">III", d[sub + 16 + 12 * g : sub + 28 + 12 * g])
                cps.update(range(a, b + 1))
    return cps


def spec_strings(spec: dict) -> list[tuple[str, str]]:
    """(font, text) for every string that ends up in the PDFs."""
    out: list[tuple[str, str]] = []
    lab = labels_of(spec)
    out += [
        ("display", spec["meta"]["title"]),
        ("display", lab["key_title"]),
        ("display", lab["chapter"]),
    ]
    out += [("body", str(v)) for v in lab.values()] + [
        ("body", n) for n in spec["meta"].get("key_notes", [])
    ]
    for pg in spec["pages"]:
        hdr = pg.get("header") or {}
        out += [
            ("display", hdr.get("title", "")),
            ("display", hdr.get("badge", "")),
            ("body", hdr.get("period", "")),
        ]
        items = [it for pan in iter_panels(pg) for it in pan.get("items", [])] + pg.get("items", [])
        for it in items:
            t = it.get("type")
            font = "body"
            if t in {"label", "sfx"} or it.get("look") == "dark" or it.get("kind") == "shout":
                font = "display"
            if it.get("kind") == "thought":
                font = "hand"
            out.append((font, it.get("text", "")))
        for b in pg.get("blocks", []):
            out += [("body", x) for x in all_texts({"blocks": [b]})]
            out += [("display", c.get("title", "")) for c in b.get("cards", [])] + [
                ("display", b.get("title", ""))
            ]
        if pg.get("kind") == "quiz":
            out += [
                ("display", pg.get("title", "")),
                ("body", pg.get("intro", "")),
                ("display", pg.get("icon", "")),
            ]
            for q in pg.get("questions", []):
                for k in ("prompt", "text"):
                    out.append(("body", q.get(k, "")))
                for k in ("options", "items", "statements", "left", "right", "headers"):
                    out += [("body", x) for x in q.get(k, [])]
                out += [("body", c) for row in q.get("rows", []) for c in row]
                a = q.get("answer")
                out += [
                    ("body", x) for x in (a if isinstance(a, list) else [a]) if isinstance(x, str)
                ]
    return [(f, re.sub(r"<[^>]+>|//", " ", str(t))) for f, t in out if t]


def glyph_findings(spec: dict) -> list[dict]:
    files = role_files(spec["meta"])
    if not all(p.exists() for p in files.values()):
        return []
    maps = {k: font_cmap(p) for k, p in files.items()}
    missing: dict[str, dict[str, str]] = {}
    for font, text in spec_strings(spec):
        for ch in text:
            if ch.isspace() or ord(ch) in maps[font]:
                continue
            missing.setdefault(font, {}).setdefault(ch, text[:40])
    F = []
    for font, chars in missing.items():
        for ch, sample in chars.items():
            F.append(
                {
                    "severity": "error",
                    "page": None,
                    "id": None,
                    "message": f"'{ch}' (U+{ord(ch):04X}) is not in the {font} font, so it prints in a fallback font (in '{sample}'); use another character",
                }
            )
    return F


def pdf_findings(spec: dict, pdfs: list[Path]) -> list[dict]:
    F = []
    forbidden = [s for s in spec["meta"].get("forbidden", []) if s]
    for pdf in pdfs:
        if not pdf.exists():
            continue
        txt = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True).stdout
        info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
        for s in forbidden:
            if re.search(re.escape(s), txt, re.IGNORECASE):
                F.append(
                    {
                        "severity": "error",
                        "page": None,
                        "id": pdf.name,
                        "message": f"forbidden text '{s}' appears in {pdf.name}",
                    }
                )
            if re.search(re.escape(s), info, re.IGNORECASE):
                F.append(
                    {
                        "severity": "error",
                        "page": None,
                        "id": pdf.name,
                        "message": f"forbidden text '{s}' appears in {pdf.name} metadata",
                    }
                )
        m = re.search(r"^Title:\s*(.*)$", info, re.MULTILINE)
        title = m.group(1).strip() if m else ""
        if not title or title.endswith(".html"):
            F.append(
                {
                    "severity": "error",
                    "page": None,
                    "id": pdf.name,
                    "message": f"{pdf.name} has no proper title (got '{title}')",
                }
            )
        m = re.search(r"^Author:\s*(.*)$", info, re.MULTILINE)
        if m and m.group(1).strip() and m.group(1).strip() != spec["meta"].get("author", ""):
            F.append(
                {
                    "severity": "error",
                    "page": None,
                    "id": pdf.name,
                    "message": f"{pdf.name} carries author '{m.group(1).strip()}'",
                }
            )
    return F


def cmd_check(args) -> int:
    root, spec = project(args)
    cmd_render(argparse.Namespace(dir=args.dir, pages=None, debug=False))
    build = root / "build"
    html_path = build / "comic.html"
    geom = dump_geometry(html_path)
    findings = analyze(geom, spec) + spec_findings(spec) + glyph_findings(spec)
    findings += pdf_findings(spec, [build / "comic.pdf", build / "key.pdf"])
    review = root / "review"
    review.mkdir(exist_ok=True)
    (review / "geometry.json").write_text(json.dumps(geom, indent=1), encoding="utf-8")
    (review / "check.json").write_text(
        json.dumps(findings, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print("Chronology (dated captions in reading order):")
    chron = chronology(spec)
    if not chron:
        print("  (none: no caption or header on a story page contains a year)")
    for c in chron:
        mark = " (flashback)" if c["flashback"] else ""
        print(f"  p{c['page']:<3} {c['year']}{mark}  {c['text'][:70]}")
    errs = [f for f in findings if f["severity"] == "error"]
    warns = [f for f in findings if f["severity"] == "warning"]
    for f in errs + warns:
        where = f"p{f['page']}" if f["page"] else "-"
        print(f"{f['severity'].upper():7} {where:<4} {f['id'] or ''}  {f['message']}")
    print(f"{len(errs)} error(s), {len(warns)} warning(s). Report: {review / 'check.json'}")
    return 1 if errs else 0


# ---------------------------------------------------------------- review images


def cmd_pages(args) -> int:
    root = Path(args.dir).resolve()
    pdf = root / "build" / (args.pdf or "comic.pdf")
    if not pdf.exists():
        raise SystemExit(f"error: {pdf} not found; run render first")
    out = root / "review" / ("debug" if "debug" in pdf.stem else "pages")
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob(f"{pdf.stem}-*.png"):
        old.unlink()
    dpi = args.dpi or (200 if "debug" in pdf.stem else 110)
    ranges = [(None, None)]
    if args.pages:
        ranges = [
            (a, b or a) for a, _, b in (part.partition("-") for part in args.pages.split(","))
        ]
    for a, b in ranges:
        cmd = ["pdftoppm", "-r", str(dpi), "-png"] + (["-f", a, "-l", b] if a else [])
        r = subprocess.run(cmd + [str(pdf), str(out / pdf.stem)], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(
                f"error: pdftoppm failed for pages {a}-{b} of {pdf.name}: {r.stderr.strip()}"
            )
    print(f"wrote page images to {out}")
    return 0


def cmd_sheets(args) -> int:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise SystemExit(
            "error: needs Pillow; run as `uv run --with pillow python3 comic.py sheets ...`"
        ) from None
    root = Path(args.dir).resolve()
    geom = json.loads((root / "review" / "geometry.json").read_text())
    pdf = root / "build" / "comic.pdf"
    tmp = root / "review" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    dpi = 200
    s = dpi / 72
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(pdf), str(tmp / "pg")], check=True)
    files = sorted(tmp.glob("pg-*.png"))
    label_font = FONT_DIR / FONT_FILES["Comic Neue Bold"][0]
    if label_font.exists():
        font = ImageFont.truetype(str(label_font), 15)
    else:
        font = ImageFont.load_default(size=14)
    tiles = []
    tails = []
    for P in geom["pages"]:
        panels = {p["id"]: p["rect"] for p in P["panels"]}
        page_img = Image.open(files[P["index"]]).convert("RGB")
        for it in P["items"]:
            if it["type"] != "bubble":
                continue
            r = list(it["rect"])
            pts = [it["target"]] if it.get("target") else []
            x0 = min([r[0]] + [p[0] for p in pts]) - args.margin
            y0 = min([r[1]] + [p[1] for p in pts]) - args.margin
            x1 = max([r[2]] + [p[0] for p in pts]) + args.margin
            y1 = max([r[3]] + [p[1] for p in pts]) + args.margin
            if it.get("panel") in panels:
                pr = panels[it["panel"]]
                x0, y0, x1, y1 = (
                    max(x0, pr[0] - 3),
                    max(y0, pr[1] - 3),
                    min(x1, pr[2] + 3),
                    min(y1, pr[3] + 3),
                )
            crop = page_img.crop((int(x0 * s), int(y0 * s), int(x1 * s), int(y1 * s)))
            crop.thumbnail((520, 430))
            tile = Image.new("RGB", (520, 452), "#777")
            tile.paste(crop, ((520 - crop.width) // 2, (430 - crop.height) // 2))
            d = ImageDraw.Draw(tile)
            d.rectangle([0, 430, 520, 452], fill="black")
            sp = f" [{it['speaker']}]" if it.get("speaker") else ""
            d.text(
                (4, 433),
                f"#{len(tiles)} p{P['index'] + 1}{sp} {it['text'][:48]}",
                fill="yellow",
                font=font,
            )
            tiles.append(tile)
            if it.get("tip"):
                # Unscaled close-up of the tail's last two thirds, where wrong tips show.
                bx, by = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
                cx = (2 * it["tip"][0] + bx) / 3
                cy = (2 * it["tip"][1] + by) / 3
                h = TAIL_TILE_PT / 2
                crop = page_img.crop(
                    (int((cx - h) * s), int((cy - h) * s), int((cx + h) * s), int((cy + h) * s))
                )
                d = ImageDraw.Draw(crop)
                d.rectangle([0, 0, crop.width, 20], fill="black")
                d.text((4, 2), f"{it['id']}{sp} {it['text'][:40]}", fill="yellow", font=font)
                tails.append(crop)
    out = root / "review" / "sheets"
    out.mkdir(parents=True, exist_ok=True)
    for old in [*out.glob("bubbles-*.png"), *out.glob("tails-*.png")]:
        old.unlink()
    for k in range(0, len(tiles), 6):
        sheet = Image.new("RGB", (3 * 522, 2 * 454), "#444")
        for j, t in enumerate(tiles[k : k + 6]):
            sheet.paste(t, ((j % 3) * 522, (j // 3) * 454))
        sheet.save(out / f"bubbles-{k // 6 + 1:02d}.png")
    if tails:
        tw, th = tails[0].size
        for k in range(0, len(tails), 6):
            sheet = Image.new("RGB", (3 * (tw + 4), 2 * (th + 4)), "#444")
            for j, t in enumerate(tails[k : k + 6]):
                sheet.paste(t, ((j % 3) * (tw + 4), (j // 3) * (th + 4)))
            sheet.save(out / f"tails-{k // 6 + 1:02d}.png")
    shutil.rmtree(tmp, ignore_errors=True)
    n = (len(tiles) + 5) // 6
    print(
        f"{len(tiles)} bubbles on {n} sheet(s) in {out}: bubbles-NN.png (context), tails-NN.png (tail close-ups)"
    )
    return 0


# ---------------------------------------------------------------- images


def png_size(path: Path) -> tuple[int, int] | None:
    try:
        with open(path, "rb") as f:
            head = f.read(24)
    except OSError:
        return None
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def image_jobs(spec: dict, root: Path) -> list[dict]:
    style = spec.get("style", "").strip()
    rules = (
        "Absolutely no text, letters, numbers, signs, labels, speech bubbles, captions, signatures "
        "or panel borders anywhere in the image."
    )
    jobs = []
    for c in spec.get("characters", []):
        if not c.get("sheet_prompt"):
            continue
        prompt = (
            f"{style}\n\nCharacter model sheet on a plain white background: {c['sheet_prompt']} "
            "Show the character in front view and three-quarter view, full body, same outfit in both. "
            f"{rules}"
        )
        jobs.append(
            {
                "id": f"chars/{c['id']}",
                "size": IMG_SIZES[c.get("sheet_size", "landscape")],
                "prompt": prompt,
                "refs": [],
            }
        )
    for im in spec.get("images", []):
        calm = im.get("calm")
        calm_txt = (
            f" Keep the {calm} of the image a calm, simple background with no faces or important detail, "
            "because speech bubbles and captions will be placed there."
            if calm
            else ""
        )
        if im.get("cutout"):
            calm_txt = " A single figure, full body, centered, on a plain pure white background with nothing else."
        prompt = f"{style}\n\nScene: {im['prompt']}{calm_txt}\n{rules}"
        refs = [str(root / "img" / "chars" / f"{r}.png") for r in im.get("refs", [])]
        jobs.append(
            {
                "id": im["id"],
                "size": IMG_SIZES[im.get("size", "landscape")],
                "prompt": prompt,
                "refs": refs,
                "cutout": im.get("cutout"),
            }
        )
    return jobs


def run_codex(job: dict, out: Path, change: str | None = None) -> bool:
    refnote = ""
    refs = [r for r in job["refs"] if Path(r).exists()]
    if change:
        refnote = (
            "The attached image is the current version. Recreate it as closely as possible (same composition, "
            f"characters, colours and style) and change only this: {change}"
        )
    elif refs:
        names = " ".join(Path(r).name for r in refs)
        refnote = (
            f"The attached image(s) ({names}) are CHARACTER REFERENCE SHEETS. Use them as reference images in the "
            "image generation call so every character looks exactly like their reference (same face, hair, clothes, "
            "colours, proportions, art style). Do not copy the sheet layout; draw the new scene."
        )
    prompt = (
        f"Use your built-in image generation tool exactly once to create ONE image ({job['size']}). {refnote}\n\n"
        f"IMAGE PROMPT:\n{job['prompt']}\n\nWhen the image is generated, copy the PNG to this exact path: {out}\n"
        "Do not do anything else. Do not write any other files."
    )
    cmd = [
        "codex",
        "exec",
        "--skip-git-repo-check",
        "-s",
        "workspace-write",
        "-c",
        "model_reasoning_effort=low",
        "-C",
        str(out.parent),
    ]
    for r in refs:
        cmd += ["-i", r]
    cmd += ["--", prompt]
    log = out.with_suffix(".log")
    try:
        with open(log, "w") as lf:
            subprocess.run(
                cmd, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=900
            )
    except subprocess.TimeoutExpired:
        return False
    finally:
        if log.exists() and log.stat().st_size > 20000:
            tail = log.read_bytes()[-8000:]
            log.write_bytes(b"[log trimmed]\n" + tail)
    return png_size(out) is not None


def to_jpg(png: Path) -> None:
    jpg = png.with_suffix(".jpg")
    if shutil.which("magick"):
        subprocess.run(["magick", str(png), "-quality", "90", str(jpg)], check=False)
        return
    try:
        from PIL import Image

        Image.open(png).convert("RGB").save(jpg, quality=90)
    except ImportError:
        pass


def cmd_gen(args) -> int:
    root, spec = project(args)
    if args.change and not args.only:
        raise SystemExit("error: --change needs --only <id>")
    jobs = image_jobs(spec, root)
    if args.only:
        want = set(args.only.split(","))
        jobs = [
            j for j in jobs if j["id"] in want or (j["id"].startswith("chars/") and "chars" in want)
        ]
    else:
        chars_missing = [
            j
            for j in jobs
            if j["id"].startswith("chars/") and not (root / "img" / f"{j['id']}.png").exists()
        ]
        if chars_missing:
            jobs = chars_missing
            print(
                "Character sheets come first; generating only those. Review them, then run gen again."
            )
    prompts = root / "img" / "prompts"
    prompts.mkdir(parents=True, exist_ok=True)
    todo = []
    for j in jobs:
        out = root / "img" / f"{j['id']}.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        (prompts / f"{j['id'].replace('/', '_')}.txt").write_text(j["prompt"], encoding="utf-8")
        if args.change:
            if out.exists():
                old = root / "img" / "old"
                old.mkdir(exist_ok=True)
                keep = old / f"{j['id'].replace('/', '_')}-{int(time.time())}.png"
                shutil.copy2(out, keep)
                j = {**j, "refs": [str(keep)]}
                out.unlink()
        elif out.exists() and not args.force:
            continue
        elif out.exists():
            out.unlink()
        todo.append((j, out))
    if args.provider == "manual":
        for j, out in todo:
            print(
                f"{out}\t{j['size']}\trefs={','.join(j['refs']) or '-'}\tprompt={prompts / (j['id'].replace('/', '_') + '.txt')}"
            )
        print(f"{len(todo)} image(s) to make by hand. Save each PNG at the path shown.")
        return 0
    if not shutil.which("codex"):
        raise SystemExit("error: codex CLI not found; install it or use --provider manual")
    panel_jobs = [j for j, _ in todo if not j["id"].startswith("chars/")]
    if len(panel_jobs) > 1 and not args.yes and not any((root / "img").glob("*.png")):
        print(
            "No panel image exists yet. Generate one first (`gen --only <id>`), check it, then fan out with --yes."
        )
        return 2

    def work(item):
        j, out = item
        for attempt in range(1 + args.retries):
            if run_codex(j, out, args.change):
                if not j["id"].startswith("chars/") and not j.get("cutout"):
                    to_jpg(out)
                return j["id"], True, attempt + 1
        return j["id"], False, 1 + args.retries

    ok = fail = 0
    with ThreadPoolExecutor(max_workers=max(1, min(args.jobs, 8))) as ex:
        for jid, good, tries in ex.map(work, todo):
            print(f"{'ok  ' if good else 'FAIL'} {jid} (attempts: {tries})")
            ok += good
            fail += not good
    print(f"{ok} generated, {fail} failed, {len(jobs) - len(todo)} already present")
    return 1 if fail else 0


def cmd_cutout(args) -> int:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        raise SystemExit(
            "error: needs Pillow; run as `uv run --with pillow python3 comic.py cutout ...`"
        ) from None
    for p in args.images:
        src = Path(p)
        im = Image.open(src).convert("RGBA")
        w, h = im.size
        for xy in [
            (0, 0),
            (w - 1, 0),
            (0, h - 1),
            (w - 1, h - 1),
            (w // 2, 0),
            (w // 2, h - 1),
            (0, h // 2),
            (w - 1, h // 2),
        ]:
            if sum(im.getpixel(xy)[:3]) > 3 * 225:
                ImageDraw.floodfill(im, xy, (255, 255, 255, 0), thresh=args.fuzz)
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        out = src.with_name(src.stem + "_t.png")
        im.save(out)
        print(f"wrote {out}")
    return 0


# ---------------------------------------------------------------- setup


def cmd_fonts(args) -> int:
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    for fname, url, _w in FONT_FILES.values():
        dst = FONT_DIR / fname
        if dst.exists():
            continue
        print(f"downloading {fname}")
        with urllib.request.urlopen(FONT_BASE + url, timeout=60) as r:
            dst.write_bytes(r.read())
    print(f"fonts ready in {FONT_DIR} (SIL Open Font License)")
    return 0


def cmd_doctor(args) -> int:
    bad = 0

    def line(ok, name, note=""):
        nonlocal bad
        print(f"{'ok ' if ok else 'BAD'}  {name}{('  ' + note) if note else ''}")
        bad += not ok

    line(sys.version_info >= (3, 11), "python 3.11+", sys.version.split()[0])
    line(
        bool(find_chrome()), "chrome/chromium", find_chrome() or "install Google Chrome or Chromium"
    )
    for t in ("pdftoppm", "pdftotext", "pdfinfo"):
        line(bool(shutil.which(t)), t, "" if shutil.which(t) else "install poppler-utils")
    missing = [f for f, *_ in FONT_FILES.values() if not (FONT_DIR / f).exists()]
    line(not missing, "fonts", "run `comic.py fonts`" if missing else str(FONT_DIR))
    print(
        f"{'ok ' if shutil.which('codex') else '---'}  codex (image generation){'' if shutil.which('codex') else '  missing: use --provider manual'}"
    )
    print(f"{'ok ' if shutil.which('uv') else '---'}  uv (runs sheets/cutout with Pillow)")
    print(f"{'ok ' if shutil.which('magick') else '---'}  magick (optional, PNG to JPG)")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="comic.py", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    sub.add_parser("fonts")
    for name in ("build", "render"):
        p = sub.add_parser(name)
        p.add_argument("dir")
        p.add_argument("--pages", help="e.g. 3,5-7 (1-based)")
        p.add_argument(
            "--debug", action="store_true", help="grid overlay and target dots for placing bubbles"
        )
    p = sub.add_parser("check")
    p.add_argument("dir")
    p = sub.add_parser("pages")
    p.add_argument("dir")
    p.add_argument(
        "--dpi", type=int, help="default 110, or 200 for debug PDFs so grid labels are readable"
    )
    p.add_argument("--pages")
    p.add_argument("--pdf", help="file in build/, default comic.pdf")
    p = sub.add_parser("sheets")
    p.add_argument("dir")
    p.add_argument(
        "--margin", type=float, default=80, help="pt of context around each bubble and its target"
    )
    p = sub.add_parser("gen")
    p.add_argument("dir")
    p.add_argument(
        "--only",
        help="comma-separated image ids (chars/<id> for a sheet), or 'chars' for all sheets",
    )
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--retries", type=int, default=1)
    p.add_argument("--force", action="store_true", help="regenerate even if the file exists")
    p.add_argument(
        "--change", help="regenerate --only images from the current version, changing only this"
    )
    p.add_argument("--provider", choices=["codex", "manual"], default="codex")
    p.add_argument("--yes", action="store_true", help="allow fan-out before any panel image exists")
    p = sub.add_parser("cutout")
    p.add_argument("images", nargs="+")
    p.add_argument("--fuzz", type=int, default=40)
    args = ap.parse_args(argv)
    return {
        "doctor": cmd_doctor,
        "fonts": cmd_fonts,
        "build": cmd_build,
        "render": cmd_render,
        "check": cmd_check,
        "pages": cmd_pages,
        "sheets": cmd_sheets,
        "gen": cmd_gen,
        "cutout": cmd_cutout,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())

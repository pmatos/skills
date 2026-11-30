"""Tests for comic.py. One fixture per failure seen in real comics."""

from __future__ import annotations

import copy
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import comic

PANEL = [20.0, 60.0, 300.0, 300.0]


def spec(**over):
    s = {
        "meta": {"title": "T", "forbidden": ["Secretname"]},
        "characters": [{"id": "ada", "name": "Ada"}, {"id": "bo", "name": "Bo"}],
        "images": [{"id": "a", "prompt": "x"}],
        "pages": [
            {
                "header": {"chapter": True, "title": "One", "period": "1900"},
                "rows": [
                    {
                        "panels": [
                            {
                                "img": "a",
                                "items": [
                                    {
                                        "type": "caption",
                                        "text": "London, 1900",
                                        "x": 0.05,
                                        "y": 0.05,
                                    },
                                    {
                                        "type": "bubble",
                                        "speaker": "ada",
                                        "text": "I am Ada.",
                                        "x": 0.1,
                                        "y": 0.2,
                                        "w": 0.3,
                                        "to": [0.3, 0.5],
                                    },
                                ],
                            }
                        ]
                    }
                ],
            }
        ],
    }
    s.update(over)
    return s


def bubble(
    iid="p1/0/1",
    rect=(40, 100, 140, 140),
    target=(90, 170),
    tail: str | None = "25",
    base=(90, 140),
    tip=(90, 170),
    **kw,
):
    d = {
        "id": iid,
        "type": "bubble",
        "rect": list(rect),
        "panel": "p1/0",
        "text": kw.pop("text", "Hello there"),
        "minfont": 9.4,
        "overflow": False,
        "kind": "speech",
        "speaker": "ada",
        "target": list(target) if target else None,
        "tail": tail,
        "base": list(base) if base else None,
        "tip": list(tip) if tip else None,
        "link": False,
        "tailless": False,
    }
    d.update(kw)
    return d


def geom(items, **page):
    p = {
        "id": "p1",
        "index": 0,
        "w": 595.28,
        "h": 841.89,
        "kind": "comic",
        "overflow": False,
        "timelines": [],
        "panels": [{"id": "p1/0", "rect": PANEL, "img": "a", "ok": True}],
        "items": items,
    }
    p.update(page)
    return {"fonts": {"Comic Neue": True, "Bangers": True, "Patrick Hand": True}, "pages": [p]}


def messages(findings, sev="error"):
    return [f["message"] for f in findings if f["severity"] == sev]


# ---------------------------------------------------------------- spec validation


def test_valid_spec_has_no_errors():
    assert comic.validate_spec(spec()) == []


def test_bubble_without_target_is_rejected():
    s = spec()
    del s["pages"][0]["rows"][0]["panels"][0]["items"][1]["to"]
    assert any("needs 'to'" in e for e in comic.validate_spec(s))


def test_tailless_bubble_is_allowed():
    s = spec()
    it = s["pages"][0]["rows"][0]["panels"][0]["items"][1]
    del it["to"]
    it["tailless"] = True
    assert comic.validate_spec(s) == []


def test_unknown_speaker_and_kind():
    s = spec()
    it = s["pages"][0]["rows"][0]["panels"][0]["items"][1]
    it["speaker"], it["kind"] = "zed", "yell"
    errs = comic.validate_spec(s)
    assert any("unknown speaker" in e for e in errs)
    assert any("kind must be" in e for e in errs)


def test_quiz_question_needs_answer_and_points():
    s = spec()
    s["pages"].append({"kind": "quiz", "questions": [{"type": "short", "prompt": "Why?"}]})
    errs = comic.validate_spec(s)
    assert any("needs an answer" in e for e in errs)
    assert any("points" in e for e in errs)


def test_missing_image_reference():
    s = spec()
    s["pages"][0]["rows"][0]["panels"][0]["img"] = "nope"
    assert any("not in images" in e for e in comic.validate_spec(s))


# ---------------------------------------------------------------- numbering and layout


def test_chapters_number_themselves():
    s = spec()
    s["pages"] = [copy.deepcopy(s["pages"][0]) for _ in range(3)]
    s["pages"][1]["header"] = {"badge": "Interlude", "title": "x"}
    s["pages"].insert(0, {"kind": "cover", "rows": [{"panels": [{"img": "a"}]}]})
    info = comic.number_pages(s)
    assert [i["chapter"] for i in info] == [None, 1, None, 2]
    assert [i["number"] for i in info] == [None, 2, 3, 4]


def test_rows_fill_the_content_area():
    pg = {
        "header": {"title": "x"},
        "rows": [{"h": 2, "panels": [{}, {"w": 2}]}, {"h": 1, "panels": [{}]}],
    }
    th = comic.DEFAULT_THEME
    out = comic.layout_panels(pg, 595.28, 841.89, th)
    (_, a), (_, b), (_, c) = out
    assert a[0] == th["margin"]
    assert round(b[0] + b[2], 1) == round(595.28 - th["margin"], 1)
    assert round(b[2] / a[2], 1) == 2.0
    assert round(a[3] / c[3], 1) == 2.0
    assert c[1] > a[1] + a[3]


def test_rich_escapes_html_but_keeps_markup():
    out = comic.rich("<r>Key</r> & <script>x</script>//next")
    assert '<span class="r">Key</span>' in out
    assert "&lt;script&gt;" in out and "<br>" in out and "&amp;" in out


# ---------------------------------------------------------------- geometry findings


def test_clean_bubble_passes():
    assert messages(comic.analyze(geom([bubble()]), spec())) == []


def test_tail_inside_bubble():
    f = comic.analyze(geom([bubble(tail="inside", tip=None)]), spec())
    assert any("inside or behind" in m for m in messages(f))


def test_bubble_too_far_from_speaker():
    f = comic.analyze(geom([bubble(tail="capped:160")]), spec())
    assert any("160pt away" in m for m in messages(f))


def test_tail_crossing_another_bubble():
    other = bubble(
        iid="p1/0/2",
        rect=(70, 150, 120, 165),
        target=None,
        tail=None,
        base=None,
        tip=None,
        tailless=True,
        text="Other",
    )
    f = comic.analyze(geom([bubble(), other]), spec())
    assert any("tail crosses" in m for m in messages(f))


def test_target_outside_panel():
    f = comic.analyze(geom([bubble(target=(400, 170), tip=(400, 170))]), spec())
    assert any("outside its panel" in m for m in messages(f))


def test_speaking_bubble_without_tail():
    f = comic.analyze(geom([bubble(target=None, tail=None, base=None, tip=None)]), spec())
    assert any("has no tail" in m for m in messages(f))


def test_overlapping_bubbles():
    a = bubble()
    b = bubble(
        iid="p1/0/2",
        rect=(120, 110, 200, 150),
        target=(150, 200),
        base=(150, 150),
        tip=(150, 200),
        text="Second",
    )
    f = comic.analyze(geom([a, b]), spec())
    assert any("overlaps" in m for m in messages(f))


def test_bubble_crossing_panel_border():
    f = comic.analyze(geom([bubble(rect=(10, 100, 140, 140), base=(90, 140))]), spec())
    assert any("panel border" in m for m in messages(f))


def test_text_overflow_and_small_font():
    f = comic.analyze(geom([bubble(overflow=True, minfont=6.0)]), spec())
    ms = messages(f)
    assert any("overflows its box" in m for m in ms)
    assert any("below the" in m for m in ms)


def test_reading_order_warning():
    first = bubble(rect=(150, 200, 250, 240), target=(200, 280), base=(200, 240), tip=(200, 280))
    second = bubble(
        iid="p1/0/2",
        rect=(40, 90, 120, 120),
        target=(80, 150),
        base=(80, 120),
        tip=(80, 150),
        text="Later",
    )
    f = comic.analyze(geom([first, second]), spec())
    assert any("reading order" in m for m in messages(f, "warning"))


def test_missing_font_image_overflow_and_timeline():
    g = geom([bubble()], overflow=True, timelines=[{"unplaced": 2}])
    g["fonts"]["Bangers"] = False
    g["pages"][0]["panels"][0]["ok"] = False
    ms = messages(comic.analyze(g, spec()))
    assert any("font Bangers" in m for m in ms)
    assert any("missing or did not load" in m for m in ms)
    assert any("overflows the page" in m for m in ms)
    assert any("timeline" in m for m in ms)


# ---------------------------------------------------------------- spec findings


def add_caption(s, text, **kw):
    s["pages"][0]["rows"][0]["panels"][0]["items"].append(
        {"type": "caption", "text": text, "x": 0.1, "y": 0.8, **kw}
    )


def test_chronology_back_step_warns():
    s = spec()
    add_caption(s, "Until 1905 nothing changes.")
    nxt = copy.deepcopy(s["pages"][0])
    nxt["header"]["period"] = "1902"
    nxt["rows"][0]["panels"][0]["items"] = [
        {"type": "caption", "text": "1902: the king has no way out", "x": 0, "y": 0}
    ]
    s["pages"].append(nxt)
    warns = messages(comic.spec_findings(s), "warning")
    assert any("from 1905 to 1902" in m for m in warns)


def test_flashback_is_exempt():
    s = spec()
    add_caption(s, "1910: the war ends.")
    add_caption(s, "Ten years earlier, 1900 ...", flashback=True)
    add_caption(s, "1911: peace.")
    assert not any("jumps back" in m for m in messages(comic.spec_findings(s), "warning"))


def test_unintroduced_speaker_warns():
    s = spec()
    s["pages"][0]["rows"][0]["panels"][0]["items"].append(
        {
            "type": "bubble",
            "speaker": "bo",
            "text": "Hi!",
            "x": 0.5,
            "y": 0.2,
            "w": 0.2,
            "to": [0.6, 0.5],
        }
    )
    warns = messages(comic.spec_findings(s), "warning")
    assert any("Bo speaks before" in m for m in warns)
    assert not any("Ada speaks before" in m for m in warns)


def test_years_in_numbers_are_not_dates():
    s = spec()
    add_caption(s, "About 35 000 people and 4,3 Mio. citizens; 98 % pay.")
    assert [c["year"] for c in comic.chronology(s)] == [1900, 1900]


def test_quiz_totals_are_computed():
    q = {"questions": [{"points": 4}, {"points": 2.5}]}
    assert comic.quiz_total(q) == 6.5


# ---------------------------------------------------------------- end to end (Chrome)


def png(path: Path, w=300, h=200, rgb=(200, 180, 150)):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


needs_chrome = pytest.mark.skipif(
    not comic.find_chrome()
    or not shutil.which("pdftotext")
    or any(not (comic.FONT_DIR / f).exists() for f, *_ in comic.FONT_FILES.values()),
    reason="needs Chrome, poppler and the fonts (comic.py fonts)",
)


@needs_chrome
def test_end_to_end_render_and_check(tmp_path):
    import json

    (tmp_path / "img").mkdir()
    png(tmp_path / "img" / "a.png", w=300, h=400)
    s = spec()
    items = s["pages"][0]["rows"][0]["panels"][0]["items"]
    items[1]["to"] = [0.25, 0.29]
    items.append(
        {
            "type": "bubble",
            "speaker": "ada",
            "text": "Secretname here",
            "x": 0.5,
            "y": 0.3,
            "w": 0.3,
            "to": [0.6, 0.305],
        }
    )
    s["pages"].append(
        {
            "kind": "quiz",
            "title": "Check",
            "questions": [{"type": "short", "points": 2, "prompt": "Why?", "answer": "Because."}],
        }
    )
    (tmp_path / "comic.json").write_text(json.dumps(s))
    script = Path(comic.__file__)
    r = subprocess.run(
        [sys.executable, str(script), "render", str(tmp_path)], capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "build" / "key.pdf").exists()
    r = subprocess.run(
        [sys.executable, str(script), "check", str(tmp_path)], capture_output=True, text=True
    )
    assert r.returncode == 1
    assert "forbidden text 'Secretname'" in r.stdout
    assert "inside or behind" in r.stdout
    assert "tail stops short" not in r.stdout
    info = subprocess.run(
        ["pdfinfo", str(tmp_path / "build" / "comic.pdf")], capture_output=True, text=True
    ).stdout
    assert "Title:" in info and " T\n" in info


# ---------------------------------------------------------------- pilot findings


def test_linked_bubble_needs_no_target_but_an_earlier_bubble():
    s = spec()
    items = s["pages"][0]["rows"][0]["panels"][0]["items"]
    items.append(
        {
            "type": "bubble",
            "speaker": "ada",
            "text": "More.",
            "x": 0.1,
            "y": 0.4,
            "w": 0.3,
            "link": True,
        }
    )
    assert comic.validate_spec(s) == []
    s["pages"][0]["rows"][0]["panels"][0]["items"] = [items[0], items[2]]
    assert any("earlier bubble" in e for e in comic.validate_spec(s))


def test_gen_skips_page_validation():
    s = spec()
    del s["pages"][0]["rows"][0]["panels"][0]["items"][1]["to"]
    assert comic.validate_spec(s, check_pages=False) == []


def test_badly_placed_link_and_cropped_panel():
    g = geom([bubble(link=True, target=None, tail=None, base=None, tip=None, linkbad=True)])
    g["pages"][0]["panels"][0]["vis"] = 0.4
    f = comic.analyze(g, spec())
    assert any("directly below or beside" in m for m in messages(f))
    assert any("only 40%" in m for m in messages(f, "warning"))


def test_cover_map_targets_follow_the_image():
    # a 1536x1024 image in a square panel is cropped left and right
    x, y, w, h = comic.cover_map((0, 0, 300, 300), (1536, 1024), "50% 50%")
    assert (round(w), round(h), round(y)) == (450, 300, 0)
    assert round(x) == -75
    x2, *_ = comic.cover_map((0, 0, 300, 300), (1536, 1024), "0% 50%")
    assert x2 == 0


def test_glyph_check_flags_arrows():
    if not (comic.FONT_DIR / "ComicNeue-Bold.ttf").exists():
        pytest.skip("fonts not downloaded")
    s = spec()
    add_caption(s, "Cause → effect, „quoted“ – fine …")
    f = comic.glyph_findings(s)
    assert [m["message"][:3] for m in f] == ["'→'"]


def test_key_lists_true_false_statements():
    q = {
        "type": "truefalse",
        "statements": ["Sky is blue", "Fire is cold"],
        "answer": [True, False],
    }
    out = comic.format_answer(q, {**comic.DEFAULT_LABELS, "true": "r", "false": "f"})
    assert "Sky is blue &nbsp;<b>r</b>" in out and "Fire is cold &nbsp;<b>f</b>" in out

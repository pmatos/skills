import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lookbook as lb  # noqa: E402

ITEMS = [
    ("1", "Acme", "Linen shirt", "olive", "49.99"),
    ("2", "Acme", "Wide-leg jeans", "dark blue", "59.95"),
    ("3", "Beta", "Leather trainers", "white", "89.00"),
    ("4", "Beta", "Suede jacket", "brown", "149.00"),
    ("5", "Gamma", "Sheer tights", "black", "9.99"),
]


@pytest.fixture
def project(tmp_path):
    lb.main(["init", str(tmp_path), "--person", "Sam", "--season", "winter"])
    rows = ["\t".join(lb.ITEM_FIELDS)] + ["\t".join([*r, f"slug-{r[0]}.html", ""]) for r in ITEMS]
    (tmp_path / "data/items.tsv").write_text("\n".join(rows) + "\n")
    outfits = [
        {
            "id": "CA1",
            "cat": "Casual",
            "name": "Olive",
            "items": [1, 2],
            "why": "w",
            "styling": "Loose.",
            "basics": True,
        },
        {
            "id": "FE1",
            "cat": "Festive",
            "name": "Night",
            "items": [1, 5, 3],
            "why": "w",
            "styling": "Tucked.",
        },
    ]
    (tmp_path / "data/outfits.json").write_text(json.dumps(outfits))
    basics = {
        "items": [
            {"id": 4, "role": "The coat", "in_photo": False},
            {"id": 3, "role": "The trainers", "in_photo": True},
        ]
    }
    (tmp_path / "data/basics.json").write_text(json.dumps(basics))
    return tmp_path


def test_init_writes_config_with_unique_slug(project):
    cfg = json.loads((project / "lookbook.json").read_text())
    assert cfg["person"] == "Sam"
    assert cfg["slug"] == "sam-s-lookbook-winter"
    assert (project / "photos").is_dir()


def test_init_keeps_existing_config(project):
    cfg = project / "lookbook.json"
    cfg.write_text(json.dumps({"person": "Kept"}))
    lb.main(["init", str(project), "--person", "Other"])
    assert json.loads(cfg.read_text()) == {"person": "Kept"}


def test_garment_words():
    assert lb.garment("High-waist straight jeans") == "jeans"
    assert lb.garment("Retro court trainers") == "trainers"
    assert lb.garment("Long cardigan with pockets") == "cardigan"
    assert lb.garment("Something odd") == "item"
    assert lb.garment("Oversized sweatshirt") == "sweatshirt"
    assert lb.garment("Coated skinny jeans") == "jeans"
    assert lb.garment("Dress shoes") == "shoes"
    assert lb.garment("Shirt dress") == "dress"
    assert lb.garment("Jeans with coated finish") == "jeans"
    assert lb.garment("Wool-cashmere roll neck") == "roll-neck jumper"
    assert lb.garment("Silk-blend fine turtleneck") == "roll-neck jumper"
    assert lb.garment("Cashmere V-neck") == "V-neck jumper"
    assert lb.garment("V-neck jumper") == "jumper"
    assert lb.garment("Long jersey gown with gold belt") == "gown"
    assert lb.garment("Block-heel strap pumps") == "pumps"
    assert lb.garment("Leather ballet pumps") == "ballet flats"
    assert lb.garment("Leather moccasins") == "moccasins"
    assert lb.garment("Jumper with shirt collar") == "jumper"
    assert lb.garment("Straight leg jeans - blue denim") == "jeans"
    assert lb.garment("Slim chinos") == "chinos"
    assert lb.garment("Chino shorts") == "shorts"
    assert lb.garment("Slim two-piece suit") == "suit"
    assert lb.garment("Wide-leg jumpsuit") == "jumpsuit"
    assert lb.garment("Suit trousers") == "trousers"
    assert lb.garment("Silk blend micro-pattern tie") == "tie"
    assert lb.garment("Suede booties") == "ankle boots"
    assert lb.garment("Tie-dye T-shirt") == "shirt"
    assert lb.garment("Silk bow tie") == "bow tie"
    assert lb.garment("Solid wool overshirt") == "overshirt jacket"
    assert lb.garment("Paxton velvet slipper") == "slippers"
    assert lb.garment("Steel analogue watch") == "watch"


def test_sheet_items_add_only_basics_in_photo(project):
    p = lb.Project(project)
    ca1, fe1 = p.outfits
    assert p.sheet_items(ca1) == [1, 2, 3]
    assert p.sheet_items(fe1) == [1, 5, 3]
    assert p.hides_basics(ca1) and not p.hides_basics(fe1)


def test_edit_prompt_lists_panels_and_rules(project):
    cfg = json.loads((project / "lookbook.json").read_text())
    cfg["rules"] = ["Every top has sleeves."]
    cfg["base_note"] = "The slippers are replaced by the shoes."
    (project / "lookbook.json").write_text(json.dumps(cfg))
    p = lb.Project(project)
    ca1, fe1 = p.outfits
    text = lb.edit_prompt(p, ca1, "front", project / "tryon/CA1_front.png")
    assert "- Panel 3: the trainers — Beta Leather trainers, colour white." in text
    assert "has sleeves" in text and "slippers are replaced" in text
    assert lb.NO_OUTER in text
    assert str(project / "tryon/CA1_front.png") in text
    fe = lb.edit_prompt(p, fe1, "threequarter", project / "x.png")
    assert lb.NO_OUTER not in fe
    assert "tights from the product sheet" in fe
    assert "three-quarter turn" in fe


def test_problems_reports_bad_data(project):
    outfits = json.loads((project / "data/outfits.json").read_text())
    outfits.append(
        {"id": "X_1", "cat": "Nope", "name": "n", "items": [99], "why": "w", "styling": "s"}
    )
    outfits.append(dict(outfits[0]))
    (project / "data/outfits.json").write_text(json.dumps(outfits))
    found = lb.problems(lb.Project(project))
    joined = "\n".join(found)
    assert "item 99 is missing" in joined
    assert "category 'Nope'" in joined
    assert "must not contain '_'" in joined
    assert "CA1: duplicate id" in joined
    assert "photos/face.jpg is missing" in joined


def test_payload_totals_basics_and_links(project):
    payload = lb.build_payload(lb.Project(project), with_images=False)
    ca1, fe1 = payload["outfits"]
    assert ca1["total"] == 109.94
    assert fe1["total"] == 148.98
    assert ca1["items"][0]["url"] == "https://en.zalando.de/slug-1.html"
    caps = payload["basics"]["capsule"]
    assert caps == {"outfits": 1, "count": 4, "sum": 347.94}
    assert payload["config"]["slug"] == "sam-s-lookbook-winter"
    assert payload["basics"]["photo"] is None


def test_render_escapes_script_end(project):
    p = lb.Project(project)
    payload = lb.build_payload(p, with_images=False)
    payload["outfits"][0]["why"] = "</script><b>x"
    html = lb.render(payload)
    assert "/*__DATA__*/" not in html
    assert "</script><b>" not in html
    assert '"slug": "sam-s-lookbook-winter"' in html


def test_jobs_cover_every_pose(project):
    assert lb.Project(project).jobs({"FE1"}) == ["FE1_front", "FE1_threequarter"]


def test_ratings_import(project, tmp_path_factory, capsys):
    export = {
        "schema": "lookbook-ratings/1",
        "slug": "sam-s-lookbook-winter",
        "round": 1,
        "outfits": {
            "CA1": {"cat": "Casual", "name": "Olive", "rating": 2, "fav": False, "note": ""},
            "FE1": {"cat": "Festive", "name": "Night", "rating": 5, "fav": True, "note": "Love it"},
        },
    }
    f = tmp_path_factory.mktemp("dl") / "ratings.json"
    f.write_text(json.dumps(export))
    lb.main(["ratings", str(project), str(f)])
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("FE1") and "Love it" in out[0]
    assert (project / "data/ratings/round1.json").exists()


def test_ratings_rejects_other_files(project, tmp_path_factory):
    f = tmp_path_factory.mktemp("dl") / "x.json"
    f.write_text("{}")
    with pytest.raises(SystemExit, match="not a lookbook ratings export"):
        lb.main(["ratings", str(project), str(f)])


def test_hidden_basics_outfit_shows_everything_but_stays_off_the_dashboard(project):
    outfits = json.loads((project / "data/outfits.json").read_text())
    outfits.append(
        {
            "id": "BASICS",
            "items": [1, 2],
            "styling": "Jacket worn open.",
            "hidden": True,
            "show_basics": True,
        }
    )
    (project / "data/outfits.json").write_text(json.dumps(outfits))
    p = lb.Project(project)
    hidden = p.outfits[-1]
    assert p.sheet_items(hidden) == [1, 2, 4, 3]
    assert not p.hides_basics(hidden)
    assert lb.NO_OUTER not in lb.edit_prompt(p, hidden, "front", project / "x.png")
    assert not [x for x in lb.problems(p) if "BASICS" in x]
    payload = lb.build_payload(p, with_images=False)
    assert [o["id"] for o in payload["outfits"]] == ["CA1", "FE1"]
    assert payload["basics"]["capsule"]["outfits"] == 1


def test_tryon_without_pending_list_explains(project, monkeypatch):
    monkeypatch.setattr(lb.shutil, "which", lambda _: "/usr/bin/codex")
    with pytest.raises(SystemExit, match="Run `prompts` first"):
        lb.main(["tryon", str(project)])


def write_json(path, data):
    path.write_text(json.dumps(data))


def test_image_size_follows_exif_orientation(monkeypatch):
    seen = []

    def fake_run(cmd):
        seen.append(cmd)
        return lb.subprocess.CompletedProcess(cmd, 0, stdout="300 400", stderr="")

    monkeypatch.setattr(lb, "run", fake_run)
    assert lb.image_size(Path("x.jpg")) == (300, 400)
    assert "-auto-orient" in seen[0]


def test_sheet_is_rebuilt_when_items_change(project, monkeypatch):
    builds = []

    def fake_run(cmd):
        builds.append(cmd)
        Path(cmd[-1]).write_bytes(b"sheet")
        return lb.subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(lb, "run", fake_run)
    for iid in ("1", "2", "3", "4", "5"):
        (project / "products" / f"{iid}.jpg").write_bytes(b"img")
    p = lb.Project(project)
    fe1 = p.outfits[1]
    lb.build_sheet(p, fe1)
    lb.build_sheet(p, fe1)
    assert len(builds) == 1
    lb.build_sheet(p, {**fe1, "items": [1, 2, 3]})
    assert len(builds) == 2


def test_jobs_split_on_first_underscore(project, monkeypatch):
    cfg = json.loads((project / "lookbook.json").read_text())
    cfg["poses"] = {"side_view": "They stand side on."}
    write_json(project / "lookbook.json", cfg)
    (project / "prompts" / "CA1_side_view.txt").write_text("prompt")
    seen = []
    monkeypatch.setattr(lb.subprocess, "run", lambda cmd, **kw: seen.append(cmd))
    p = lb.Project(project)
    assert lb.codex_job(p, "CA1_side_view").startswith("MISSING")
    assert str(project / "photos" / "side_view.jpg") in seen[0]
    assert str(project / "sheets" / "CA1.jpg") in seen[0]


def test_tryon_and_reject_refuse_unknown_job_ids(project, monkeypatch):
    monkeypatch.setattr(lb.shutil, "which", lambda _: "/usr/bin/codex")
    outfits = json.loads((project / "data/outfits.json").read_text())
    write_json(project / "data/outfits.json", [*outfits, {"items": [1]}])
    with pytest.raises(SystemExit, match="unknown job ids: CA1"):
        lb.main(["tryon", str(project), "CA1"])
    with pytest.raises(SystemExit, match="unknown job ids: SC9_front"):
        lb.main(["reject", str(project), "SC9_front"])


def test_prompts_for_some_ids_keep_other_pending_jobs(project, monkeypatch):
    monkeypatch.setattr(lb, "build_sheet", lambda p, o: None)
    lb.main(["prompts", str(project), "FE1"])
    pending = (project / "prompts" / "pending.txt").read_text().split()
    assert pending == ["CA1_front", "CA1_threequarter", "FE1_front", "FE1_threequarter"]
    assert not (project / "prompts" / "CA1_front.txt").exists()
    with pytest.raises(SystemExit, match="no outfit with id SC9"):
        lb.main(["prompts", str(project), "SC9"])


def test_outfit_with_its_own_jacket_keeps_it(project):
    p = lb.Project(project)
    own = {**p.outfits[0], "items": [4, 2]}
    text = lb.edit_prompt(p, own, "front", project / "x.png")
    assert lb.NO_OTHER_OUTER in text and lb.NO_OUTER not in text


def test_suit_counts_as_its_own_jacket(project):
    with open(project / "data/items.tsv", "a") as f:
        f.write("\t".join(["6", "Delta", "Wool suit", "navy", "299", "slug-6.html", ""]) + "\n")
    p = lb.Project(project)
    suit = {**p.outfits[0], "items": [6, 2]}
    text = lb.edit_prompt(p, suit, "front", project / "x.png")
    assert lb.NO_OTHER_OUTER in text and lb.NO_OUTER not in text


def test_failed_download_leaves_no_file(project, monkeypatch):
    rows = (project / "data/items.tsv").read_text().splitlines()
    rows[1] = rows[1] + "abc.jpg"
    (project / "data/items.tsv").write_text("\n".join(rows) + "\n")

    def boom(*a, **kw):
        raise lb.urllib.error.URLError("offline")

    monkeypatch.setattr(lb.urllib.request, "urlopen", boom)
    with pytest.raises(SystemExit, match="could not download items: 1"):
        lb.main(["images", str(project)])
    assert not list((project / "products").iterdir())


def test_problems_checks_rules_palette_and_tolerates_bad_outfits(project, capsys):
    cfg = json.loads((project / "lookbook.json").read_text())
    cfg["rules"] = "Every top has sleeves."
    write_json(project / "lookbook.json", cfg)
    write_json(project / "data/palette.json", {"best": [{"name": "Olive"}]})
    write_json(project / "data/outfits.json", [{"id": "CA1"}])
    with pytest.raises(SystemExit):
        lb.main(["check", str(project)])
    out = capsys.readouterr().out
    assert "'rules' must be a list" in out
    assert "'Olive' needs a hex colour" in out
    assert "CA1: missing 'items'" in out


def test_string_and_number_ids_are_the_same_item(project):
    p = lb.Project(project)
    assert p.sheet_items({**p.outfits[0], "items": ["1", "3"]}) == ["1", "3"]


def test_invalid_json_names_the_file(project):
    (project / "data/outfits.json").write_text("[{")
    with pytest.raises(SystemExit, match="data/outfits.json is not valid JSON"):
        lb.main(["check", str(project)])


def test_ratings_without_outfits_are_rejected(project, tmp_path_factory):
    f = tmp_path_factory.mktemp("dl") / "x.json"
    write_json(f, {"schema": "lookbook-ratings/1"})
    with pytest.raises(SystemExit, match="not a lookbook ratings export"):
        lb.main(["ratings", str(project), str(f)])


def test_render_sets_the_page_title(project):
    payload = lb.build_payload(lb.Project(project), with_images=False)
    payload["config"]["title"] = "Sam's <winter> lookbook"
    assert "<title>Sam's &lt;winter&gt; lookbook</title>" in lb.render(payload)


def test_share_strips_the_skeleton_and_lists_every_file(project, tmp_path_factory):
    (project / "web/looks").mkdir(parents=True)
    (project / "web/looks/CA1_front.jpg").write_bytes(b"x")
    (project / "web/items").mkdir()
    (project / "web/items/1.jpg").write_bytes(b"x")
    (project / "dashboard.html").write_text(
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width">\n<title>T</title>\n</head>\n'
        "<body>\n<main>m</main>\n</body>\n</html>\n"
    )
    out = tmp_path_factory.mktemp("share")
    lb.main(["share", str(project), str(out)])
    page = (out / "index.html").read_text()
    assert page.startswith("<title>T</title>")
    for tag in ("<!doctype", "<html", "<head", "<body", "<meta", "</body>"):
        assert tag not in page.lower()
    files = [f["path"] for f in json.loads((out / "files.json").read_text())]
    assert files == ["web/items/1.jpg", "web/looks/CA1_front.jpg"]


def test_share_refuses_a_folder_inside_the_project(project):
    (project / "web").mkdir()
    (project / "dashboard.html").write_text("<title>T</title>")
    with pytest.raises(SystemExit, match="outside the project"):
        lb.main(["share", str(project), str(project / "share")])


def test_items_from_other_shops_keep_their_links(project):
    tsv = project / "data/items.tsv"
    tsv.write_text(
        tsv.read_text()
        + "6\tEdikted\tKnit jumper\tgrey\t40\thttps://edikted.com/products/knit-grey\t"
        + "https://cdn.shopify.com/s/files/knit.jpg\n"
    )
    p = lb.Project(project)
    it = lb.item_payload(p, 6)
    assert it["url"] == "https://edikted.com/products/knit-grey"
    assert it["shop"] == "Edikted"
    assert lb.image_url(p.item(6)) == "https://cdn.shopify.com/s/files/knit.jpg"
    z = lb.item_payload(p, 1)
    assert z["url"] == "https://en.zalando.de/slug-1.html"
    assert z["shop"] == "Zalando"


def test_separate_items_stay_out_of_the_outfit_total(project):
    (project / "data/notes.json").write_text(json.dumps({"3": {"separate": True}}))
    fe1 = next(
        o for o in lb.build_payload(lb.Project(project), False)["outfits"] if o["id"] == "FE1"
    )
    assert fe1["total"] == 59.98
    assert fe1["extra"] == 89.0


def test_layer_adds_one_photo_with_the_layer_on_top(project):
    outfits = json.loads((project / "data/outfits.json").read_text())
    outfits[1]["layer"] = [4]
    outfits[1]["layer_styling"] = "The jacket is worn open."
    (project / "data/outfits.json").write_text(json.dumps(outfits))
    p = lb.Project(project)
    assert p.jobs(["FE1"]) == ["FE1_front", "FE1_threequarter", "FE1_layer"]
    fe1 = p.outfits[1]
    assert p.job_spec("FE1_layer") == (fe1, "front", True)
    plain = lb.edit_prompt(p, fe1, "front", Path("x.png"))
    layered = lb.edit_prompt(p, fe1, "front", Path("x.png"), layered=True)
    assert "Suede jacket" not in plain and lb.NO_OUTER in plain
    assert "Panel 4: the jacket — Beta Suede jacket" in layered
    assert lb.NO_OUTER not in layered and "The jacket is worn open." in layered
    items = next(o for o in lb.build_payload(p, False)["outfits"] if o["id"] == "FE1")["items"]
    assert [i["id"] for i in items] == [1, 5, 3, 4]

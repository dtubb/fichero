"""One prompt builder for every reading path (#8408)."""
from pathlib import Path

from fichero_server.llm import line_reader, re_ask_lines
from fichero_server.llm.reading_prompt import source_hint

SRC = Path(line_reader.__file__).parent


def test_balinese_page_names_the_script_and_old_javanese():
    hint = source_hint("kaw", script="Bali", direction="ltr")
    assert "Balinese script (Bali)" in hint
    assert "Old Javanese" in hint


def test_vertical_direction_and_hand_are_named():
    hint = source_hint("mn", script="Mong", direction="ttb", hand="secretary hand")
    assert "top to bottom" in hint and "secretary hand" in hint


def test_unknown_language_gives_no_hint():
    assert source_hint("und") == "" and source_hint(None) == ""


def test_line_and_re_ask_prompts_use_the_builder():
    assert "Balinese script (Bali)" in line_reader.prompt_for(2, "kaw", script="Bali")
    assert "Balinese script (Bali)" in re_ask_lines._prompt(["a"], "", "kaw", script="Bali")


def test_no_reader_builds_its_own_hint():
    for name in ("line_reader.py", "re_ask_lines.py"):
        assert 'f" (in {language})"' not in (SRC / name).read_text(), name


def test_re_ask_sends_the_script_it_is_given(monkeypatch, tmp_path):
    import asyncio
    from PIL import Image
    from fichero_server import llm

    seen = []

    async def fake_vision(images, prompt, config=None, **_):
        seen.append(prompt)
        return '["x"]'

    monkeypatch.setattr(llm, "vision", fake_vision)
    path = tmp_path / "p.png"
    Image.new("RGB", (50, 50), "white").save(path)
    line = {"id": "a", "text": "t", "polygon": [[0, 0], [40, 0], [40, 20], [0, 20]]}
    asyncio.run(re_ask_lines.re_ask(str(path), [line], "", object(), language="kaw", script="Bali"))
    assert seen and "Balinese script (Bali)" in seen[0]


def test_no_module_builds_a_language_hint_of_its_own():
    import subprocess

    found = subprocess.run(["git", "grep", "-l", "-F", 'f" (in {language})"', "--", "*.py"], cwd=SRC.parent,
                           capture_output=True, text=True).stdout.split()
    assert found == []


def test_a_line_reading_run_records_the_prompt_it_used(monkeypatch, tmp_path):
    import asyncio

    from PIL import Image
    from fichero_server import llm
    from fichero_server.llm import LLMConfig
    from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryLevel, OCRGeometryResult

    page = tmp_path / "page.png"
    Image.new("RGB", (400, 300), (255, 255, 255)).save(page)
    box = OCRGeometryBox(text="", bbox=[0.0, 0.0, 0.5, 0.1], level=OCRGeometryLevel.LINE, provider="kraken", model="m",
                         source="working-pass",
                         metadata={"segment_id": "s0", "polygon_px": [[0, 0], [100, 0], [100, 20], [0, 20]],
                                   "baseline_px": [[0, 15], [100, 15]], "pixel_frame": {"width": 400, "height": 300}})
    geometry = OCRGeometryResult(text="", provider="kraken", model="m", boxes=[box], source="working-pass", metadata={})

    async def model(images, prompt, config, **_):
        return '["x"]'

    monkeypatch.setattr(llm, "vision", model)
    done = asyncio.run(line_reader.read_lines(str(page), geometry, LLMConfig(provider="openrouter", model="x"),
                                              language="kaw", script="Bali"))
    prompts = done.metadata["reading_prompts"]
    assert len(prompts) == 1 and "Balinese script (Bali)" in prompts[0]


def test_a_language_with_a_review_profile_carries_its_reading_guide():
    from fichero_server.llm.reading_prompt import reading_guide

    assert "right to left" in line_reader.prompt_for(1, "arc", script="Syrc")
    assert reading_guide("arc", "Syrc") and reading_guide("kaw", "Bali") == ""


def test_image_detail_is_set_per_provider():
    from fichero_server.llm.vision_call import image_part

    assert image_part("data:x", "openai")["image_url"] == {"url": "data:x", "detail": "high"}
    assert image_part("data:x", "openrouter")["image_url"]["detail"] == "high"
    assert image_part("data:x", "anthropic")["image_url"] == {"url": "data:x"}
    assert image_part("data:x", None)["image_url"] == {"url": "data:x"}


def test_no_vision_call_builds_its_own_image_part():
    root = SRC.parent
    own = [str(p.relative_to(root)) for p in (SRC).glob("*.py")
           if p.name != "vision_call.py" and '{"type": "image_url", "image_url": {"url": ' in p.read_text()]
    assert own == []


def test_a_whole_page_prompt_ends_with_the_pages_source_note(monkeypatch):
    from types import SimpleNamespace

    from fichero_server.db import db_manager
    from fichero_server.llm import language_policy
    from fichero_server.workflows.tools import page_source as vision_base

    monkeypatch.setattr(db_manager, "get_database", lambda _p: SimpleNamespace(get=lambda _m, _i: object()))
    monkeypatch.setattr(language_policy, "read_document_language",
                        lambda _d: SimpleNamespace(is_known=True, language="kaw"))
    monkeypatch.setattr(vision_base, "page_reading_source", lambda _l, _d: {"script": "Bali", "direction": "ltr"})
    note = vision_base.page_source_note("lib", "doc")
    assert "Balinese script (Bali)" in note and "Old Javanese" in note
    monkeypatch.setattr(language_policy, "read_document_language",
                        lambda _d: SimpleNamespace(is_known=False, language="und"))
    assert vision_base.page_source_note("lib", "doc") == ""

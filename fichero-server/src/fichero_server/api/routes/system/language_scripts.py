"""The script map's route (`languages.script-map`, #8431): every script a language is written in, each with its Unicode
ranges and font. Registered under the `/api/recipes` prefix and tag, beside `/recipes/languages`; its own module
because `recipes.py` is at its size baseline."""

from __future__ import annotations

from fastapi import APIRouter, Path
from pydantic import BaseModel, Field

router = APIRouter(prefix="/recipes")


class ScriptEntry(BaseModel):
    code: str = Field(description="ISO 15924 code")
    name: str
    ranges: list[list[int]] = Field(description="Unicode code point ranges [low, high], inclusive (Scripts.txt)")
    font: str | None = Field(description="the font the engine draws the script in (`script_facts`); null when the system font does")


class LanguageScripts(BaseModel):
    language: str
    scripts: list[ScriptEntry] = Field(description="every script the language is written in, the usual one first")


@router.get("/languages/{tag}/scripts", response_model=LanguageScripts)
async def language_scripts(tag: str = Path(max_length=35, pattern=r"^[A-Za-z0-9-]+$")) -> LanguageScripts:
    """Every script a language is written in, each with its Unicode ranges and font, from Unicode Scripts.txt
    and CLDR (`languages.script-map`, #8431)."""
    from fichero_server.recipes.script_map import scripts_for_language

    return LanguageScripts(language=tag, scripts=[ScriptEntry(**s) for s in scripts_for_language(tag)])

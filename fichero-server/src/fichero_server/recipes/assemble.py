"""Assembling a recipe from the setup answers and the model cards, by rule.

`source/models-chains-and-projects.md` sections 6, 7b and 8: `source.onboard.deterministic-recipe`,
`source.onboard.purpose-sets-layers`, `source.onboard.material-any-mix`, `source.onboard.says-no-model`,
`source.recipe.volume-rule`, `source.recipe.embedder-by-language`.
A pure function: the same answers and the same cards always give the same recipe, and every choice
names the facts it rests on. A language model never decides anything here; it may only have filled
in a card earlier, for a person to confirm.
"""
from __future__ import annotations

import copy

from dataclasses import dataclass, field
from typing import Any

from fichero_server.finddocs import AUTO_ACCEPT_ABOVE
from fichero_server.recipes.coverage_band import BAND_ORDER

_TRANSCRIBE = ("find-lines", "read-a-line", "correct")

#: Purpose -> the jobs it runs (section 7b, screen 2). A project ticks any combination; its recipe is
#: the union of their jobs, each once, in `STEP_ORDER`. "Not sure yet" and "decipher" run nothing by
#: themselves: their tools are offered instead (handled by setup, not here). Two rows go beyond the
#: spec's table so the recipe check passes: dates need names (`work-out-dates` takes mentions), so
#: Catalogue finds names; a table's cells are read line by line, so Tables finds lines.
PURPOSE_STEPS: dict[str, tuple[str, ...]] = {
    "transcribe": _TRANSCRIBE,
    "entities": (*_TRANSCRIBE, "find-names-tag-words"),
    "search": (*_TRANSCRIBE, "make-a-vector"),
    "statements": (*_TRANSCRIBE, "find-names-tag-words", "find-statements"),
    "knowledge-graph": (*_TRANSCRIBE, "find-names-tag-words", "work-out-dates", "find-statements",
                        "link-to-authorities", "make-a-vector"),
    "map-places": (*_TRANSCRIBE, "find-names-tag-words", "place-in-a-gazetteer"),
    "translate-normalise": (*_TRANSCRIBE, "translate-transliterate-normalise"),
    "quotations": (*_TRANSCRIBE, "pull-out-passages"),
    "catalogue": (*_TRANSCRIBE, "find-names-tag-words", "work-out-dates", "describe-for-the-catalogue"),
    "tables": ("find-regions", "find-lines", "find-a-tables-cells", "read-a-line", "extract-to-a-table"),
    "edit-corpus": ("find-lines", "read-a-line"),
    "decipher": (),
    "not-sure": (),
}

#: How setup offers each purpose: its label and one sentence, in the order setup lists them. One list, read
#: by setup, the Inspector and the manual (`source.onboard.purpose-first`). The order and grouping were ruled
#: by the maintainer 2026-10-09 (#5625, `source.onboard.purposes-grouped`): Transcribe, with Search under it;
#: Translate after; the Knowledge graph with Entities and Statements as its options below it.
PURPOSES: dict[str, tuple[str, str]] = {
    "transcribe": ("Transcribe", "Read every page into text you can correct."),
    "search": ("Search", "Make the text searchable by meaning, not only by its words."),
    "translate-normalise": ("Translate or normalise",
                            "Transcribe, then translate, transliterate or normalise the spelling."),
    "knowledge-graph": ("Knowledge graph",
                        "Everything below, with dates and links to authorities, joined into one graph you can "
                        "question and search."),
    "entities": ("Entities", "Find the people, places and things named in the text."),
    "statements": ("Statements", "Find who did what to whom, each tied to its line."),
    "map-places": ("Map places", "Find the places in the text and put them on a map."),
    "quotations": ("Gather quotations", "Transcribe, then pull out the passages you are looking for."),
    "catalogue": ("Catalogue my sources", "Transcribe, then describe each source for the catalogue."),
    "tables": ("Tables and forms", "Find each table's cells, read them, and gather the rows into a table."),
    "edit-corpus": ("Edit a corpus", "Lines and readings to edit by hand; nothing runs by itself after."),
    "decipher": ("Decipher a script", "Tools for signs not yet read; nothing runs by itself."),
    "not-sure": ("Not sure yet", "Import first; the tools are offered when you want them."),
}
assert set(PURPOSES) == set(PURPOSE_STEPS)
#: A purpose shown as an option under another (#5625): still a purpose of its own, ticked on its own, but listed
#: indented below its parent. Where the parent's jobs hold all of the option's, ticking the parent includes it.
PURPOSE_PARENT: dict[str, str] = {"search": "transcribe", "entities": "knowledge-graph",
                                  "statements": "knowledge-graph"}
assert all(c in PURPOSES and p in PURPOSES and list(PURPOSES).index(p) < list(PURPOSES).index(c)
           for c, p in PURPOSE_PARENT.items())
#: Purposes that offer tools rather than running by themselves after Start (section 7b, screen 7).
TOOL_PURPOSES = frozenset({"edit-corpus", "decipher", "not-sure"})
#: The kinds of material setup offers as checkboxes, in the order the default reader is taken from.
#: "text" is material that is already text (Markdown, plain text, Word, a PDF with a text layer, notes from a
#: note-taking app): nothing reads it (`source.recipe.text-material-is-not-read`, #5553).
MATERIALS: tuple[str, ...] = ("handwriting", "print", "typescript", "text")
#: Apple Vision as a line finder only (`source.recipe.apple-finds-lines-on-print`): the card's pin, and the
#: materials whose Find lines step it takes.
APPLE_LINES_PIN = {"builtin": "apple-vision-lines"}
APPLE_LINES_MATERIALS = ("print", "typescript")
#: The materials a reader reads (a reading step gets one reader per kind ticked).
READ_MATERIALS: tuple[str, ...] = tuple(m for m in MATERIALS if m != "text")
#: The jobs that make a page's text from its picture: a project whose material is all text runs none of them, and
#: its plan starts at what was ticked after reading (search, names, ...) (#5553).
READING_THE_PICTURE = frozenset({"split-pages", "prepare-the-image", "find-the-script", "find-regions", "find-lines", "put-in-order",
                                 "leave-out", "refine-shapes", "find-signs", "find-a-tables-cells", "read-a-line", "read-a-page",
                                 "tie-text-to-lines", "correct", "find-where-readers-disagree", "train-a-model"})
#: Jobs that read the material: they get one reader per kind of material ticked.
READING_JOBS = frozenset({"read-a-line", "read-a-page"})
#: Finding the documents in a box of loose pages, after reading (`finddocs.recipe-step`, #5550).
FIND_DOCUMENTS = "find-documents-in-a-folder"
#: Preparing faded pages (their contrast raised on a new rendition) before lines, where the sample shows them
#: (`source.onboard.auto.prepare-damaged-images`, #5580).
PREPARE = "prepare-the-image"
#: Steps Fichero carries out itself, with no model to choose (`source.recipe.fichero-does-it-steps`, #5619): the
#: built-in each runs and why, in words. The Start plan runs them as their shipped workflows (`start.py`).
FICHERO_DOES_IT: dict[str, tuple[dict[str, str], tuple[str, ...]]] = {
    "split-pages": ({"builtin": "page-splitter"},
                    ("Fichero's page splitter: finds the document in each photograph with Apple Vision and cuts an "
                     "open spread at its gutter, on this Mac, free",
                     "a closed notebook or a single page is kept whole; an unclear gutter is proposed, never cut")),
    "leave-out": ({"builtin": "leave-out-rules"},
                  ("Fichero's rules mark what is not writing as left out before Read: specks, anything off the page, "
                   "damage that only looks like ink; on this Mac, free, and nothing is deleted",)),
    "check-the-script": ({"builtin": "script-sanity"},
                         ("Fichero's rules flag the characters a reader drifted out of the page's script, on this Mac, "
                          "free; nothing is corrected",)),
    "work-out-dates": ({"builtin": "date-rules"},
                       ("Fichero's date rules read the dates the names step found, on this Mac, free",)),
}

#: Jobs whose model must know the project's language (section 8, rule 3).
READ_JOBS = frozenset({"read-a-line", "read-a-page"})
LANGUAGE_JOBS = frozenset({"correct", "translate-transliterate-normalise", "find-names-tag-words",
                           "find-statements", "make-a-vector"})
#: Of those, the ones where a model that lacks the language would rewrite it into another.
REWRITING_JOBS = frozenset({"correct", "translate-transliterate-normalise"})
#: Volume above which training is offered from the start (section 8, the volume rule).
TRAIN_OFFERED_FROM_PAGES = 5_000
#: Corrected lines a train step waits for before it is offered (its `offered_when`).
TRAIN_OFFERED_FROM_LINES = 2_000
#: The same, for a read step that starts from a pretrained base reader (`hands.adapter.per-hand-on-the-measured-base`).
TRAIN_OFFERED_FROM_LINES_WITH_BASE = 250
#: Memory left for macOS, the app and the engine when a model is resident (the 8 GB Air taught us).
MEMORY_HEADROOM_GB = 2.0


#: Every registered job, in the order a recipe runs them (the registry's step order): a ticked
#: purpose's jobs, and any job ticked on its own, are sorted by it. A test pins that it covers the
#: whole job registry, so a new job cannot be ticked without a place in the order.
STEP_ORDER: tuple[str, ...] = (
    "split-pages", "prepare-the-image", "find-the-script", "find-regions", "find-lines",
    "put-in-order", "refine-shapes", "leave-out", "find-signs", "find-a-tables-cells", "read-a-line", "read-a-page",
    "tie-text-to-lines", "transcribe-speech", "correct", "find-where-readers-disagree", "check-the-script", "trace-a-drawing",
    "identify-signs",
    "translate-transliterate-normalise", "split-into-entries", "find-names-tag-words", "work-out-dates",
    # Organise reads the names and dates found (ruled 2026-10-10): parties group the documents, dates order them.
    "find-documents-in-a-folder",
    "find-statements", "link-to-authorities", "place-in-a-gazetteer", "pull-out-passages",
    "extract-to-a-table", "make-a-vector", "train-a-model", "check",
    # The last of the work steps, but before the exports: a kept export and the site carry this run's descriptions.
    "describe-for-the-catalogue",
    "export", "publish",
)
assert all(list(s) == sorted(s, key=STEP_ORDER.index) for s in PURPOSE_STEPS.values())
#: The jobs a layer added later can turn on (`source.onboard.add-layer`), in order.
LAYER_STEPS: tuple[str, ...] = ("find-lines", "read-a-line", "correct", "find-names-tag-words", "work-out-dates",
                                "find-statements", "place-in-a-gazetteer", "make-a-vector", "publish")


def purpose_jobs(purposes) -> list[str]:
    """The union of these purposes' jobs, each once, in step order (`source.onboard.purpose-sets-layers`)."""
    return sorted({j for p in purposes for j in PURPOSE_STEPS.get(p, ())}, key=STEP_ORDER.index)


def layer_jobs(layer: str) -> tuple[str, ...]:
    """The jobs a layer turns on, in order: the assembled jobs whose registry entry names that layer, and that
    Start can run (#5574)."""
    from fichero_server.recipes.jobs import get_job
    from fichero_server.recipes.start import start_runs

    return tuple(j for j in LAYER_STEPS if (job := get_job(j)) is not None and job.layer == layer and start_runs(j))


def addable_layers() -> list[str]:
    """The layers a project can add later: those the rules can assemble a step for that Start can run."""
    from fichero_server.recipes.jobs import get_job
    from fichero_server.recipes.start import start_runs

    return list(dict.fromkeys(get_job(j).layer for j in LAYER_STEPS if start_runs(j)))


@dataclass(frozen=True)
class Measurement:
    """A reader's error measured on the test corpus for one script (and material, None: any): the CER as a
    fraction, the date measured and the number of ground-truth pages (`readers.catalogue.measured-per-script`)."""

    script: str
    material: str | None
    cer: float
    date: str
    pages: int


#: A best measured reader worse than this is not usable; the plan says so and offers training first.
NOT_USABLE_CER = 0.30


@dataclass(frozen=True)
class Card:
    """The facts on a model card that the rules read (`source.model.*`)."""

    id: str
    pin: dict[str, Any]
    jobs: frozenset[str]
    scripts: frozenset[str] | None          # None: any script (a finder that does not read text)
    languages: frozenset[str] | None        # None: language-independent
    material: frozenset[str]                # handwriting, print, typescript
    runs_on: str = "this-mac"               # this-mac | cloud:<provider> | cluster | gpu-service
    open_licence: bool = True
    cost_per_page: float = 0.0
    pages_per_hour: float = 0.0
    carbon_g_per_page: float | None = None
    trainable: bool = False
    size_gb: float = 0.0
    memory_gb: float = 0.0
    cer_measured_here: float | None = None
    cer_published: float | None = None
    #: Errors measured per script and material on the test corpus; read before `cer_published`.
    measured: tuple[Measurement, ...] = ()
    licence: str = ""
    note: str = ""
    #: The name a model row shows (`source.find.model-row-words`); empty: derived from the note (`discovery.short_name`).
    short_name: str = ""
    #: The years the reader was made for (its card's `period: [from, to]`), None when it states none (#5516).
    period: tuple[int, int] | None = None
    #: The scripts whose handwriting it reads, where that is narrower than `scripts` (None: all of `scripts`): Apple
    #: Vision reads Latin handwriting and only prints the others (#5715).
    handwriting_scripts: frozenset[str] | None = None
    #: The most lines the model is asked to read in one request (its card's `lines_per_request`), None: the default
    #: (`line_reader.LINES_PER_CALL`). A request never exceeds it (#5722).
    lines_per_request: int | None = None
    #: What using it costs, in words ("Free, on this Mac"; a cloud model: billed by its provider) and the page of its own source
    #: (`models.cards.richer-and-more`); empty where nothing states them.
    cost: str = ""
    source_url: str = ""
    #: False when the card's runtime is not in this build (its seed row says `runs_here: false`): never a
    #: candidate for the recipe, but the bake-off names it (Tesseract, `source.onboard.bakeoff-tesseract-baseline`).
    runs_here: bool = True
    #: Where the card came from (#5519): `shipped` (the seed), `installed` (made from an installed model's
    #: own metadata, `made_from: metadata`), `kraken-repository` (its record in Kraken's repository on
    #: Zenodo) or `hugging-face` (a Hub search result).
    source: str = "shipped"
    #: Why discovery offers it, in words: what was found where, and what its record states.
    offered_because: str = ""
    #: Made from the vendored price list (a frontier model a key serves), not a model the person saved (#6120).
    from_catalogue: bool = False
    #: Why Fichero cannot run it yet, in words, when `runs_here` is False ("a TrOCR model: no TrOCR runtime in this
    #: build"); the finder shows it so a person sees what exists, the rules never choose it (#5660 item 3).
    cannot_run_because: str = ""
    #: Offered to a person by the finder, never chosen by the rules by themselves (#5660 item 4: Apple Intelligence,
    #: a catalogue text model still to download, a cloud model): the finder gives it no rule rank, so a model the
    #: person already has keeps rank 1 (`source.recipe.local-text-models-are-cards`).
    offered_only: bool = False
    #: Materials the card is offered for as a candidate to compare beside the rules' choice, where `material` refuses it: never the
    #: rules' default and given no rank (Apple Vision's lines on handwriting, `wide.faded.segmenter-choices-named`, #6271).
    compare_on: frozenset[str] = frozenset()
    #: A frontier cloud model counted as multilingual (#5718): not refused a rewrite for a language it does not list.
    multilingual: bool = False
    #: Whether its model is already on this Mac (#5583): True or False for a model a person downloads before
    #: Start (an MLX model in this Mac's store), None where that does not apply (a Kraken reader the run fetches,
    #: a built-in, a cloud model). A model already here wins over one to download (`_rank_key`).
    installed: bool | None = None
    #: The characters a codec-driven reader (Kraken, Tesseract) can write, None where it is not judged on a character set
    #: (`recipes/coverage_band.py`).
    charset: frozenset[str] | None = None
    #: The coverage band for the project's languages and scripts (covered, unknown, poor), where it came from
    #: (loove, character-set, heuristic) and in words; set by `coverage_band.with_coverage` (#4948).
    coverage: str = "unknown"
    coverage_source: str = "heuristic"
    coverage_words: str = ""

    def __post_init__(self) -> None:
        # A card that lists a language also covers the languages written as it (a Syriac reader reads Classical
        # Syriac): one place, so every rule that compares languages agrees (#5595).
        if self.languages is not None:
            from fichero_server.recipes.names import languages_covered

            object.__setattr__(self, "languages", languages_covered(self.languages))

    @property
    def local(self) -> bool:
        return self.runs_on == "this-mac"


@dataclass(frozen=True)
class Answers:
    """Setup's answers as the rules read them. `purposes` and `materials` are lists (section 7b);
    `purpose` and `material` are the single answers of a project saved before 2026-10-05 and read
    as a list of one."""

    purpose: str = ""
    languages: frozenset[str] = frozenset()
    scripts: frozenset[str] = frozenset()
    material: str = ""
    pages: int = 0
    cloud_allowed: bool = False
    mac_memory_gb: float = 16.0
    #: Layers the person added beyond the purposes' (`source.onboard.add-layer`).
    layers: frozenset[str] = frozenset()
    purposes: tuple[str, ...] = ()
    materials: tuple[str, ...] = ()
    #: Jobs ticked on their own, beyond the purposes' (section 7b: every job is a checkbox).
    jobs: tuple[str, ...] = ()
    #: Steps the person took out of the plan on Ready (#5627, `source.onboard.plan-editable`), by job: never
    #: proposed again while they stay out, unless a step left in needs what one gives (then it stays, saying so).
    removed_jobs: tuple[str, ...] = ()
    #: The material is loose pages (a box or bundle not yet sorted into documents): a recipe that reads them
    #: then finds the documents among them (`finddocs.recipe-step`, #5550).
    loose_pages: bool = False
    #: When the material was written, as typed (`answers.period`): the rules read its years (#5516).
    period: str = ""
    #: The project's sample shows faded pages (`recipes/prepare.sample_shows_faded`): a recipe that lines or reads
    #: them prepares them first (#5580).
    faded_pages: bool = False
    #: The person said the pages are photographs (#5390): split the pages and prepare the images first. Asked, never guessed.
    photographs: bool = False
    #: The answers under a purpose (`answers.job_answers`): which kinds of names, which gazetteer, how far to
    #: normalise; each reaches the setting of the step it configures (`start.JOB_ANSWER_SETTINGS`, #5478).
    job_answers: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)
    #: The model this engine's search embeds with (its one embedding space); the search step names it where its
    #: card fits (#5574). Empty: no preference.
    search_embedder: str = ""
    #: The characters the project's ground truth uses (`recipes/glyphs.py`, when built): a codec is judged against them.
    glyphs: frozenset[str] = frozenset()
    #: The cloud providers with a key set here (`derived._providers_with_keys`): only their models are offered as a
    #: way to turn a step on (#5677, ruled Q3 2026-10-17). Names only, never the keys.
    cloud_keys: tuple[str, ...] = ()
    #: The CER difference inside which two readers measured on the person's pages tie (`source.train.noise-band-per-
    #: project`, #5692): the project's own once an evaluation measured it, else one point.
    noise_band: float = 0.01

    def __post_init__(self) -> None:
        # In the order setup offers them, so the same purposes ticked in any order give the same recipe.
        given = {*self.purposes, *((self.purpose,) if self.purpose else ())}
        purposes = tuple(p for p in PURPOSES if p in given) + tuple(sorted(given - set(PURPOSES)))
        materials = tuple(m for m in MATERIALS if m in {*self.materials, self.material}) or ("handwriting",)
        object.__setattr__(self, "purposes", purposes)
        object.__setattr__(self, "materials", materials)
        object.__setattr__(self, "purpose", purposes[0] if len(purposes) == 1 else "")
        object.__setattr__(self, "material", materials[0])


@dataclass
class Choice:
    job: str
    card: Card | None
    reasons: list[str] = field(default_factory=list)
    gap: str | None = None
    problem: dict[str, Any] | None = None
    #: The other candidates that fit, in rank order: what runs when `card` cannot (`candidates-fallback-chain`).
    chain: list[Card] = field(default_factory=list)
    #: Set where the best reader's measured error is over `NOT_USABLE_CER`: the sentence offering training first.
    train_first: str = ""


#: The hard constraints, in the order they are tried; a refused card names the first it fails. The
#: code is what setup shows (in words, with a fix), the raw reason what the Inspector and log keep.
_CONSTRAINTS = ("no-model-for-job", "no-model-for-script", "no-model-for-language", "no-model-for-language",
                "no-reader-for-material", "licence-not-accepted", "cloud-not-allowed",
                "not-enough-memory")


def needs_permission(card: Card, a: Answers) -> bool:
    """A cloud candidate the project may not use yet: shown greyed, "needs permission", until the person has said
    pages may leave this Mac (`source.onboard.pages-may-leave`, #5768)."""
    return not card.local and card.runs_on.startswith("cloud:") and not a.cloud_allowed


def offered_to_compare(card: Card, material: str) -> bool:
    """True where `material` refuses the card but its `compare_on` offers it as a candidate to compare, never as the default."""
    return material in card.compare_on and bool(card.material) and material not in card.material


#: Nastaliq is never read by a naskh card (`source.recipe.no-other-style-substitute`, #4951): a style apart from its parent.
_OTHER_STYLES = frozenset({"Aran"})


#: Scripts that mark a card as a Japanese or Korean reader: its Han is not Chinese (`no-cross-script-reader`).
_NOT_CHINESE = frozenset({"Hira", "Kana", "Hrkt", "Jpan", "Hang", "Kore"})


def _card_covers(card: Card, script: str) -> bool:
    """Whether a card states `script`, its parent, or (for Latin) Fraktur."""
    assert card.scripts is not None
    if script in card.scripts:
        return True
    if script == "Latn":
        return "Latf" in card.scripts
    if script in _OTHER_STYLES or _PARENT.get(script) not in card.scripts:
        return False
    return not (script in {"Hans", "Hant"} and card.scripts & _NOT_CHINESE)


def _refusal(job: str, card: Card, a: Answers, material: str) -> tuple[str, str] | None:
    """(code, raw reason) for why `card` cannot do `job` for this project, or None if it may."""
    if job not in card.jobs:
        return "no-model-for-job", "its card does not name this job"
    # A variant is read by its parent's card (Traditional Han by Han, nastaliq by Arabic, Estrangela by Syriac, Fraktur
    # and Gaelic type by Latin), the exact one ranking first; a Latin project also takes a Fraktur card (#6733). Han
    # variants stay apart from Japanese (`no-cross-script-reader`: a Japanese card never reads Chinese).
    if card.scripts is not None and not all(_card_covers(card, x) for x in a.scripts):
        return "no-model-for-script", "its card does not cover the project's script"
    from fichero_server.recipes.coverage_band import cannot_write

    if cannot_write(card, a):
        return "cannot-write-characters", "its codec writes none of the characters this project's script uses"
    if job in LANGUAGE_JOBS and card.languages is not None and not (a.languages <= card.languages):
        return "no-model-for-language", "its card does not list the project's language"
    if job in REWRITING_JOBS and card.languages is None and not card.multilingual:
        return "no-model-for-language", "a model that does not list the language would rewrite it into one it knows"
    if material == "handwriting" and card.material and "handwriting" not in card.material:
        return "no-reader-for-material", "it is made for print or typescript, never handwriting"
    if (material == "handwriting" and card.handwriting_scripts is not None
            and not (a.scripts <= card.handwriting_scripts)):
        return "no-reader-for-material", "it reads this script printed, never handwritten"
    # A period is never a refusal: another period, or none stated, only lowers the rank (`_period_rank`, ruled 2026-10-17).
    if not card.open_licence:
        return "licence-not-accepted", _licence_words(card.licence)
    if needs_permission(card, a):
        return "cloud-not-allowed", "it runs in the cloud and this project keeps pages on this Mac"
    if card.local and card.memory_gb > a.mac_memory_gb - MEMORY_HEADROOM_GB:
        return "not-enough-memory", "this Mac does not have the memory to run it alongside macOS and Fichero"
    return None


def _hard_constraints(job: str, card: Card, a: Answers, material: str | None = None) -> str | None:
    """Why `card` cannot do `job` for this project, or None if it may."""
    refused = _refusal(job, card, a, material or a.material)
    return refused[1] if refused else None


_NOUNS = {"read-a-line": "reading model", "read-a-page": "reading model", "correct": "correcting model",
          "find-lines": "line finder", "find-names-tag-words": "name finder", "make-a-vector": "search model",
          "translate-transliterate-normalise": "translating model"}
#: Each refusal's fixes, the first the one setup offers as its button (`source.onboard.says-no-model`).
_FIXES = {
    "no-model-for-job": ["choose-model"],
    "no-model-for-script": ["download", "choose-cloud", "choose-model"],
    "no-model-for-language": ["download", "choose-cloud", "choose-model"],
    "cannot-write-characters": ["download", "choose-cloud", "choose-model"],
    "no-reader-for-material": ["download", "choose-model"],
    "licence-not-accepted": ["accept-licence", "choose-model"],
    "cloud-not-allowed": ["allow-cloud", "choose-model"],
    "not-enough-memory": ["choose-cloud", "choose-model"],
}

#: What each fix does when the person presses it: (the route the app calls, or "") and (why it cannot act, or ""),
#: exactly one set (`source.onboard.every-setup-button-acts-or-says-why`, #5790; a test fails on a fix in neither).
FIX_ACTIONS: dict[str, tuple[str, str]] = {
    "download": ("POST /api/local-models/download/{model_type}/{model_id:path}", ""),
    "choose-cloud": ("POST /api/recipes/project/steps/use-candidate", ""),
    "choose-model": ("GET /api/recipes/candidates", ""),
    "allow-cloud": ("PUT /api/recipes/project", ""),
    "accept-licence": ("POST /api/recipes/project/steps/use-candidate", ""),
}


def _and(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _sentence(code: str, job: str, a: Answers, material: str) -> str:
    """One sentence a historian reads, built from the rule that refused: names of languages and
    scripts, never a model's id, pin or repository (`source.onboard.never-raw-model-ids`)."""
    from fichero_server.recipes.jobs import get_job
    from fichero_server.recipes.names import language_name, script_name

    known = get_job(job)
    noun = _NOUNS.get(job) or f"model for “{known.name if known else job}”"
    if code == "no-model-for-job":
        return f"Fichero has no {noun} yet."
    if code == "no-model-for-script":
        return f"No {noun} here reads {_and([script_name(s) for s in sorted(a.scripts)])} yet."
    if code == "no-model-for-language":
        return f"No {noun} here knows {_and([language_name(t) for t in sorted(a.languages)])} yet."
    if code == "cannot-write-characters":
        return f"No {noun} here can write {_and([script_name(s) for s in sorted(a.scripts)])} characters yet."
    if code == "no-reader-for-material":
        return f"No {noun} here is made for {material}."
    if code == "licence-not-accepted":
        return f"The {noun} that fits has a licence you have not accepted yet."
    if code == "cloud-not-allowed":
        return f"Only a cloud {noun} fits, and this project keeps its pages on this Mac."
    return f"The {noun} that fits needs more memory than this Mac has."


#: How many nearest readers a "nothing fits" problem names (`source.onboard.nothing-fits-names-nearest`).
NEAREST = 3
#: A script's parent: the script a variant of it is filed under (Fraktur and Gaelic are Latin; Simplified and
#: Traditional Han are Han; the Syriac and Arabic styles their script). ISO 15924 data, not a model's name.
_LATIN_VARIANTS = frozenset({"Latf", "Latg"})
_PARENT = {"Latf": "Latn", "Latg": "Latn", "Hans": "Hani", "Hant": "Hani", "Syre": "Syrc", "Syrj": "Syrc",
           "Syrn": "Syrc", "Aran": "Arab", "Cyrs": "Cyrl"}
#: A script's parts, where ISO 15924 names a whole made of others (Japanese is Han plus the kana).
_PARTS = {"Jpan": frozenset({"Hani", "Hira", "Kana", "Hrkt"}), "Kore": frozenset({"Hang", "Hani"}),
          "Hrkt": frozenset({"Hira", "Kana"})}


def _family(code: str) -> str:
    """The script a code belongs to for "a related script": its parent, else itself."""
    return _PARENT.get(code, code)


def _related_scripts(scripts: frozenset[str]) -> frozenset[str]:
    """The asked scripts with their parents and their parts: what a reader made for them may also state."""
    out = set(scripts) | {_PARENT[s] for s in scripts if s in _PARENT}
    for s in scripts:
        out |= _PARTS.get(s, frozenset())
    return frozenset(out)


def made_for_script(card: Card, a: Answers | None) -> bool:
    """Whether `card` is a reader made for the project's script (`source.recipe.script-reader-first`): it states
    scripts, each the asked one, its parent or one of its parts; it lists the project's languages; and it states
    a published CER. A card trained on many scripts is generic however low its own CER."""
    if a is None or not a.scripts or card.scripts is None or card.cer_published is None:
        return False
    if a.languages and (card.languages is None or not a.languages <= card.languages):
        return False
    return card.scripts <= _related_scripts(a.scripts)


def _name(card: Card) -> str:
    """A card as a person reads it: its note's first clause, short; never its id."""
    words = (card.note or "").strip().split(". ")[0].strip().rstrip(".")
    return words if len(words) <= 60 else words[:57].rstrip() + "…"


def _nearest(job: str, cards: list[Card], a: Answers, material: str) -> list[dict[str, str]]:
    """Up to `NEAREST` refused readers closest to fitting, in words (`source.onboard.nothing-fits-names-nearest`):
    one for the asked script refused for another reason (another material, memory, licence, the cloud), then one
    for a related script (Han for Traditional Han), then one listing the project's language."""
    from fichero_server.recipes.names import language_name, script_name

    families = {_family(s) for s in _related_scripts(a.scripts)}
    ranked: list[tuple[int, tuple, Card, str]] = []
    for card in cards:
        if job not in card.jobs or not card.note or card.scripts is None:
            continue
        refused = _refusal(job, card, a, material)
        if refused is None:
            continue
        if refused[0] != "no-model-for-script":
            why, tier = refused[1], 0
        elif {_family(s) for s in card.scripts} & families:
            if (material == "handwriting" and card.handwriting_scripts is not None
                    and not {_family(s) for s in card.handwriting_scripts} & families):
                continue  # lists the related script for print only: not "nearest" to a handwritten project (#6071)
            # Named by the scripts it states, a whole (Japanese) rather than its parts (Han, kana).
            parts = {p for s in card.scripts for p in _PARTS.get(s, ())}
            shown = sorted(card.scripts - parts)[:2]
            # "Japanese", not "Japanese (alias for Han + Hiragana + Katakana)".
            why, tier = f"reads {_and([script_name(s).split(' (')[0] for s in shown])}, a related script", 1
        elif a.languages and card.languages and a.languages & card.languages:
            why, tier = (f"lists {_and([language_name(t) for t in sorted(a.languages & card.languages)])}, "
                         "in another script"), 2
        else:
            continue
        ranked.append((tier, _rank_key(card, material, a), card, why))
    ranked.sort(key=lambda r: (r[0], r[1]))
    seen: set[str] = set()
    out = []
    for _, _, card, why in ranked:
        if _name(card) in seen:
            continue
        seen.add(_name(card))
        out.append({"card": card.id, "name": _name(card), "why": why})
        if len(out) == NEAREST:
            break
    return out


def _problem(job: str, cards: list[Card], a: Answers, material: str, detail: str) -> dict[str, Any]:
    """The step's one problem (`source.onboard.says-no-model`): the refusal of the card that got
    furthest through the rules, as a code, a short sentence naming the nearest readers, and its fixes; the rules'
    own reason, short, in `detail`, and every refused card in `refused` (`source.onboard.nothing-fits-names-nearest`)."""
    refusals = [(c, r) for c in cards if job in c.jobs and (r := _refusal(job, c, a, material)) is not None]
    codes = [r[0] for c in cards if (r := _refusal(job, c, a, material)) is not None]
    code = max(codes, key=_CONSTRAINTS.index, default="no-model-for-job")
    fixes = list(_FIXES[code])
    nearest = _nearest(job, cards, a, material)
    sentence = _sentence(code, job, a, material)
    if nearest:
        sentence += " Nearest: " + "; ".join(f"{n['name']} ({n['why']})" for n in nearest) + "."
    # `kind`, not `code`: a recipe refuses any key named code (`recipe._FORBIDDEN_KEYS`), and this one is saved.
    out = {"kind": code, "sentence": sentence, "fix": fixes[0], "fixes": fixes, "detail": detail,
            "nearest": nearest,
            "refused": [{"card": c.id, "why": r[1]} for c, r in sorted(refusals, key=lambda cr: cr[0].id)]}
    if code == "licence-not-accepted":
        # The licence "Review the licence…" opens: the nearest card refused for it, named and worded.
        card = next((c for c, r in sorted(refusals, key=lambda cr: cr[0].id) if r[0] == code), None)
        if card:
            out["licence"] = {"card": card.id, "name": card.licence, "words": _licence_words(card.licence)}
    return out


#: Licences that are open and copyleft: said so, never "not open" (#5687).
COPYLEFT = frozenset({"agpl-3.0", "gpl-3.0", "gpl-2.0", "lgpl-3.0", "lgpl-2.1", "agpl-3.0-only", "gpl-3.0-only"})


def _licence_words(licence: str | None) -> str:
    """Why a card's licence needs accepting, in words (`source.onboard.models.licence-accepted-once`, #5687)."""
    name = (licence or "").strip()
    if not name:
        return "its licence is not stated: accept it to use it"
    if name.lower() in COPYLEFT:
        return f"its licence, {name}, is copyleft: accept it to use it"
    return f"its licence, {name}, needs accepting: accept it to use it"


def _language_rank(card: Card, a: Answers | None) -> int:
    """0: its card lists the project's languages, or any; 1: it lists others (#5516: a Latin-only reader for Czech)."""
    if a is None or not a.languages or card.languages is None:
        return 0
    return 0 if a.languages <= card.languages else 1


def lists_project_languages(card: Card, a: Answers | None) -> bool:
    """Whether a card lists the project's languages, or states none (#6120): a reader that lists others (an Arabic and
    Catalan model for a Spanish project) is never picked for the person."""
    return _language_rank(card, a) == 0


def in_period(card: Card, a: Answers | None) -> bool | None:
    """Whether a card's period meets the project's (#5516, #5683): True or False, None when either states none."""
    from fichero_server.recipes.hands import period_years

    years = period_years(a.period) if a is not None else None
    if years is None or card.period is None:
        return None
    return card.period[0] <= years[1] and years[0] <= card.period[1]


def other_period(card: Card, a: Answers | None) -> bool:
    """A reader made for another period than the project's (#5808): False where either states none."""
    return in_period(card, a) is False


def _period_rank(card: Card, a: Answers | None) -> tuple[int, int]:
    """0: its period covers the project's; 1: either states none; 2: its period is another (#5516). Among those that
    cover it, the one centred nearest the project's period, in whole centuries (#5683: the medieval cards reach the
    16th century at their end, McCATMuS is made around a 16th-century page)."""
    from fichero_server.recipes.hands import period_years

    meets = in_period(card, a)
    if meets is None:
        return 1, 0
    if not meets:
        return 2, 0
    years = period_years(a.period)
    return 0, int(abs(sum(card.period) / 2 - sum(years) / 2) // 100)


def _material_rank(card: Card, material: str) -> int:
    """0: its card states the material; 1: it states none; 2: it states another."""
    return 0 if material in card.material else 1 if not card.material else 2


def measured_on(card: Card, a: Answers | None, material: str) -> Measurement | None:
    """The card's measurement for the project's scripts and material: the worst of the scripts asked, None unless
    every asked script has one."""
    if a is None or not a.scripts:
        return None
    found = []
    for script in a.scripts:
        rows = [m for m in card.measured if m.script == script and m.material in (None, material)]
        if not rows:
            return None
        found.append(max(rows, key=lambda m: m.cer))
    return max(found, key=lambda m: m.cer)


def script_fit(card: Card, a: Answers | None, material: str) -> str | None:
    """How a card stands on the project's scripts (#8373): "not-read" when its card states scripts and not all of the
    asked ones, "measured" when a measurement on the project's pages covers them, "stated" when its card states
    them with no measurement, "unstated" when its card names no script (a generic vision model: unknown, never a
    reader of every script). None without asked scripts."""
    if a is None or not a.scripts:
        return None
    if card.scripts is not None and not all(_card_covers(card, x) for x in a.scripts):
        return "not-read"
    if measured_on(card, a, material) is not None:
        return "measured"
    return "stated" if card.scripts is not None else "unstated"


def script_coverage(a: Answers | None, fits: list[str | None]) -> dict[str, str]:
    """The finder's answer for a script no card states or measures (#8373): `coverage` read/none, and with none the
    sentence and the bake-off offered. Empty without asked scripts."""
    from fichero_server.recipes.names import script_name  # lazy (#3950)

    if a is None or not a.scripts:
        return {}
    if any(f in ("stated", "measured") for f in fits):
        return {"coverage": "read"}
    return {"coverage": "none",
            "script_gap": f"no reader on file reads {_and([script_name(x) for x in sorted(a.scripts)])} script; general vision models may: measure them on 5 pages",
            "bakeoff_offer": "measure the general vision models on a 5-page sample: a bake-off updates their cards for this script"}


def _measured_what(m: Measurement) -> str:
    from fichero_server.recipes.names import script_name  # lazy (#3950)

    what = script_name(m.script)
    return f"{what} {m.material}" if m.material else what


def _rank_key(card: Card, material: str, a: Answers | None = None) -> tuple:
    """The fixed order (section 8, `source.recipe.script-reader-first`): a measurement on the project's pages in
    bands of the project's noise band (one point until measured) first; then the period, then a card that states another material last, then a reader made for the project's script before a
    generic one, then the languages, then a card that states the material before one that states none; then the published CER in one-point bands, so a published
    CER only ranks cards of the same script tier and material; then a model already on this Mac before one to
    download (`source.onboard.auto.installed-model-first`, #5583), local before remote, cheaper, faster, lower
    carbon, trainable, smaller, and the card id so ties are deterministic. Without answers (the bake-off's own
    rows) every card is one tier."""
    band = a.noise_band if a is not None and a.noise_band > 0 else 0.01
    measured = int(card.cer_measured_here / band + 1e-9) if card.cer_measured_here is not None else 1_000_000
    # A measurement on this script and material comes before the card's published average.
    m = measured_on(card, a, material)
    published = int((m.cer if m is not None else card.cer_published if card.cer_published is not None else 1.0) * 100)
    return (
        measured,
        BAND_ORDER.get(card.coverage, 1),  # coverage band: covered, unknown, poor (`designer.filter.coverage-band`)
        # Fit before a card's own average (#5516): the period and the material, then the script it was made for.
        _period_rank(card, a),
        _material_rank(card, material) == 2,  # another material falls below the script; "states none" does not
        # A reader that states no script is unknown, never a match for every script (#6733).
        1 if card.scripts is None and a is not None and a.scripts and READ_JOBS & card.jobs else 0,
        0 if made_for_script(card, a) else 1,
        _language_rank(card, a),
        _material_rank(card, material),
        published,
        1 if card.installed is False else 0,
        0 if card.local else 1,
        card.cost_per_page,
        -card.pages_per_hour,
        card.carbon_g_per_page if card.carbon_g_per_page is not None else float("inf"),
        0 if card.trainable else 1,
        card.size_gb,
        card.id,
    )


def other_space(card: Card, a: Answers) -> bool:
    """Whether an embedder's vectors would be in another space than this engine's search (#5574, #5681): any other
    model moves a project's vectors, which only the explicit migration may do."""
    engine = a.search_embedder.lower()
    return not engine or str(card.pin.get("hf", "")).lower() != engine


def rank_key(job: str, card: Card, material: str, a: Answers | None = None) -> tuple:
    """The rules' order for a job's candidates: the search step's embedder in the engine's space first (#5681), then
    the fixed order (`_rank_key`)."""
    first = (other_space(card, a),) if job == "make-a-vector" and a is not None else ()
    return (*first, *_rank_key(card, material, a))


def kept_order(job: str, cards: list[Card], a: Answers, material: str) -> list[Card]:
    """The cards the rules keep for `job` for this project, best first by `rank_key`: the order the candidates route and
    the step menu both number (#8373). A card not kept is not numbered."""
    return sorted((c for c in cards if c.runs_here and not c.offered_only and _refusal(job, c, a, material) is None),
                  key=lambda c: rank_key(job, c, material, a))


def _choose(job: str, cards: list[Card], a: Answers, material: str | None = None) -> Choice:
    material = material or a.material
    cards = [c for c in cards if not c.offered_only]  # offered to compare, never chosen by the rules (#6588)
    kept = [c for c in cards if _refusal(job, c, a, material) is None]
    if not kept:
        # Short: how many cards were refused, by reason, naming the first few; each card and why is the problem's
        # `refused` list (`source.onboard.nothing-fits-names-nearest`: the detail was a 4 KB dump of ~45 ids).
        by_reason: dict[str, list[str]] = {}
        for c in sorted(cards, key=lambda c: c.id):
            if job in c.jobs:
                by_reason.setdefault(str(_hard_constraints(job, c, a, material)), []).append(c.id)

        def said(reason: str, ids: list[str]) -> str:
            more = f", and {len(ids) - 2} more" if len(ids) > 2 else ""
            return f"{len(ids)} {'card' if len(ids) == 1 else 'cards'}: {reason} ({', '.join(ids[:2])}{more})"

        why = "; ".join(said(reason, ids) for reason, ids in sorted(by_reason.items())) or "no card names this job"
        gap = f"no model fits this step ({why})"
        return Choice(job, None, gap=gap, problem=_problem(job, cards, a, material, gap))
    # Best first (`source.recipe.candidates-fallback-chain`, ruled 2026-10-17): a cloud candidate is already out
    # unless pages may leave; local and cheaper only break ties inside the accuracy band (`_rank_key`).
    pool = kept
    if job == "find-lines" and material in APPLE_LINES_MATERIALS:
        # Print and typescript: Apple finds the lines and keeps no text; a hand is Kraken's (#5451, ruled 2026-10-17).
        pool = [c for c in pool if c.pin == APPLE_LINES_PIN] or pool
    if job == "find-statements":
        # A text model installed here is taken over the parser's free triples; with none, the parser runs and a model
        # is offered (`source.job.find-statements.candidates`, #5637, ruled 2026-10-17).
        pool = [c for c in pool if "spacy" not in c.pin and c.installed] or pool
    if job == "make-a-vector":
        # The embedder: the one this engine's search embeds with, where its card covers all the project's
        # languages (vectors from another could not be searched beside them, #5574); else the smallest local one.
        pool = sorted(pool, key=lambda c: (other_space(c, a), c.size_gb, c.id))[:1]
    ranked = sorted(pool, key=lambda c: _rank_key(c, material, a))
    best, chain = ranked[0], ranked[1:]
    measured = measured_on(best, a, material) if job in READING_JOBS else None
    reasons = [f"its card names this job; covers {', '.join(sorted(a.scripts))}"]
    if made_for_script(best, a):
        reasons.append(f"made for {', '.join(sorted(a.scripts))}")
    if best.languages is not None and job in LANGUAGE_JOBS:
        reasons.append(f"lists {', '.join(sorted(a.languages))}")
    if job in READING_JOBS:  # a reader's own reasons: what it reads, how well, how it is measured (#5682)
        if in_period(best, a):
            reasons.append(f"made for pages of {best.period[0]}–{best.period[1]}, the project's period")
        if material in best.material:
            reasons.append(f"made for {material}")
        acc = best.cer_measured_here if best.cer_measured_here is not None else best.cer_published
        if best.cer_measured_here is None and measured is not None:
            reasons.append(f"measured {measured.cer * 100:.1f}% on {_measured_what(measured)} "
                           f"({measured.pages} pages, {measured.date})")
        elif acc is not None:
            where = "on your pages" if best.cer_measured_here is not None else "as published"
            reasons.append(f"CER {acc * 100:.1f}% {where}")
        if best.cer_measured_here is None:
            reasons.append("unmeasured on your pages until a bake-off measures it")
    if job == "find-statements" and "spacy" in best.pin:
        reasons.append("a text model can be chosen instead (Choose a model…): it reads the sentences itself")
    if best.offered_because:
        reasons.append(best.offered_because)
    if best.installed:
        reasons.append("already on this Mac")
    elif best.installed is False:
        reasons.append(f"to download first ({best.size_gb:g} GB)" if best.size_gb
                       else "to download first (its size is not stated)")
    reasons.append("runs on this Mac, free" if best.local else f"runs on {best.runs_on}")
    if best.trainable:
        reasons.append("trainable on your corrections")
    train_first = ""
    from fichero_server.recipes.names import script_name  # lazy (#3950)
    if measured is not None and best.cer_measured_here is None and measured.cer > NOT_USABLE_CER:
        train_first = (f"no reader reads this yet: {measured.cer * 100:.0f}% on "
                       f"{script_name(measured.script)}; correct some pages and train")
        reasons.insert(0, train_first)
    return Choice(job, best, reasons=reasons, chain=chain, train_first=train_first)


#: The cloud providers whose vision models Set Up recommends for handwriting once pages may leave and a key is set.
FRONTIER_PROVIDERS = frozenset({"gemini", "google", "anthropic"})


def _frontier_model(card: Card) -> bool:
    """A frontier provider's model, or a Gemini or Claude model served by another provider (OpenRouter)."""
    return (card.runs_on.split(":", 1)[1] in FRONTIER_PROVIDERS
            or any(w in str(card.pin.get("model", "")).casefold() for w in ("gemini", "claude")))


def _frontier_first(job: str, choice: Choice, readers: list[Card] | tuple[Card, ...], a: Answers) -> Choice:
    """`source.recipe.reader-pick-from-the-material`: handwritten pages that may leave this Mac, with a key for a frontier provider,
    are read by that provider's vision model on Kraken's lines (one call a page), marked as not yet measured. Where the Try has
    measured the rules' reader (`cer_measured_here`) the existing rule decides; with no permission or no key the rules' pick
    stands (the plan names what a cloud reader would need). Never a silent substitute: the rules' pick stays the chain's next."""
    if job != "read-a-line" or choice.card is None or a.material != "handwriting" or not a.cloud_allowed:
        return choice
    if choice.card.cer_measured_here is not None:
        return choice
    from fichero_server.recipes.discovery import frontier_rank

    keyed = sorted((c for c in readers
                    if c.runs_on.startswith("cloud:") and _frontier_model(c)
                    and c.runs_on.split(":", 1)[1] in a.cloud_keys and job in c.jobs
                    and _hard_constraints(job, c, a) is None),
                   # The finder's one expected order (`discovery.frontier_rank`: Gemini Pro first, owner 2026-10-24), then
                   # by the price list (remote cards carry no cost_per_page)
                   key=lambda c: (frontier_rank(c), _page_price(c) or float("inf"), c.id))
    if not keyed:
        return choice
    best = keyed[0]
    provider = best.runs_on.split(":", 1)[1]
    reasons = [f"pages may leave this Mac and you have a {provider.capitalize()} key: a frontier model reads Kraken's lines, one call a page",
               "unmeasured on your pages until a Try measures it", f"runs on {best.runs_on}"]
    return Choice(job, best, reasons=reasons, chain=[choice.card, *choice.chain])


#: The text steps a cloud model is picked for by itself when pages may leave, a key is set and no local model fits
#: (`source.recipe.cloud-text-pick`, owner ruling 2026-10-24).
#: The steps whose DEFAULT is a cloud model once pages may leave and a key is set, even where a local model fits (`activity.run.cloud-batch`,
#: #6233, ruled 2026-10-27): Translate, Names, Statements and Catalogue (Read is `_frontier_first`; lines and regions stay local, a segmenter
#: has no cloud form). The person chooses local or cloud on any step.
CLOUD_DEFAULT_JOBS = ("translate-transliterate-normalise", "find-names-tag-words", "find-statements", "describe-for-the-catalogue")
CLOUD_TEXT_JOBS = (*CLOUD_DEFAULT_JOBS, "correct")


def _cloud_text_pick(job: str, choice: Choice, pool: list[Card] | tuple[Card, ...], a: Answers) -> Choice:
    """With the cloud allowed and a key set, Translate, Catalogue and Correct take the CHEAPEST adequate cloud text model, where no
    local model fits (a good-enough installed local model wins: it is free and the pages stay here). Adequate:
    a keyed provider's card that already carries the job (Correct stays on the frontier list) and has a LISTED
    price: the cap cannot be held to a model with none. The price shows in the plan before Start and the project's monthly cap
    applies to every call. Never a silent substitute: the reasons name the model, its price and that the rules picked it."""
    from fichero_server.llm.model_types import retired_because

    if job not in CLOUD_TEXT_JOBS or not a.cloud_allowed or not a.cloud_keys:
        return choice
    local_fits = choice.card is not None and (choice.card.local or not choice.card.runs_on.startswith("cloud"))
    if local_fits and job not in CLOUD_DEFAULT_JOBS:
        return choice  # a local model fits: it wins (Correct; the cloud-default steps below take the cloud model instead)
    fits = [c for c in pool
            if c.runs_on.startswith("cloud:") and c.runs_on.split(":", 1)[1] in a.cloud_keys
            and not c.cannot_run_because
            and job in c.jobs
            and _page_price(c) is not None
            and not retired_because(c.pin.get("model") or "")]  # #6096: a retired model fails every page
    if not fits:
        return choice
    ranked = sorted(fits, key=lambda c: (_page_price(c), c.id))
    best = ranked[0]
    provider = best.runs_on.split(":", 1)[1]
    price = _page_price(best)
    why = "cloud is this step's default (a local model also fits: choose it here to keep the pages on this Mac)" if local_fits \
        else "no local model fits"
    reasons = [f"{why}, so the rules took the cheapest cloud text model whose provider has a key here: "
               f"{best.note or best.id} at {provider}, about ${price:.4f} a page by the price list",
               "its pages leave this Mac (you allowed the cloud); the project's monthly spending cap applies to every call",
               "you can choose another model on this step"]
    if job == "describe-for-the-catalogue":
        reasons[0] = reasons[0].replace("a page by", "a folder by")
    # the fallback chain stays with the chosen provider: a page never goes to a second provider after a failure
    return Choice(job, best, reasons=reasons, chain=[c for c in ranked[1:] if c.runs_on == best.runs_on])


def tie_follows_the_line_reader(steps: list[dict[str, Any]]) -> None:
    """Tie text to lines runs a Kraken reader whose rough read the page text is aligned to, so its default is the project's own
    line reader: the tie then matches the reading (`wide.picker.tie-text-picker-visible`, #6256). Where the line step's model is
    not a Kraken reader (a vision model reads those lines) the rules' own Kraken choice stays. The person can change it."""
    from fichero_server.recipes.start import _kraken_reader_for

    read = next((s for s in steps if s.get("job") == "read-a-line" and s.get("model")), None)
    tie = next((s for s in steps if s.get("job") == "tie-text-to-lines" and s.get("model")), None)
    if read is None or tie is None or tie["model"] == read["model"] or _kraken_reader_for(read["model"]) is None:
        return
    tie["model"] = dict(read["model"])
    for key in ("card", "chain"):  # the card goes with the model: the row names it and the picker marks it chosen (`_name_the_model`, `_step_reader`)
        if key in read:
            tie[key] = copy.deepcopy(read[key])
    tie["runs_on"] = read.get("runs_on") or tie.get("runs_on")
    tie["reasons"] = ["the project's own line reader: the tie matches the reading", *[r for r in tie.get("reasons") or [] if "already on this Mac" not in r]]


def _chosen(choice: Choice) -> dict[str, Any]:
    """A choice as recipe data: the model, where it runs, why, and its card's facts; or its gap and problem."""
    if choice.card is None:
        return {"gap": choice.gap, "problem": choice.problem}
    card = choice.card
    data: dict[str, Any] = {
        "model": dict(card.pin), "runs_on": card.runs_on, "reasons": choice.reasons,
        "card": {
            "id": card.id, "note": card.note, "licence": card.licence,
            "open_licence": card.open_licence, "size_gb": card.size_gb,
            "memory_gb": card.memory_gb, "cer_measured_here": card.cer_measured_here,
            "cer_published": card.cer_published, "trainable": card.trainable, "source": card.source,
        },
        "chain": [{"id": c.id, "model": dict(c.pin), "runs_on": c.runs_on} for c in choice.chain],
    }
    if choice.train_first:
        data["train_first"] = choice.train_first
    return data


def reader_sentence(reader: dict[str, Any]) -> str:
    """One sentence for an extra reader a step carries by kind of material: who reads which pages besides the step's own. The
    app (Ready) and the run's Activity row show this text as it stands (#6121, #6134)."""
    card = reader.get("card") or {}
    pin = reader.get("model") if isinstance(reader.get("model"), dict) else {}
    who = card.get("note") or card.get("id") or (str(next(iter(pin.values()))) if pin else "another reader")
    return f"Also reads {str(reader.get('material') or 'other').replace('_', ' ')} pages with {who}"


def _pin_link(pin: dict) -> str | None:
    """Where a person reads about the model a pin names (#5802): its Zenodo record, its Hugging Face page, or the
    tool's own page; None when the pin has no page of its own."""
    if pin.get("zenodo"):
        return f"https://doi.org/{pin['zenodo']}"
    if pin.get("hf"):
        return f"https://huggingface.co/{pin['hf']}"
    if pin.get("spacy"):
        return "https://spacy.io/models"
    if pin.get("builtin") == "apple-vision":
        return "https://developer.apple.com/documentation/vision"
    return None


def _sampleable(pin: dict[str, Any]) -> bool:
    """Whether a reader can be asked again and again at a temperature: a vision model can, Kraken cannot."""
    from fichero_server.recipes.start import _override

    return _override(pin) is not None


def _disagree_step(steps: list[dict[str, Any]]) -> dict[str, Any]:
    """Find where the readers disagree is Fichero's own algorithm over the readings the plan's readers make, so it
    has no model of its own (`source.disagree.built-in-needs-second-reader`, #5812): built in, and either naming the
    two readers it compares or saying it needs a second one. Never a "has no model" gap, never blocks Start."""
    from fichero_server.recipes.start import line_reader_pin

    readers = [s for s in steps if s["job"] in {"read-a-line", "read-a-page", "correct"} and s.get("model")]
    names = []
    for s in readers:  # one model reading two steps (a page reader and Correct) is one reader to compare (#6121)
        if any(s["model"] == r["model"] for r in readers[:readers.index(s)]):
            continue
        names.append((s.get("card") or {}).get("note") or (s.get("card") or {}).get("id") or s["job"])
    step: dict[str, Any] = {"id": "find-where-readers-disagree", "job": "find-where-readers-disagree",
                            **_topic("find-where-readers-disagree"), "model": {"builtin": "reader-comparison"},
                            "built_in": True, "runs_on": "this-mac", "uses_cloud": False,
                            "model_name": "Fichero's own comparison", "model_link": None}
    if len(names) >= 2:
        step["compares"] = names
        step["reasons"] = [f"Compares {names[0]} with {' and '.join(names[1:])}", "on this Mac, free; nothing is stored"]
    elif (pin := line_reader_pin(steps)) is not None and _sampleable(pin):
        # One vision reader: sampled several times at a temperature and compared with itself (`source.disagree.recipe-step`).
        line = next(s for s in steps if s["job"] == "read-a-line" and s.get("model") == pin)
        said = (line.get("card") or {}).get("note") or (line.get("card") or {}).get("id") or "the reader"
        step["reasons"] = [f"Compares {said} with itself, read again several times", "free if it runs on this Mac"]
    else:
        step["needs"] = "needs a second reader: tick one in Read"
        step["reasons"] = ["compares what two readers make of a line; it joins when the plan has a second reader"]
    return step


def _name_the_model(step: dict[str, Any]) -> None:
    """'Which model does it' never shows a bare choice: the step's model by name with its link, or the answer still
    needed, in words (`source.onboard.stages.step-names-its-model`, #5802)."""
    pin = step.get("model")
    if step.get("built_in"):
        return  # Fichero's own algorithm: named by its own step (`_disagree_step`)
    if isinstance(pin, dict) and pin:
        card = step.get("card") or {}
        step["model_name"] = card.get("note") or card.get("id") or str(next(iter(pin.values())))
        step["model_link"] = _pin_link(pin)
        return
    problem = step.get("problem") or {}
    step["needs"] = problem.get("sentence") or step.get("gap") or "choose a model for this step"

def _topic(job: str) -> dict[str, Any]:
    """The step's topic (the registry's explanation, written once): its id, title and one sentence."""
    from fichero_server.recipes.jobs import get_job

    known = get_job(job)
    topic = known.topic if known else None
    return {"topic": topic.id, "title": topic.title, "sentence": topic.short} if topic else {}


def needed_by(job: str, jobs_in_order: list[str], materials=()) -> list[str]:
    """The later steps that would lose an input if `job` were taken out of this plan: each needs a kind of thing
    only `job` gives before it (`jobs.unmet_inputs`, the recipe check's own rule). [] when it can go."""
    from fichero_server.recipes.jobs import get_job, starts_with

    def unmet(order: list[str]) -> set[str]:
        have, out = set(starts_with(materials)), set()
        for j in order:
            known = get_job(j)
            if known is None:
                continue
            if any(have.isdisjoint(kind.split("|")) for kind in known.takes):
                out.add(j)
                continue  # a step that cannot run gives nothing: what reads its output is lost with it
            have |= known.gives
        return out

    lost = unmet([j for j in jobs_in_order if j != job]) - unmet(jobs_in_order)
    return [j for j in jobs_in_order if j in lost]


CORRECT = "correct"
#: Set Up's Leave Out toggle (`stages.py`, #6070): no, and the step is out of the plan; yes, and it is in (with Find Lines).
LEAVE_OUT_QUESTION = "leave_out"
#: Set Up's question under Read that asks for Correct (`recipes/stages.py`).
CORRECT_QUESTION = "correct_with_a_second_model"
#: "Add another model to review in turn?" (#6257): a second `correct` step, `correct-2`, after the first.
ANOTHER_CORRECT_QUESTION = "correct_with_another_model"
#: How the second reviewer takes the first's work: in-turn (the default), compare, or both (#6257, `tool_context.REVIEW_MODES`).
SECOND_REVIEW_MODE_QUESTION = "second_review_mode"


def correct_available(card: Card | None) -> bool:
    """Whether a corrector is already at hand (#5677): a model for it on this Mac or one that ships with Fichero, or
    one that runs elsewhere the project allows (the rules only choose a cloud card when it does). Read from the card
    as discovery marked it (`installed` False: a model still to download), so the rules stay a pure function."""
    return card is not None and card.installed is not False


def _model_words(card: Card) -> str:
    from fichero_server.recipes.cards import mlx_model_for

    from fichero_server.llm.mlx_model_store import MANAGED_MLX_MODELS

    repo = mlx_model_for(card.pin)
    # The catalogue's name for it (a pure lookup: the rules never read this Mac's store), else the card's own.
    named = next((s.display_name for i, s in MANAGED_MLX_MODELS.items() if repo and repo in (i, s.repo_id)), None)
    return named or card.note or card.id


def _correct_left_off(cards: list[Card], a: Answers, offered: list[Card] | tuple[Card, ...] = ()
                      ) -> dict[str, str] | None:
    """Why Correct is off, in one line with what turning it on would cost, or None when it stays in (#5677): it stays
    only when the person asked for it (ticked it, or said yes to the question); a corrector at hand does not put it in."""
    from fichero_server.recipes.discovery import size_words

    asked = a.job_answers.get(CORRECT_QUESTION)
    if CORRECT in a.jobs or asked is True:
        return None
    if asked is False:
        return {"job": CORRECT, "title": "Review the reading",
                "sentence": "Review the reading is off: you chose not to have a second model check the reading."}
    # An optional step joins the plan only when the person ticks it or says yes: a corrector at hand does not put it
    # in (owner ruling 2026-10-19, #5812); the answer drives the plan, never the plan the answer.
    choice = _choose(CORRECT, cards, a)
    card = choice.card
    if card is None:  # nothing fits: the rule's own words say why (memory, language, the cloud not allowed)
        cost = f"no correcting model fits ({choice.gap})" if choice.gap else "no correcting model fits"
    elif card.local and correct_available(card):
        cost = f"turning it on uses {_model_words(card)}, which is on this Mac already"
    elif card.local:
        cost = (f"no correcting model is on this Mac; turning it on downloads {_model_words(card)} "
                f"({size_words(card.size_gb)})")
    else:
        cost = f"turning it on runs {_model_words(card)} at {card.runs_on.split(':', 1)[-1]}"
    # Ruled Q3 (2026-10-17): a cloud corrector whose provider has a key set here is OFFERED at Ready with its cost,
    # never turned on by itself; with no key, no cloud is named.
    def keyed(among: list[Card] | tuple[Card, ...]) -> list[Card]:
        return [c for c in among if c.runs_on.startswith("cloud:") and c.runs_on.split(":", 1)[1] in a.cloud_keys]

    allowed = Answers(**{**a.__dict__, "cloud_allowed": True})
    cloud = _choose(CORRECT, keyed(cards), allowed).card if keyed(cards) else None
    unlisted = None
    if cloud is None and keyed(offered):  # the person's own cloud models list no languages: the cheapest, said so
        cloud = min(keyed(offered), key=lambda c: c.cost_per_page)
        unlisted = f"{cloud.note or cloud.id} does not list {', '.join(sorted(a.languages))}: try it on a few pages first"
    offered = None
    if cloud is not None and cloud.cost_per_page:
        from fichero_server.recipes.review_profiles import REVIEW_PRESET, review_passes

        pages = max(a.pages, 1)
        provider = cloud.runs_on.split(":", 1)[1]
        # A card's price is one call a page; the review makes one a pass, one a lens on (#5723).
        passes = review_passes(REVIEW_PRESET, (a.job_answers or {}).get("review_lenses"))
        offered = {"card": cloud.id, "runs_on": provider, "pages": pages, "calls_per_page": passes,
                   "cost_usd": round(cloud.cost_per_page * passes * pages, 2) if passes else None}
        price = (f"at about ${offered['cost_usd']:.2f}" if offered["cost_usd"] is not None
                 else "with nothing to look for, as every lens of the review is off" if passes == 0
                 else "at a price Fichero cannot work out (its review passes could not be counted)")
        # Worded from the app's places too (#5831): where the app forbids the cloud, letting pages leave is not enough.
        from fichero_server.recipes import places

        letting = ("" if a.cloud_allowed else
                   ", letting pages leave this Mac," if places.allows("cloud") else
                   ", once you allow the cloud in Set Up Fichero… and let pages leave this Mac,")
        cost += (f"; or{letting} {provider} {price} "
                 f"for {pages} {'page' if pages == 1 else 'pages'}" + (f" ({unlisted})" if unlisted else ""))
    return {"job": CORRECT, "title": "Review the reading", "sentence": f"Review the reading is off: {cost}.", "offered": offered}


#: The jobs that send a page's PICTURE to a model; the others send the text read from it.
PICTURE_JOBS = frozenset({"find-the-script", "find-regions", "find-lines", "refine-shapes", "find-signs",
                          "find-a-tables-cells", "read-a-line", "read-a-page"})


def _page_price(card: Card) -> float | None:
    """What a cloud card costs a page, from the vendored price list (the pin names provider and model). The card's own
    `cost_per_page` is only a fallback: the shipped cards never set it, so reading it alone priced nothing (review 379)."""
    from fichero_server.recipes.routes import _cloud_cost

    if card.pin.get("cloud") and card.pin.get("model"):
        price = _cloud_cost(f"{card.pin['cloud']}/{card.pin['model']}", 1)
        if price:
            return price
    return card.cost_per_page or None


def cloud_offer(jobs: list[str], cards: list[Card], with_cloud: Answers) -> list[dict[str, Any]]:
    """What the egress question is about (`source.onboard.egress-asked-once`): per step a cloud model would fit, what would
    be sent, to whom, for how many pages and at about what cost, in one sentence. The cheapest PRICED fitting card is the one
    named; a card with no known price is named only when none has one, and then the price is said unknown."""
    from fichero_server.recipes.jobs import get_job

    pages = with_cloud.pages if with_cloud.pages > 0 else None
    offers = []
    for job in jobs:
        fits = [c for c in cards if job in c.jobs and c.runs_on.startswith("cloud")
                and _hard_constraints(job, c, with_cloud) is None]
        if not fits:
            continue
        priced = [(price, c) for c in fits if (price := _page_price(c))]
        per_page, card = min(priced, key=lambda pc: pc[0]) if priced else (None, fits[0])
        calls = 1
        if job == CORRECT and per_page:  # the review makes one call a pass (#5723)
            from fichero_server.recipes.review_profiles import REVIEW_PRESET, review_passes

            calls = review_passes(REVIEW_PRESET, (with_cloud.job_answers or {}).get("review_lenses"))
        to = card.runs_on.split(":", 1)[-1]
        sends = "the page pictures" if job in PICTURE_JOBS else "the text of the pages"
        cost = round(per_page * calls * pages, 2) if pages and per_page else None
        known = get_job(job)
        title = known.name if known else job
        count = f"{pages:,} {'page' if pages == 1 else 'pages'}" if pages else "every page"
        price = (f"about ${cost:.2f}" if cost is not None
                 else "at a price Fichero cannot work out yet" if pages else "priced once the pages are counted")
        offers.append({"job": job, "title": title, "sends": sends, "to": to, "pages": pages, "cost_usd": cost,
                       "sentence": f"{title}: would send {sends} of {count} to {to}, {price}."})
    return offers


def _take_out(jobs_in_order: list[str], a: Answers) -> tuple[list[str], list[dict[str, str]]]:
    """The plan without the steps the person took out (#5627), in step order. A step a step left in needs stays
    (it carries `needed_by`); a removed job the plan no longer has is ignored. Returns the plan and what was taken
    out, each with its title, so Ready can offer to put it back."""
    from fichero_server.recipes.jobs import get_job

    taken_out = []
    for job in sorted(set(a.removed_jobs) & set(jobs_in_order), key=STEP_ORDER.index, reverse=True):
        # Latest first: taking out a step and the one that needed it, together, frees the earlier one too.
        if not needed_by(job, jobs_in_order, a.materials):
            jobs_in_order = [j for j in jobs_in_order if j != job]
            known = get_job(job)
            taken_out.append({"job": job, "title": known.name if known else job})
    return jobs_in_order, sorted(taken_out, key=lambda t: STEP_ORDER.index(t["job"]))


def assemble(a: Answers, cards: list[Card], offered: list[Card] | tuple[Card, ...] = (),
             readers: list[Card] | tuple[Card, ...] = (), cloud_text: list[Card] | tuple[Card, ...] = ()) -> dict[str, Any]:
    """The recipe for these answers, as recipe.yaml data, with each step's reasons and any gaps. `offered`: cards a
    step may be offered with at Ready but the rules never choose (the person's keyed cloud correctors, #5677). `readers`: the
    person's cloud vision readers (their provider rows), counted ONLY by the cloud question, so a project whose steps are
    Find Lines and Read is asked once a cloud reader could read (`source.onboard.cloud-question-counts-readers`). A job Start
    cannot run by itself is never a step: it is listed under `by_hand`, with why and the tool that does it by hand
    (`source.onboard.auto.every-proposed-step-runs`, #5574). `cloud_text`: the person's keyed cloud text models, from which
    Translate, Catalogue and Correct take the cheapest where no local model fits (`_cloud_text_pick`)."""
    from fichero_server.recipes.start import JOB_ANSWER_SETTINGS, by_hand, start_runs

    jobs = set(purpose_jobs(a.purposes))
    jobs |= {j for layer in a.layers for j in layer_jobs(layer)}
    jobs |= {j for j in a.jobs if j in STEP_ORDER}
    already_text = set(a.materials) == {"text"}
    if already_text:
        # Nothing to read: the plan starts at what comes after reading (#5553).
        jobs -= READING_THE_PICTURE
    if a.loose_pages and jobs & READING_JOBS:
        jobs.add(FIND_DOCUMENTS)
    from fichero_server.recipes import prepare_operations

    if a.photographs and jobs & (READING_JOBS | {"find-lines"}):
        jobs |= {"split-pages", PREPARE}
    elif prepare_operations.on(a.job_answers)[prepare_operations.SPLIT] and jobs & (READING_JOBS | {"find-lines"}):
        jobs.add("split-pages")  # the Set Up answer (two pages in one picture) schedules the split, not only "photographs"
    if a.faded_pages and jobs & (READING_JOBS | {"find-lines"}):
        jobs.add(PREPARE)
    if "find-lines" in jobs and jobs & READING_JOBS:
        jobs.add("leave-out")  # on by default between the lines and their reading; a person can take it out (#6070)
    asked_leave_out = a.job_answers.get(LEAVE_OUT_QUESTION)
    if asked_leave_out is False:  # Set Up's toggle, the person's own word (a ticked stage does not override it)
        jobs.discard("leave-out")
    elif asked_leave_out is True and "find-lines" in jobs:
        jobs.add("leave-out")
    # Find where the readers disagree is optional like Correct: in the plan only when ticked (owner ruling 2026-10-19).
    if "find-where-readers-disagree" not in a.jobs:
        jobs.discard("find-where-readers-disagree")
    left_by_hand = [by_hand(j) for j in sorted(jobs, key=STEP_ORDER.index) if not start_runs(j)]
    jobs = {j for j in jobs if start_runs(j)}
    train_ticked = "train-a-model" in jobs
    jobs.discard("train-a-model")
    jobs_in_order = sorted(jobs, key=STEP_ORDER.index)
    if (train_ticked or a.pages >= TRAIN_OFFERED_FROM_PAGES) and jobs_in_order and not already_text:
        # Training sits after what it learns from and before the checks and output.
        tail = [j for j in jobs_in_order if STEP_ORDER.index(j) > STEP_ORDER.index("train-a-model")]
        jobs_in_order = [j for j in jobs_in_order if j not in tail] + ["train-a-model"] + tail
    jobs_in_order, taken_out = _take_out(jobs_in_order, a)
    left_off: list[dict[str, str]] = []
    if CORRECT in jobs_in_order:
        off = _correct_left_off(cards, a, offered)
        if off is not None:  # `source.onboard.correct-off-unless-a-corrector-is-here` (#5677)
            jobs_in_order.remove(CORRECT)
            left_off.append(off)
    needs = {job: needed_by(job, jobs_in_order, a.materials) for job in jobs_in_order}
    steps, notes = [], []
    for job in jobs_in_order:
        if job == "train-a-model":
            why = (f"{a.pages} pages: a reader trained on your corrections repays its training"
                   if a.pages >= TRAIN_OFFERED_FROM_PAGES else "you ticked it")
            steps.append({"id": job, "job": job, "layer": "train", **_topic(job),
                          "offered_when": {"corrected_lines_at_least": TRAIN_OFFERED_FROM_LINES},
                          "settings": {"base": "read-a-line"}, "runs_on": "cluster", "reasons": [why]})
            continue
        if job == FIND_DOCUMENTS:
            # Fichero's own rules, no model to choose: every project can run it (`finddocs.recipe-step`).
            steps.append({"id": job, "job": job, **_topic(job), "model": {"builtin": "document-finder"},
                          "runs_on": "this-mac", "uses_cloud": False,
                          "settings": {"accept_above": AUTO_ACCEPT_ABOVE},
                          "reasons": ["reads the text already there and the pages' thumbnails, on this Mac, free",
                                      "proposes the documents for you to accept" if AUTO_ACCEPT_ABOVE is None
                                      else f"proposes; accepts by itself only a document's pages at least "
                                           f"{AUTO_ACCEPT_ABOVE:.0%} sure (one undo restores)"]})
            continue
        if job in FICHERO_DOES_IT:
            # Fichero carries it out itself: no model to choose, so never "Fichero has no model" (#5619).
            pin, why = FICHERO_DOES_IT[job]
            steps.append({"id": job, "job": job, **_topic(job), "model": dict(pin), "runs_on": "this-mac",
                          "uses_cloud": False, "reasons": list(why)})
            continue
        if job == "find-where-readers-disagree":
            steps.append(_disagree_step(steps))
            continue
        if job == PREPARE:
            # Fichero's own measure and contrast, no model to choose (`recipes/prepare.py`).
            why = ("the sample pages show faded ink" if a.faded_pages else "you said the pages are photographs" if a.photographs else "you ticked it")
            steps.append({"id": job, "job": job, **_topic(job), "model": {"builtin": "image-preparer"},
                          "runs_on": "this-mac", "uses_cloud": False,
                          "reasons": [why, "raises the contrast of each faded page on a new copy, on this Mac, free, "
                                           "before lines; the original is kept"]})
            continue
        choice = _cloud_text_pick(job, _frontier_first(job, _choose(job, cards, a), readers, a), [*cloud_text, *offered], a)
        step: dict[str, Any] = {"id": job, "job": job, **_topic(job)}
        read = [m for m in a.materials if m in READ_MATERIALS]  # material already text has no reader (#5553)
        mixed = a.job_answers.get("mixed_writing") is True and job in READING_JOBS
        if mixed:  # handwriting and print on one page: a reader for each kind, routed by region (#5802)
            kinds = ("handwriting", "print")
            read = [m for m in kinds if m in READ_MATERIALS] + [m for m in read if m not in kinds]
        if len(read) > 1 and job in READING_JOBS:
            # One reader per kind of material ticked; the step's own model is the default kind's,
            # until a folder or page override says which applies where (`source.onboard.material-any-mix`).
            step["material"] = a.material
            step["readers"] = [{"material": m, **_chosen(_choose(job, cards, a, m))} for m in read]
        step.update(_chosen(choice))
        for reader in step.get("readers") or []:  # an extra reader is never silent: each says in a sentence who it is (#6121)
            reader["sentence"] = reader_sentence(reader)
        answer, setting = JOB_ANSWER_SETTINGS.get(job, (None, None))
        if answer and a.job_answers.get(answer) not in (None, "", []):
            step["settings"] = {setting: a.job_answers[answer]}
        if mixed:
            step["settings"] = {**step.get("settings", {}), "route_by": "region"}
        if choice.card is None:
            notes.append(f"{job}: {choice.gap}")
        step["uses_cloud"] = str(step.get("runs_on") or "").startswith("cloud")
        steps.append(step)
        if job == CORRECT and a.job_answers.get(ANOTHER_CORRECT_QUESTION) is True:
            # A second reviewer, in turn after the first (#6257): its own model, never the first's again.
            others = [c for c in cards if c.id != choice.card.id] if choice.card else cards
            second_choice = _choose(job, others, a)
            second: dict[str, Any] = {"id": f"{job}-2", "job": job, **_topic(job), **_chosen(second_choice)}
            second["title"] = f"{second.get('title') or job} again"
            mode = a.job_answers.get(SECOND_REVIEW_MODE_QUESTION)
            if mode not in (None, "", "in-turn"):  # in turn is what a step with no mode does
                second["settings"] = {"review_mode": mode}
            second["uses_cloud"] = str(second.get("runs_on") or "").startswith("cloud")
            if second_choice.card is None:
                notes.append(f"{second['id']}: {second_choice.gap}")
            steps.append(second)
    from fichero_server.recipes.jobs import get_job

    tie_follows_the_line_reader(steps)
    for step in steps:
        known = get_job(step["job"])
        step.setdefault("layer", known.layer if known else step["job"])  # `source.recipe.steps-name-layers`
        _name_the_model(step)
    # What the purpose (or a layer added later) turns on by itself, in step order, never written by hand.
    brought = set(purpose_jobs(a.purposes)) | {j for layer in a.layers for j in layer_jobs(layer)}
    automatic = [{"id": s["id"], "layer": s["layer"], "uses_cloud": bool(s.get("uses_cloud"))}
                 for s in steps if s["job"] in brought]
    for step in steps:
        if needs.get(step["job"]) and not step.get("built_in"):  # a comparison is never needed: Remove always works
            # Ready offers no Remove for a step a later one needs, and says which (#5627).
            step["needed_by"] = needs[step["job"]]
    # Where a cloud model would also fit if pages could leave this Mac: setup asks the egress
    # question only when this is not empty (`source.onboard.cloud-asked-once`).
    with_cloud = Answers(**{**a.__dict__, "cloud_allowed": True})
    asked_about = [*cards, *readers]
    cloud_options = sorted({
        job for job in jobs_in_order for c in asked_about
        if job in c.jobs and c.runs_on.startswith("cloud") and _hard_constraints(job, c, with_cloud) is None
    })
    named = "+".join(a.purposes) or "not-sure"
    return {
        "fichero_recipe": 1,
        "id": f"generated/{named}-{'-'.join(sorted(a.languages))}-{'-'.join(sorted(a.scripts))}",
        "version": "0.1.0",
        "title": f"Generated for {', '.join(a.purposes) or 'not-sure'}: "
                 f"{', '.join(sorted(a.languages))} in {', '.join(sorted(a.scripts))}",
        "suits": {"scripts": sorted(a.scripts), "languages": sorted(a.languages), "material": list(a.materials)},
        "purposes": list(a.purposes),
        "steps": steps,
        "automatic": automatic,
        "by_hand": left_by_hand,
        "removed": taken_out,
        "left_off": left_off,
        "gaps": notes,
        "cloud_options": cloud_options,
        "cloud_offer": cloud_offer(cloud_options, asked_about, with_cloud),
        # What Ready says when there is nothing to read (#5553).
        **({"already_text": "The material is already text: nothing to read"
                            + (f"; the plan starts at {_topic(jobs_in_order[0]).get('title', jobs_in_order[0])}."
                               if jobs_in_order else ".")} if already_text else {}),
    }

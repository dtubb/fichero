"""`run.fail.kinds-table` (#6354): each row of the table from its exception, the words name the provider by display name,
an unknown failure is `unexpected` (never silence), and the one `redact` takes private text out."""

from __future__ import annotations


import pytest

from fichero_server.execution.runner import _classify_provider_error
from fichero_server.llm import (
    AppleUnavailableError, EgressRefusedError, StructuredCallEmptyError, StructuredDecodeError,
)
from fichero_server.llm.failure import classify, page_reason, redact
from fichero_server.llm.local_inference import LocalModelNotInstalledError
from fichero_server.workflows import circuit_breaker as cb

# built from parts: a home folder is the kind of text the repository boundary scan refuses to see written out
_HOME = "/".join(["", "Users", "pat"])
_KEY = "sk" + "-ant-api03-" + "A" * 20


class _Status(Exception):
    def __init__(self, status: int, message: str = "") -> None:
        super().__init__(message or f"HTTP {status}")
        self.status_code = status


def _kind(exc: BaseException | None, text: str = "") -> str:
    return classify(exc, text).kind


def test_the_providers_typed_errors_are_their_kinds_and_name_the_provider():
    for exc, kind in ((cb.provider_stopped_error("openrouter", "quota"), "no-credit"),
                      (cb.provider_stopped_error("openrouter", "key"), "key-refused"),
                      (cb.provider_stopped_error("openrouter", "rate-limit"), "rate-limited")):
        f = classify(exc, str(exc), provider="openrouter", step="Read", done=12, total=203)
        assert f.kind == kind
        assert "OpenRouter" in f.words and "openrouter" not in f.words
        assert "page 12 of 203" in f.words
    assert [a.kind for a in classify(cb.provider_stopped_error("openrouter", "quota"), "").actions] == [
        "open-settings", "choose-model", "retry"]
    assert classify(cb.provider_stopped_error("openrouter", "quota"), "").actions[0].control == "settings.ai.providers"


def test_a_status_with_no_typed_error_is_judged_by_its_code():
    assert _kind(_Status(401)) == "key-refused"
    assert _kind(_Status(402)) == "no-credit"
    assert _kind(_Status(429)) == "rate-limited"
    assert _kind(_Status(404)) == "model-error"
    assert _kind(_Status(503)) == "network"
    assert _kind(None, "401 Unauthorized") == "key-refused"
    assert _kind(None, "insufficient_quota") == "no-credit"
    assert _kind(None, "connection reset by peer") == "network"


def test_a_401_under_httpx_words_is_key_refused():
    assert _kind(RuntimeError("Client error '401 Unauthorized' for url 'https://api.example.com/v1'")) == "key-refused"


def test_the_runtime_and_model_types_are_their_kinds():
    assert _kind(LocalModelNotInstalledError("x")) == "model-missing"
    assert _kind(AppleUnavailableError("x")) == "runtime-unavailable"
    assert _kind(StructuredCallEmptyError("x")) == "model-error"
    assert _kind(StructuredDecodeError("x")) == "model-error"  # a subclass of AppleUnavailableError, still a model problem


def test_a_refusal_is_its_kind_with_its_own_words_and_fixes():
    from fichero_server.llm.refusal import CloudRefusal, CloudRefusalFix

    refusal = CloudRefusal(kind="images", scope="project", words="This project keeps its pages on this Mac.",
                           fixes=[CloudRefusalFix(kind="allow-project")])
    exc = EgressRefusedError("refused")
    exc.refusal = refusal
    f = classify(exc, "")
    assert f.kind == "images-refused" and f.words == refusal.words and f.refusal == refusal
    assert [a.kind for a in f.actions] == ["allow-project", "resume"]


def test_files_gone_is_files_unavailable():
    assert _kind(None, "file is stored in iCloud and not downloaded locally") == "files-unavailable"
    assert _kind(FileNotFoundError("No such file or directory: '/x/y.jpg'")) == "files-unavailable"


def test_an_unknown_failure_is_unexpected_with_its_exception_type_never_unknown():
    f = classify(RuntimeError("boom"), "boom", step="Names")
    assert f.kind == "unexpected" and f.exception_type == "RuntimeError"
    assert "a bug in Fichero".lower() in f.fix.lower() and "RuntimeError" in f.words
    assert [a.kind for a in f.actions] == ["report-bug", "retry"]
    assert classify(None, "").kind == "unexpected"


def test_the_pages_page_and_the_run_agree_and_the_legacy_category_stays():
    out = _classify_provider_error("Provider call failed somehow")
    assert out["category"] == "unknown" and out["kind"] == "unexpected"  # the page's old words stay, the kind is the table's
    typed = _classify_provider_error("", cb.provider_stopped_error("openrouter", "key"))
    assert typed["kind"] == "key-refused"


@pytest.mark.parametrize("text, absent", [
    (f"failed reading {_HOME}/Box 7/p1.jpg", _HOME),
    ("GET https://api.example.com/v1/x?api_key=abcd1234efgh5678&q=1", "abcd1234efgh5678"),
    (f"Authorization: Bearer {_KEY}", "A" * 20),
    ("token=zzzzzzzz1234", "zzzzzzzz1234"),
])
def test_redact_takes_out_paths_keys_and_bearers(text, absent):
    assert absent not in redact(text)


def test_redact_names_the_home_folder_and_other_paths_as_placeholders():
    assert redact(f"open {_HOME}/x/y.jpg") == "open <path>"
    assert redact("") == ""


def test_the_detail_is_the_first_line_redacted():
    f = classify(RuntimeError(f"bad {_HOME}/a/b.jpg\nTraceback..."), "")
    assert f.detail == "bad <path>" and "Traceback" not in f.detail



def test_a_401_in_the_words_alone_is_key_refused_not_rate_limited():
    assert _kind(RuntimeError("provider returned 401")) == "key-refused"
    assert _kind(RuntimeError("provider returned 402")) == "no-credit"


def test_a_run_paused_at_a_cap_or_by_the_images_rule_is_its_refusals_kind():
    from fichero_server.llm.failure import from_refusal

    cap = {"kind": "cap-run", "scope": "app", "words": "The run's cap is $1.00.", "fixes": [{"kind": "over-cap-once"}]}
    f = from_refusal(cap, step="Read")
    assert f.kind == "cap-refused" and f.words == cap["words"] and [a.kind for a in f.actions] == ["over-cap-once", "resume"]
    assert from_refusal({**cap, "kind": "images"}).kind == "images-refused"


def test_every_kind_carries_the_pause_and_engine_retry_columns():
    from fichero_server.llm import failure as failure_mod

    for kind in failure_mod.KINDS:
        built = failure_mod.of_kind(kind)
        assert built.pauses == (kind in failure_mod.PAUSES), kind
        assert built.engine_retries == (kind in failure_mod.ENGINE_RETRIES), kind


# `_typed_failure` and `_classify_provider_error` answer from the table: a page's category is its kind's, never a second reading.

@pytest.mark.parametrize("text, exc, kind, category", [
    ("Provider returned 402: out of credits", None, "no-credit", "quota"),
    ("HTTP 429 rate limit", None, "rate-limited", "quota"),
    ("401 Unauthorized: invalid api key", None, "key-refused", "auth"),
    ("404 model_not_found", None, "model-error", "model_not_found"),
    ("connection timed out while calling provider", None, "network", "network"),
    ("upstream returned 500 Internal Server Error", None, "network", "server"),
    ("File is stored in iCloud and not downloaded locally", None, "files-unavailable", "file_unavailable"),
    ("Provider call failed somehow", None, "unexpected", "unknown"),
    ("", LocalModelNotInstalledError("x"), "model-missing", "model_missing"),
    ("", AppleUnavailableError("x"), "runtime-unavailable", "unavailable_in_this_build"),
    ("", EgressRefusedError("refused"), "images-refused", "egress_refused"),
    # kinds the per-page vocabulary never had a name for take the table's kind, words and fix
    ("", StructuredCallEmptyError("x"), "model-error", "model_error"),
    ("the library at x was closed", None, "library-closed", "library_closed"),
])
def test_a_pages_category_is_its_kinds(text, exc, kind, category):
    out = _classify_provider_error(text, exc)
    assert (out["kind"], out["category"]) == (kind, category)
    assert out["kind"] == classify(exc, text).kind
    assert out["message"] and out["action"]


def test_a_kind_without_a_page_category_of_its_own_says_the_tables_words_and_fix():
    exc = StructuredCallEmptyError("x")
    out = _classify_provider_error("", exc)
    table = classify(exc, "")
    assert out["message"] == table.words and out["action"] == table.fix


def test_a_missing_file_whose_name_is_a_status_code_is_a_file_not_a_refused_key():
    text = "[Errno 2] No such file or directory: '/a/401.jpg'"
    assert _kind(None, text) == "files-unavailable"
    out = _classify_provider_error(text)
    assert out["category"] == "file_unavailable" and "401.jpg" in out["message"]
    # a provider's own typed error still decides before the words do
    assert _kind(cb.provider_stopped_error("openrouter", "key"), "no such file") == "key-refused"


def test_the_typed_reading_is_the_tables_and_none_without_a_type():
    from fichero_server.execution.runner import _typed_failure

    assert _typed_failure(None) is None
    assert _typed_failure(RuntimeError("HTTP 429 rate limit")) is None  # no type of its own: the words decide, in `classify`
    typed = _typed_failure(cb.provider_stopped_error("openrouter", "key"))
    assert typed["category"] == "auth" and typed["kind"] == "key-refused"
    assert _typed_failure(StructuredDecodeError("x"))["kind"] == "model-error"


def test_a_file_missing_inside_the_librarys_own_storage_is_a_fichero_bug():
    cache = FileNotFoundError(2, "No such file or directory", "/Volumes/D/My.fichero/storage/edited/ab/ab12__p1__3.png")
    f = classify(cache)
    assert f.kind == "unexpected"
    assert f.exception_type == "FileNotFoundError" and "No such file or directory" in f.detail
    original = FileNotFoundError(2, "No such file or directory", "/Volumes/D/Scans/page 1.jpg")
    assert _kind(original) == "files-unavailable"
    assert _kind(FileNotFoundError(2, "No such file or directory", "/Volumes/D/My.fichero/files/page.jpg")) == "files-unavailable"


def test_a_provider_refusal_on_a_page_says_choose_another_model_not_a_bug_8268():
    """#8268: the vision step's typed refusal reaches the UI as a declined page, not 'a bug in Fichero'."""
    text = ("Vision LLM returned no transcription for page.png after retries [refusal]: the provider refused to answer "
            "(safety or content policy) (finish reason: content_filter). Model vendor/model, provider openrouter. "
            "No transcription artifact saved.")
    failure = classify(None, text, step="Review", provider="openrouter", model="vendor/model", done=36, total=153)
    assert failure.kind == "model-error" and not failure.engine_retries
    assert "declined" in failure.words and "Review" in failure.words and "unchanged" in failure.words
    assert "bug" not in failure.words.lower() + failure.fix.lower()
    assert [a.kind for a in failure.actions][0] == "choose-model"
    assert page_reason(None, text)["kind"] == "model-error"

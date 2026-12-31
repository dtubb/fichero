"""The diff-identity helpers live in queue_diffs; queue re-exports the very same objects (#9194)."""
import pytest

from fichero_builder import queue, queue_diffs

NAMES = ["patch_id", "diff_sections", "file_patch_ids", "same_refused_diffs", "refused_files", "named_files", "whole_names"]


@pytest.mark.parametrize("name", NAMES)
def test_queue_reexports_the_queue_diffs_object(name):
    assert getattr(queue, name) is getattr(queue_diffs, name)
    assert getattr(queue_diffs, name).__module__ == "fichero_builder.queue_diffs"

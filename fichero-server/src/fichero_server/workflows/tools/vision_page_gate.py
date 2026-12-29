"""Which page gate and slot kind a vision page takes (#8314)."""
from __future__ import annotations


def page_gate_and_slot_kind(vision_mode, lines_read_by, kraken_recognition_model, llm_config):
    """(page gate factory, whether the page takes a remote slot). A hosted model's page takes a remote slot and never waits on
    Kraken's memory gate (`vision_slot(remote=)`). Reading onto Kraken's lines with a hosted model (`lines_read_by="model"`, no
    local recognition model) runs nothing local per page, so it is not held to the Kraken page gate either."""
    from fichero_server.workflows.builder import _is_remote_model
    from fichero_server.workflows.tools.vision_base import one_page_at_a_time

    remote = _is_remote_model(llm_config)
    cloud_lines = vision_mode == "kraken" and lines_read_by == "model" and not kraken_recognition_model and remote
    local_kraken = vision_mode == "kraken" and not cloud_lines
    return one_page_at_a_time("kraken" if local_kraken else None), (vision_mode != "kraken" or cloud_lines) and remote

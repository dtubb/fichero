"""A failed Hugging Face trainer reports its exit code, page count and a bounded tail, not the page filenames (#8310)."""
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parents[3] / "src/fichero_server/training/hf_kraken_train.py"


def test_a_failed_trainer_names_no_page_files_and_stays_short(tmp_path):
    data, out, bin_dir = tmp_path / "data", tmp_path / "out", tmp_path / "bin"
    data.mkdir()
    bin_dir.mkdir()
    for n in range(1000):
        (data / f"collection_page_{n:04d}.xml").write_text("<PcGts/>")
    ketos = bin_dir / "ketos"
    ketos.write_text("#!/bin/sh\necho 'CUDA out of memory'\nexit 3\n")
    ketos.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    done = subprocess.run([sys.executable, str(SCRIPT), "--data", str(data), "--out", str(out),
                           "--device", "cpu"], capture_output=True, text=True, env=env)
    assert done.returncode != 0
    assert "exited 3 on 1000 pages" in done.stderr and "CUDA out of memory" in done.stderr
    assert "collection_page_" not in done.stderr
    assert len(done.stderr) < 3000

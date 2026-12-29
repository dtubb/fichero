"""A failed Hugging Face trainer reports its exit code, page count and a bounded tail, not the page filenames (#8310)."""
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parents[3] / "src/fichero_server/training/hf_kraken_train.py"

# A stand-in for Kraken's `ketos` command group: it echoes the manifest's size, then fails the way a trainer does,
# with every argument in the exception (so a message built from it would carry the page list).
FAKE_KETOS = '''
import sys


class Cli:
    def add_command(self, command, name=None):
        pass

    def main(self, args, prog_name, standalone_mode):
        manifest = args[args.index("-t") + 1]
        print("manifest lines:", len(open(manifest).read().splitlines()))
        print("CUDA out of memory", file=sys.stderr)
        raise RuntimeError("failed: " + " ".join(args) + open(manifest).read())


cli = Cli()
'''


def test_a_failed_trainer_names_no_page_files_and_stays_short(tmp_path):
    data, out, fake = tmp_path / "data", tmp_path / "out", tmp_path / "fake"
    data.mkdir()
    (fake / "kraken" / "ketos").mkdir(parents=True)
    (fake / "kraken" / "__init__.py").write_text("")
    (fake / "kraken" / "ketos" / "__init__.py").write_text(FAKE_KETOS)
    (fake / "kraken" / "ketos" / "recognition.py").write_text("train = object()\n")
    for n in range(1000):
        (data / f"collection_page_{n:04d}.xml").write_text("<PcGts/>")
    env = {**os.environ, "PYTHONPATH": str(fake)}
    done = subprocess.run([sys.executable, str(SCRIPT), "--data", str(data), "--out", str(out),
                           "--device", "cpu"], capture_output=True, text=True, env=env)
    assert done.returncode != 0
    assert "exited 1 on 1000 pages" in done.stderr and "CUDA out of memory" in done.stderr
    assert "manifest lines: 1000" in done.stderr + done.stdout
    assert "collection_page_" not in done.stderr
    assert len(done.stderr) < 3000

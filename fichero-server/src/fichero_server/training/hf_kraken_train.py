# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["kraken==7.1.1"]
# ///
"""Fine-tune a Kraken reader INSIDE a Hugging Face Job (#5398). Shipped with Fichero; sent as the
Job's script by `training.hf_jobs`, never edited per run.

    --data  a training set made by `training.kraken_set` (PAGE XML beside each photograph,
            manifest.json), with the base reader under base/
    --out   where the checkpoints and the best model go; synced home after the Job
    --base  the base reader's file name under data/base/ (none: train from nothing)

The held-out pages are not in --data: they stay home and are scored there. Exits non-zero when
there is nothing to train on, so the Job fails with a reason rather than finishing empty.
"""
import argparse
import collections
import contextlib
import glob
import os
import re
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--data", required=True)
parser.add_argument("--out", required=True)
parser.add_argument("--base", default="")
parser.add_argument("--name", default="model")
parser.add_argument("--device", default="cuda:0")
# Lines a step; the engine picks it for the hardware (`compute.tune.kraken-batch-fits-the-gpu`, #5527).
parser.add_argument("--batch", type=int, default=16)
args = parser.parse_args()

pages = sorted(glob.glob(os.path.join(args.data, "*.xml")))
print(f"{len(pages)} pages of training lines", flush=True)
if not pages:
    sys.exit(f"no training pages under {args.data}")
os.makedirs(args.out, exist_ok=True)
# ketos runs in this process (as the engine's own trainer does), with the pages in a manifest (`ketos train -t`): no
# child process, and no filename on a command line or in an error (#8310).
if not re.fullmatch(r"cpu|mps|cuda(:[0-9]+)?", args.device):
    sys.exit(f"unknown --device {args.device!r}")
if not re.fullmatch(r"[A-Za-z0-9_.-]+", args.name) or (args.base and not re.fullmatch(r"[A-Za-z0-9_.-]+", args.base)):
    sys.exit("--name and --base are plain file names")
manifest = os.path.join(args.out, "pages.txt")
with open(manifest, "w", encoding="utf-8") as listing:
    listing.write("\n".join(pages) + "\n")
argv = ["-d", args.device, "--workers", "4"]
if args.device.startswith("cuda"):
    argv += ["--precision", "16-mixed"]
# One schedule and an epoch ceiling for every base (`compute.tune.kraken-schedule-is-fixed`, #5448): a base that
# carries a cosine schedule (PP-OCRv6) has an infinite step count under early stopping with no ceiling, and ketos
# stops at once.
argv += ["train", "-f", "page", "-q", "early", "-N", "50", "--min-epochs", "5", "--lag", "5",
         "--schedule", "constant", "-B", str(args.batch), "-p", "0.9", "-o", os.path.join(args.out, args.name),
         "-t", manifest]
if args.base:
    argv += ["-i", os.path.join(args.data, "base", args.base), "--resize", "union"]


class Tee:
    """Echo ketos's output to the Job log as it comes and keep the last lines for a failure message."""

    def __init__(self, stream):
        self.stream, self.tail, self.partial = stream, collections.deque(maxlen=20), ""

    def write(self, text):
        self.stream.write(text)
        self.stream.flush()
        *whole, self.partial = (self.partial + text).split("\n")
        self.tail.extend(whole)
        return len(text)

    def flush(self):
        self.stream.flush()


tee = Tee(sys.stdout)
code = 0
try:
    from kraken.ketos import cli
    from kraken.ketos.recognition import train

    cli.add_command(train, name="train")  # the bundled app may carry no entry-point metadata
    with contextlib.redirect_stdout(tee), contextlib.redirect_stderr(tee):
        cli.main(args=argv, prog_name="ketos", standalone_mode=False)
except SystemExit as stop:
    code = stop.code if isinstance(stop.code, int) else (0 if stop.code is None else 1)
except BaseException as error:  # the type only: a message may carry the arguments
    tee.tail.append(type(error).__name__)
    code = 1
if code:
    last = list(tee.tail) + ([tee.partial] if tee.partial else [])
    sys.exit(f"ketos train exited {code} on {len(pages)} pages; last output:\n" + "\n".join(last)[-2000:])

# Remote Compute — Targets, installing and connecting — Design Spec (#TBD)

> Milestone: remote-compute
> Manual: TBD — "Adding a place to run work": the four kinds of place; what you need before you
> start (an account, a key, Docker on the far machine); what Fichero does for you and the one
> thing it cannot (your second factor); what the coloured dot on a row means; sessions and
> their time limit; removing a place and what is cleaned up.
>
> Design-led (Testing Constitution). **Status: DRAFT — first pass 2026-09-20; revised
> 2026-10-03 against the maintainer's rulings (`remote-compute.md`, "Ruled 2026-10-03";
> the review appendix in `remote-compute.md`).** A slice of the compute set: read `remote-compute.md` first. Each
> behaviour carries its own tag and issue; the parts built since 2026-10-03 (training here and on
> Hugging Face Jobs, reading at scale) are tagged where they are (corrected 2026-10-04). **VERIFIED / INFERRED** for our code; **CITED / UNVERIFIED** for
> outside services, with S-numbers from "Sources" in `remote-compute.md`.

## Intent

A researcher adds a place to run work once, in Settings, in words they recognise: *a Linux
machine*, *a cluster*, *Hugging Face*. Fichero does everything it honestly can: fetches the
right version of the server, starts it, pairs with it, checks what it can run. Where a person
must act (approving a second factor, pasting a public key into a cluster's account page) it
says exactly what to do and waits. A row never shows green unless Fichero has just reached the
place and had an answer. On a cluster, Fichero never pretends a server is there: it shows
jobs, and sessions with their time left.

**Fichero itself drives the cluster (ruled 2026-10-04).** No agent is involved. Fichero holds its
own SSH (`compute.connect.ssh-in-process`), with the key in the Keychain and the second factor
passing through its own UI. It downloads its released image into the project folder, installs it
and updates it (`compute.image.the-image-is-the-only-install`), stages packages and models onto `/project`
by Globus or a data-transfer node, never a login node (`compute.connect.stage-on-the-login-node`, `compute.connect.models-staged-before-a-job`), submits,
watches (Activity rows), fetches and lands the results, and cleans up. An agent only ever drives
Fichero through its MCP tools, as a person drives it through the screens
(`compute.target.every-step-has-an-mcp-tool`).

**The reference flow (Rorqual, connected by hand on 2026-10-04).** Adding a cluster in Settings ›
Compute is these six steps, each shown in the app, and nothing is submitted from it
(`compute.targets.add-submits-nothing`): make a dedicated key (`compute.secret.fichero-makes-the-key`);
add it to CCDB, guided (`compute.secret.ccdb-guided`); the first login, through the password and the
second factor (`compute.connect.second-factor-passes-through`); one connection kept open
(`compute.connect.one-connection-reused`); a check that really checks, on the login node only
(`compute.connect.check-really-checks`); and the target stored with no secret
(`compute.target.no-secret-in-the-record`).

## What exists today

- **A cluster as a reference, never a secret.** `HpcClusterConfig`: SSH host alias, username,
  remote base folder, partition, account, port (VERIFIED
  `workflows/remote_jobs.py:147-168`). It assumes the person's own `~/.ssh/config`, agent and
  keys.
- **Saved as one JSON value** in the app settings table under `hpc.clusters`, keyed by cluster
  id; no table, no migration (VERIFIED `api/routes/ai/hpc.py:50-53`, `:68-81`). Saving and
  deleting need the owner (`:207-250`). A change is broadcast as `hpc.updated` (`:84-91`).
- **"Test" does not test.** `POST /api/hpc/clusters/{id}/test` returns the `ssh … sinfo` command
  it would run and `ok: true` whenever the form is valid (VERIFIED `:253-285`). The
  provider-keys spec exists because of this same fault in another place (#4816: a green check
  that checked nothing).
- **Five MCP tools** wrap these routes (VERIFIED `fichero-mcp/tests/test_mcp_server.py:78-82`).
  **No app screen** does. Issue #4907 (open): the test route has no undo surface.
- **A remote mode for the server** that refuses any bind but loopback and reports itself on
  the health route (VERIFIED `security/remote_backend.py:92-133`).
- **A manual recipe** for a far server over an SSH forward, which overwrites the Mac's own
  token file because the app has nowhere to keep a second one (VERIFIED
  `docs/contributor_manual/remote-backend-acenet.md:82-96`).
- **Pairing exists**: a one-time link or QR code carrying a short-lived code and a certificate
  pin; a paired device gets its own token (`guide/15-remote-engines.md`, the Tailscale section; the Mac makes the link in Settings → Sharing → Add Device).
- **Where keys live is ruled**: for a local engine, the app's own Keychain, pushed to the
  engine on connect (`ai/ai-settings.md` (section K), "Two stores of truth").
- **A host for each library** is not built (#2573, open). Today the app has one engine address
  for everything.
- **The release build is sandboxed**; only the debug build is not (project record, corrected
  on disk 2026-09-19: `FicheroRelease.entitlements`). INFERRED consequence: the engine, a child
  of the app, cannot read `~/.ssh` or reach the person's SSH agent.

## The design (proposed)

### One list of machines

A **compute target** is a record in one list. The same list is, later, the list of machines a
project can live on (#2573), so there is never a second "remote machine" setting.

| Field | Meaning |
|---|---|
| `target_id`, `name` | identity; the name the person gave it |
| `kind` | `this-mac` · `fichero-mac` · `local-container` · `linux-machine` · `slurm-cluster` · `huggingface` |
| `address` | how it is reached: nothing; a tailnet name (another Mac running Fichero, a Linux machine); an SSH host, user and port; nothing (Hugging Face) |
| `credential_ref` | the *name* of a secret in the one key store. Never the secret. |
| `remote_base_dir` | where Fichero may write there (`<base>/fichero/…`); absolute |
| `scheduler` | for a cluster: partition, account, default GPU request, default time limit |
| `operator_note` | who runs the place and where it is, in a sentence the consent sheet shows ("Digital Research Alliance of Canada; hosted in Canada; not designated for sensitive data") |
| `last_checked`, `last_result`, `capabilities` | the last real check, its outcome, and what the server there reported |

`this-mac` always exists and cannot be removed. It is the far side of the no-network job loop
(`remote-compute.md`, "How this is tested"), and the first place training is offered when the
model fits (ruled 2026-10-03: Kraken and YOLO train on a 16 GB Mac).

**Another Mac you own** (`fichero-mac`; maintainer, 2026-10-10): a Mac of the person's that runs Fichero
(an M4 with 16 GB, an M4 iMac with 24 GB), reached over their tailnet, is a place to train and to read,
gently: it runs work only when that Mac is idle (ruled 2026-10-10) and within any further window its owner sets, never fills its
disk, and gives the model back. A Mac shared with someone else (a family member's) says so, and its owner
agrees to it once, in words.

**Order of building** (ruled 2026-10-03): **Hugging Face** first, because it needs only a token
and is known to run training reliably (#5398); then a **Slurm cluster** (ACENET); then a
**Linux machine** and the local container. Sessions come after all three.

### What Fichero does on each kind

| Step | A Linux machine | A Slurm cluster | Hugging Face |
|---|---|---|---|
| Needs beforehand | SSH access; Docker installed there. Fichero does **not** install Docker or Tailscale: it checks and says what is missing. | an account and an allocation; Apptainer (the clusters provide it) | an account with credit; a fine-grained token |
| Credential | a key Fichero makes, for install and upkeep; then a paired-device token for the API | a key Fichero makes; the public half goes on the cluster's account page; **the second factor stays with the person** | the token |
| Install | pull the image of **this app's engine version**; start it with the port mapped to the machine's loopback and a data folder mounted; read back a one-time pairing link; pair | on a data-transfer node, or uploaded from the Mac (never a login node): place the image once as an Apptainer file into `<base>/fichero/images/<version>.sif`; make the model cache folder. Nothing is started. | nothing |
| Reach | `tailscale serve` on that machine if it is on the person's tailnet; otherwise an SSH forward Fichero keeps open | SSH for submit, poll and fetch; an SSH forward through the login node for a session | HTTPS |
| Check | health route answers; versions match; `capabilities` read | SSH login succeeds; `sinfo` answers for the partition; the `.sif` of this version is present; the base folder is writable | token is valid; has permission to run jobs; credit is not zero |
| Remove | stop and remove the container; ask before deleting the data folder | ask before deleting `<base>/fichero/`; cancel nothing silently: running jobs are listed first | revoke nothing; forget the token |

### The key Fichero keeps

The person's own SSH set-up is out of reach of a sandboxed app (INFERRED), and a cluster's
unattended path needs a dedicated, restricted key in any case (CITED, S4). So, for each target
that uses SSH, Fichero makes a key pair. The private half is a secret in the one key store.
The public half is shown with a Copy button and the words for where to put it (the far
machine's `authorized_keys`; or the Alliance account page). Fichero's server speaks SSH itself,
in process, through a library; it does not shell out to the system's `ssh`. **This is the
largest unproven step in this slice and is tried first** (question 1).

### The second factor

On Alliance clusters a second factor is required for every SSH login and cannot be turned off
(CITED, S3). So:

- The **first** connection of a working session needs the person. Fichero shows "Approve the
  sign-in on your phone" (or asks for the code) and waits. It never stores a factor.
- Fichero keeps **one** connection open and runs everything through it, so the person is asked
  once, not once for each command.
- When that connection drops, work that needs it **pauses and says why**. Jobs already on the
  cluster keep running; they do not need the Mac.
- **Automation nodes** are the cluster's sanctioned unattended path: by written request, a key
  restricted to named commands from named addresses, no port forwarding (CITED, S4). Fichero
  can use one for submit, poll and fetch, so that overnight batch work needs no person. It
  cannot use one for a session. Fichero supports this as a setting on the target
  (`automation_host`), and the manual says how to ask for it. It is not required.

### Sessions

*Deferred* until after the first training path (2026-10-03).

A session is a job that serves a model and is reached through a forward. Its row shows
*queued*, *starting*, *ready, 2 h 41 min left*, *ended*. When it ends, its provider row goes
with it, and anything that was using it fails with "the session on *name* ended", never with a
timeout. Details of what is served are in `jobs-and-fine-tuning.md`.

### Versions

A target's server is always the image of the **same engine version as the app**. After an app
update, a Linux machine's row reads "Server is 2026.09.19, this app is 2026.10.02: Update",
and work is refused until it is updated, because a job's package and its results are only
guaranteed to mean the same thing at one version. On a cluster, the new `.sif` is fetched
beside the old; old ones are removed when no job names them.

## Behaviors

All [GAP]: designed, not built.

### The list

- `compute.target.one-list` — **[GAP]** (#5238) compute targets live in one list, read and written through one
  set of routes (`/api/compute/targets`), with `kind` telling them apart. *Data:* one app-wide
  settings value `compute.targets` (JSON, keyed by `target_id`), the same shape of storage the
  clusters use today; a table only when → #2573 needs it. *Existing data:* see the next line.
  *Test:* save, list, read, delete for each kind; owner required for save and delete.
- `compute.target.saved-clusters-carry-over` — **[GAP]** (#5238) on first read after the change, every entry
  under `hpc.clusters` becomes a target of kind `slurm-cluster` with the **same id**, its
  `host_alias` kept as the SSH host, `credential_ref` empty (so its row reads "Needs a key"),
  and the old value is left in place until one successful save of the new one, then removed.
  The `/api/hpc/*` routes and the five `fichero_hpc_*` MCP tools are renamed to the new ones;
  no alias is kept (foundation question 14). *Existing data:* converted, never dropped.
  *Test:* a settings table seeded with two old clusters yields two targets with the same ids;
  a second read changes nothing; a malformed old value is reported and left untouched.
- `compute.target.this-mac-is-a-target` — **[GAP]** (#5238) a target of kind `this-mac` always exists, cannot be
  removed, and runs a job by the same steps as any other target, with a local folder as the far
  side. *Data:* `<server state dir>/compute/this-mac/`. *Test:* the whole job loop in `pytest`
  with no network and no container.
- `compute.target.no-secret-in-the-record` — **[GAP]** (#5238) a target record holds the name of a secret and
  never the secret; the routes never return one; the change broadcast never carries one.
  *Test:* save a target with a credential; assert the stored JSON, the route's answer, the
  `compute.updated` event and the server log contain no part of it.
  A cluster's record holds the user, the host, the account and the project path (for example
  `/project/def-dtubb`), and the name of its key.

- `compute.targets.add-submits-nothing` — **[GAP]** (#5454, #5238) adding and checking a cluster
  never submits a job: everything runs on the login node, and only commands that read. *Test:* on
  the SSH-and-Slurm fixture, the add-and-check flow's command log holds no `sbatch` or `srun`.
- `compute.target.every-step-has-an-mcp-tool` — **[PARTIAL]** (#5454) every cluster step has an MCP
  tool, so an agent drives Fichero and never the cluster: make the key, add, check, install or update
  the image, stage models, submit, status, fetch and land, cancel, and clean up. Built:
  `fichero_hpc_clusters`, `fichero_hpc_configure_cluster`, `fichero_hpc_delete_cluster`,
  `fichero_hpc_test_cluster` (today a dry run that returns a command and executes nothing) and
  `fichero_hpc_dry_run_submit`. Missing: the rest.
- `compute.target.change-is-audited-and-undoable` — **[GAP]** (#5238) adding, changing and removing a target are
  registered actions with an inverse; "check" and "install" are recorded as non-undoable, by
  name, with the reason. This closes the part of → #4907 that concerns these routes. *Test:*
  `scripts/check_undo_coverage.py` is green for every `/api/compute/*` route.

Where targets appear in Settings (`compute.target.lives-in-ai-settings`) moved to the one Settings home, `ai/ai-settings.md` ("Where work runs"), on 2026-10-04.

### Checking

- `compute.connect.check-really-checks` — **[PARTIAL]** (#5238, #5454; `POST /api/hpc/clusters/{id}/check` now runs the steps live over the open connection (hostname, `diskusage_report`, `module avail apptainer`, `sinfo`, `sshare`), each passed, failed with its reason, or not tried; the old `POST .../test` is still the dry run that returns a command and says so, `api/routes/ai/hpc.py`, and is not yet removed). Test: `fichero-server/tests/unit/remote_read/test_cluster_check.py`. "Check" reaches the target and reports what answered.
  `ok` is true only if every step for that kind (the table above) succeeded just now. The
  answer lists each step with *passed*, *failed: reason* or *not tried*. It never returns a
  command it "would" run as if that were a result. *Existing data:* the present dishonest
  `test` route is replaced by this one. *Test:* against the SSH-and-Slurm fixture: all pass; with
  the fixture's scheduler stopped: SSH passes, `sinfo` fails, `ok` is false.
  On an Alliance cluster the check runs on the login node only and reports, each as passed or failed
  with its answer: the hostname; storage from `diskusage_report` (home, scratch and project, with
  their quotas and use); Apptainer from `module avail apptainer` and its version; the GPU types from
  `sinfo`, including MIG slices (a small model fits a slice); and fair share from `sshare` for each
  account (for example `def-dtubb_gpu` and `def-dtubb_cpu`). Reference: Rorqual, 2026-10-04 (H100
  80 GB and MIG slices of 10, 20 and 40 GB; a 10 TB project).
- `compute.connect.dot-means-checked` — **[GAP]** (#5238) a row is green only when the last check passed **and**
  is recent; otherwise it shows when it last passed, or what failed. Opening Settings does not
  by itself contact a cluster (that would trigger a second-factor prompt). *Test:* pure Swift
  rule over `last_checked` and `last_result`.
- `compute.connect.version-must-match` — **[GAP]** (#5238) work is refused on a target whose server version is
  not this app's engine version, with a message naming both and offering "Update". *Data:* the
  version stamp both sides already carry (`harness/release-and-versioning.md`). *Test:* a fake
  target reporting another version refuses a job before anything is sent.

### A Linux machine

- `compute.target.add-linux-machine` — **[GAP]** (#5238) adding a Linux machine takes: a name, an SSH host, a
  user. Fichero makes the key, shows the public half and where to put it, waits for "Done",
  then checks. *Test:* click-around against a local SSH container.
- `compute.connect.install-on-linux-machine` — **[GAP]** (#5238) "Install" pulls the image of this engine
  version, starts it with the port mapped to `127.0.0.1` on that machine and a data folder
  mounted, reads back a one-time pairing link from the container, pairs, and stores the paired
  token as the target's API credential. If Docker is missing it stops at the first step and
  says "Docker is not installed on *host*"; Fichero installs neither Docker nor Tailscale.
  *Test:* in automation, against a Docker-in-Docker host: ends paired and green; with Docker
  absent: stops with that message and changes nothing.
- `compute.connect.reach-by-tailnet-or-forward` — **[GAP]** (#5238) if the machine's tailnet name is given and
  answers, Fichero uses `https://<name>` through `tailscale serve`, as the transport rules
  allow; otherwise it opens and keeps an SSH forward to the machine's loopback. It never uses
  `tailscale funnel` and never asks the machine to listen on a public interface. *Test:* pure
  test on the choice; a guardrail greps the install commands for `funnel` and `0.0.0.0`.
- `compute.target.add-local-container` — **[GAP]** (#5238) "This Mac, in a container (for testing)" is one
  button: it needs Docker Desktop running, fetches the cpu image, starts it, pairs, and ends
  green with "No GPU". If the sandboxed build may not drive Docker (foundation question 9), the
  same sheet instead shows one command with a Copy button and an address field. *Test:* the
  click-around leg of the walkthrough.

### Another Mac you own

- `compute.target.add-fichero-mac` — **[GAP]** (#5238) adding another Mac takes its tailnet name; that Mac's
  Fichero shows a pairing code, the person confirms it, and the paired token is the target's credential (the
  device pairing `device-connection-auth-design` describes, over `tailscale serve`, never `funnel`). Nothing is
  installed: that Mac runs the same Fichero, and `compute.connect.version-must-match` holds.
- `compute.target.macs-share-a-run` — **[GAP]** (#5942; owner vision 2026-10-20; needs `ai.where.one-egress-gate` #5368 and `ai.where.runs-on-is-honoured` #5589 first) several paired Macs can share one run's pages: each Mac that lends compute takes the next page (pull, not a fixed split), loads each heavy model once (`activity.run.stage-by-stage-no-model-juggling`, per Mac), and its results land in the owning project through the one writer. A Mac that leaves mid-run gives its pages back to the queue; the run is one Activity row with a per-Mac breakdown; a Mac lends only inside its own run window and only with a compute grant from its owner (separate from a library role), and every Mac in the run runs the same engine version. Test (to write): two fake Mac targets pull 6 pages; one leaves after 1: its unfinished pages go back and the other finishes them; each loads its heavy model once; one row shows both Macs.
- `compute.target.mac-is-endpoint-and-batch` — **[GAP]** (#5951; Fable cloud review 2026-10-20, verdict ## 664; prerequisites `ai.where.one-egress-gate` #5368 and `ai.where.runs-on-is-honoured` #5589; pairing `compute.target.add-fichero-mac` #5238; egress class `compute.target.mac-pages-stay-yours`) Another Mac of the person's is both an endpoint (its engine's model server over the paired connection, place "your machine") and a batch target (shards of pages through the same send/submit/statuses/fetch/cancel surface as Hugging Face and Slurm, `compute.hpc.slurm-target`), each on that Mac's own lane; the how beneath `compute.target.macs-share-a-run`. Test (to write): a fake paired Mac serves one page as an endpoint and a 3-page shard as a batch target through the same surface, each on its own lane.
- `compute.target.mac-run-window` — **[GAP]** (#5238) work there runs only while that Mac is idle (ruled
  2026-10-10), within any further window its owner sets (overnight, a disk floor); work waits outside it, saying which rule holds it, as the
  local lane's gentle training already does on this Mac.
- `compute.target.fit-by-that-macs-memory` — **[GAP]** (#5238, #5641) whether a model fits is decided by that
  Mac's memory, reported by its own engine, never this Mac's: a 7–8B vision model at 4-bit fits the 24 GB iMac
  where it does not fit this 8 GB Mac. `compute.memory.too-big-refused-up-front` reads the target's numbers.
- `compute.target.mac-trains-and-gives-back` — **[GAP]** (#5238) a training job sent there carries its training
  set (the HTTPS carrier, `compute.transfer.https-write-half`), runs through that Mac's own training route
  (Kraken, YOLO) under its gentle checks, and comes back as a result package that lands in this project, its
  card naming the Mac it trained on.
- `compute.target.mac-pages-stay-yours` — **[GAP]** (#5238) pages sent to another Mac of the person's are an
  egress class of their own ("your own machine", `where-models-run.md` open question 2), asked once per project;
  a Mac shared with someone else is named as such in that question.

### A Slurm cluster

- `compute.secret.fichero-makes-the-key` — **[PARTIAL]** (#5238; ruled by the manager 2026-10-17: engine-folder storage replaces the Keychain, because the engine may be remote and the app's Keychain would be on the wrong Mac; `POST /api/hpc/clusters/{id}/key/make`, 409 if one exists; `GET .../key/public` shows the public half again; tests `fichero-server/tests/unit/api/test_routes_hpc.py` `TestMakeTheKey` and `TestThePrivateKeyStaysInTheEngineFolder`, `tests/unit/remote_read/test_ssh_second_factor.py`; the app's Add-a-cluster sheet is `AddClusterSheet`, parse-checked only) for an SSH target Fichero makes an Ed25519 key pair
  with the system `ssh-keygen` (`-N ''`: **no passphrase**). The private half is stored as a plain file, 0600, in a
  0700 folder `hpc-keys/<cluster>/` of the engine's state folder. It is readable by processes running as that person
  (the same exposure as `~/.ssh`); the cluster's second factor is what guards it. No route ever returns the private
  half (only `/key/public`), it is never in a library export, sync or backup bundle (only the key module and its routes
  name the folder; a test fails if another module does), and deleting the cluster or its key deletes it. The public
  half is shown with Copy, to be added to the person's **own** cluster account, and can be shown again.
  *Existing data:* none; saved clusters have no key and read "Needs a key". *Test:* create, read public half twice
  (same), delete the cluster, assert the key file and its folder are gone; assert the modes.
  One key per cluster, in a file of its own.

- `compute.secret.ccdb-guided` — **[PARTIAL]** (#5454, #5238; `AddClusterSheet` copies the public half and links the account page, parse-checked only; the automatic retry while a new key reaches the clusters is not built) adding the public key to the cluster account
  (CCDB on the Alliance) is guided in the app: the public half is copied, and the account page is
  linked. A new key can take minutes to reach the clusters, so the app says so and retries the
  connection on its own until it is accepted or the person stops it. *Test:* the SSH fixture
  refuses the key twice, then accepts it: the attempt shows "waiting for the key to reach the
  cluster", retries, and connects.
- `compute.secret.never-in-a-recipe` — **[GAP]** (#5238, #4950) a recipe names a step's place only as
  `runs_on: cluster` (or `gpu-service`); the host, the person's account and the key belong to the
  person's target (key in the Keychain), bound by the project (`source.recipe.runs-on-binds-to-a-target`).
  A recipe that carries a host, an account, a key or a token is refused when it is checked, naming
  the field. *Test:* a recipe with an `ssh_key` or `user` field fails the recipe check.
- `compute.connect.ssh-in-process` — **[PARTIAL]** (#5238; ruled 2026-10-17) the engine runs the system's `ssh` as a
  subprocess (one ControlMaster connection, no new dependency; asyncssh ruled out), never from `~/.ssh`:
  the key is the one the app pushes into the engine's own state folder (`hpc-keys/<cluster>/id_ed25519`, mode
  0600, under `FICHERO_BASE_PATH`), passed with `-i` and `IdentitiesOnly`. That folder is inside the app's
  container, so it works in the sandbox. The open connection's socket lives in `hpc-ssh` beside it (mode 0700, refused if a symlink or owned by another user); when that path is too long for a unix socket (about 100 bytes) it is a per-user `/tmp/fichero-ssh-<uid>` with the same checks, and a pre-created folder is refused, never used. *Existing data:* `SshShell` (`remote_read/slurm_target.py`) and the one
  argv builder `remote_jobs.build_ssh_command`, which is also what "show me what will run" displays. Not yet:
  a check against the SSH fixture in the sandboxed build. *Test:* `fichero-server/tests/unit/remote_read/test_ssh_second_factor.py`.
- `compute.connect.second-factor-passes-through` — **[PARTIAL]** (#5238; ruled 2026-10-17) when the far side asks for a
  second factor (or a key passphrase), `ssh` runs Fichero's `SSH_ASKPASS` helper, which hands ssh's own prompt text to
  the engine over a private socket; the engine holds it as a pending prompt the app lists and answers
  (`GET /api/hpc/prompts`, `POST /api/hpc/prompts/{id}`); the answer goes back to ssh and is stored nowhere. A
  refusal, a time-out or a wrong answer ends the attempt with a typed failure naming the reason. The master is opened
  without `BatchMode` (which would forbid asking); every later command reuses it. *Test:*
  `fichero-server/tests/unit/remote_read/test_ssh_second_factor.py` (a fake ssh with a keyboard-interactive step:
  the prompt text reaches the broker, a right answer connects, a wrong or refused one raises). The app's sheet is written (`HpcSignInService`, `HpcSignInSheet`, parse-checked, NOT built or run); nothing presents it yet because the Add-a-cluster row is not built.
  For a push factor (Duo), the app says to approve on the phone. The app says which credential is
  being asked for, because a wrong key passphrase falls back to the account password (seen on
  Rorqual, 2026-10-04).
- `compute.connect.one-connection-reused` — **[GAP]** (#5238) all commands to one cluster go through one open
  connection, so the person is asked for a second factor once for each working session. When
  it drops, anything that needs it pauses with "Sign in to *name* again"; jobs already on the
  cluster are unaffected. *Test:* ten commands, one authentication on the fixture's log; drop
  the connection mid-poll: job state becomes *waiting for sign-in*, not *failed*.
  The connection is kept open for a working session (4 hours in the reference flow, like
  ControlMaster), and the target's row says when it expires.
- `compute.connect.automation-host-optional` — **[GAP]** (#5238) a cluster target may name an automation host.
  Then submit, poll and fetch use it with the restricted key and need no person; sessions and
  anything needing a forward still use the ordinary login. *Test:* with the fixture's
  restricted-key account: submit and fetch pass; opening a forward is refused and reported as
  "this cluster's automation path does not allow sessions".
- `compute.connect.stage-on-the-login-node` — **[GAP]** (#5238) "Install" on a cluster never runs on a login node (`compute.hpc.nothing-heavy-on-a-login-node`):
  place the image of this version, pulled from CI onto a data-transfer node or uploaded from the Mac, as `<base>/fichero/images/<version>.sif`; create
  `<base>/fichero/models/` and `<base>/fichero/jobs/`. It starts nothing. Login-node fetches are withdrawn (S1; the 2026-10-17 ACENET ruling: staging never on the login node). The Mac uploads the `.sif` when no data-transfer node is available. *Test:* on the fixture: the three paths exist afterwards; a second install is
  a no-op.
- `compute.connect.models-staged-before-a-job` — **[GAP]** (#5238) a model a job needs is fetched into the
  target's model cache, placed by Globus or a data-transfer node, **before** the job is submitted, never from a login node or from inside the
  job. The card's licence rule applies to this fetch exactly as to a fetch on the Mac. *Test:*
  a job naming an absent model triggers one staging step first; with the fixture's compute
  container cut off from the network, the job still runs.

### Hugging Face

- `compute.target.add-huggingface` — **[PARTIAL]** (#5238) *Built in part (#5398): the token is Fichero's `huggingface` provider key, refused by name when missing; the permission check when it is added is not built.* adding Hugging Face takes a fine-grained token. Check
  reports the account name, whether the token may run jobs and write to the person's own
  repositories, and whether there is credit. The token is a secret in the one key store.
  *Test:* against a recorded API: a read-only token reads "cannot run jobs".
- `compute.target.huggingface-dry-run` — **[PARTIAL]** (#5398, owner 2026-11-30: test thoroughly before any real account is used) *Built: `POST /api/reading-at-scale/dry-run` and `remote_read.job.dry_run`; tested in `fichero-server/tests/unit/training/test_hf_jobs_end_to_end.py`. Not built: the app's button that offers it.* before a read is sent to Hugging Face Jobs the person can see exactly what would be sent: the image, the script and its arguments, the inputs (pages, shards, package size), the hardware, the time limit, the price an hour and the longest the run can take. It makes the same refusals as a start (no yes, the app's places, no token), and queues, sends and spends nothing.
  *Test:* a dry run starts no Job on the stand-in, makes no bucket and no job row, and is refused without the yes.
- `compute.target.huggingface-says-where` — **[GAP]** (#5238) the Hugging Face target's `operator_note` is fixed
  text: a company in the United States; material sent is held on its servers. The consent
  sheet shows it. *Test:* pure.

### Sessions

- `compute.session.is-a-job-with-a-clock` — **[GAP]** (#5238) starting a session submits a job with a time limit
  the person chose (default 3 hours, because short interactive jobs start soonest; CITED, S2).
  The row shows *queued*, *starting*, *ready, time left*, *ended*. *Data:* a job record of kind
  `session` (see `jobs-and-fine-tuning.md`). *Test:* fixture: states in order; the clock counts
  from the scheduler's start time, not the submit time.
- `compute.session.forward-to-loopback` — **[GAP]** (#5238) a session's model server listens on the compute
  node's loopback. Fichero reaches it by a forward that jumps through the login node to that
  node. If the cluster does not allow that jump, the session is refused with that reason; the
  server is **not** made to listen more widely as a way round it. *Test:* fixture: the
  forward works; the model server's socket is loopback only.
- `compute.session.ends-cleanly` — **[GAP]** (#5238) when a session ends (time limit, cancel, or the cluster
  ends it) its provider row disappears, anything using it fails with "the session on *name*
  ended", and the forward is closed. *Test:* cancel mid-request: the caller gets that typed
  error within the poll interval.
- `compute.session.never-silently-restarted` — **[GAP]** (#5238) Fichero does not start a new session on its own
  when one ends. It offers "Start again". A session costs an allocation, and on Hugging Face
  money. *Test:* after end, no job is submitted without a call.
- `compute.session.project-stays-on-the-mac` — **[GAP]** (#5458) during a session the project stays
  on the Mac: the cluster works only on the packages it is sent and returns results, and never
  holds the project. (Ruled 2026-10-04.)

### Removing

- `compute.target.remove-lists-what-is-there` — **[GAP]** (#5238) removing a target first lists what Fichero put
  there (images, cached models, job folders, a running container, running or queued jobs) with
  sizes, and asks what to delete. Queued and running jobs are never cancelled without being
  named. *Test:* fixture with one running job: removal is refused until the job is cancelled
  or the person chooses "leave it running and forget this target".

## Accessibility identifiers

- `compute.targets.section` — **[GAP]** (#5238) the "Where work runs" section
- `compute.targets.add` — **[GAP]** (#5238) the Add… control; `compute.targets.add.kind.<kind>` — each kind
- `compute.target.row.<id>` — a row; `compute.target.row.<id>.status` — its dot and text
- `compute.target.<id>.check`, `.install`, `.update`, `.remove`, `.copy-public-key`
- `compute.session.<id>.start`, `.cancel`, `.time-left`

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Verified by |
|---|---|---|---|
| `compute.targets.add` | Add… | Add a place to run work | [unbuilt] |
| `compute.target.<id>.check` | Check | Connect now and report what answered | [unbuilt] |
| `compute.target.<id>.install` | Install | Put this version of the Fichero server there | [unbuilt] |
| `compute.target.<id>.copy-public-key` | Copy Public Key | Copy the key to paste into the other machine | [unbuilt] |
| `compute.target.<id>.remove` | Remove… | See what Fichero put there, then remove it | [unbuilt] |
| `compute.session.<id>.start` | Start Session… | Serve a model there for a few hours | [unbuilt] |

Every string goes through the String Catalog. No needless toggles: a target has no "enabled"
switch; it is there or it is removed.

## Test matrix

| Leg | This slice? | Pins | File |
|-----|-------------|------|------|
| Pure rule (Swift) | y | row status from `last_checked`/`last_result`; reach choice; version refusal wording | a new `compute` group under the Swift unit tests |
| Availability (Swift) | y | the section and Add are reachable | same |
| Backend (pytest) | y | the list; carry-over of saved clusters; no secret in record, answer, event or log; real check against fakes | `fichero-server/tests/unit/api/`, `tests/unit/workflows/` |
| Fixture (continuous integration) | y | SSH with a second step; one connection reused; restricted key; staging; sessions | `.github/workflows/` with the Slurm-and-SSH containers (CITED, S18) |
| MCP / CLI | y | renamed tools and generated commands reach the new routes | `fichero-mcp/tests/`, `fichero-cli/tests/` |
| Click-around (Mac) | y | add the local container; add a Linux machine against a local SSH container | `fichero/Tests/UI/` |

## Open questions

1. **Answered** (design lead 2026-10-04, applying the spec's lean): Yes, run the half-day trial before cutting the cluster slice, and fall back to a small helper outside the sandbox if it fails. **Trial first: SSH from the sandboxed build, in process, with a key from the Keychain, and
   a second factor passed through.** Half a day, against a throwaway SSH server. If it fails,
   the fallback is a small helper outside the sandbox, which is a release question. *Proposal:
   run the trial before cutting the cluster slice.*
2. **Answered** (design lead 2026-10-04, applying the spec's lean): Try it once on the maintainer's account and record the answer per cluster. **May a person SSH to a compute node where their job runs, on Alliance clusters?** The
   session design depends on it. *Proposal: the maintainer, or whoever holds the account, tries
   it once and we record the answer by cluster.*
3. **Answered** (design lead 2026-10-04, applying the spec's lean): Try it once on the maintainer's account and record the answer per cluster. **May an Apptainer image be fetched on a login node?** *Proposal: same one-time trial; the
   upload-from-the-Mac fallback is specified either way.*
4. **Answered** (design lead 2026-10-04, applying the spec's lean): Agreed: Fichero checks and says what is missing. **Fichero does not install Docker or Tailscale on someone else's machine.** *Proposal:
   agreed; it checks, and says what is missing.*
5. **Answered** (design lead 2026-10-04, applying the spec's lean): Three hours, changeable when starting a session. **Default session length: three hours.** *Proposal: agreed; changeable when starting one.*

## Triaged from the backlog (2026-10-04)
- `connection.cli-transport-fails-closed` — **[GAP]** (#4083) the CLI reaches the server over UDS or pinned HTTPS and never unverified HTTP; client.py:459-461 still defers SPKI pinning (#4468).

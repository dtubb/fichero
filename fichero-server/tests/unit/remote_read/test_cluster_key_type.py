"""The cluster key's type, its replacement and the exchange `ssh` negotiated (`crypto.ssh.key-type-by-capability`,
`crypto.ssh.replace-key`, `crypto.ssh.test-connection-says-the-exchange`, #5238). A fake `ssh` and `ssh-keygen` are
put first on PATH: no real cluster is contacted."""
from __future__ import annotations

import stat

import pytest

from fichero_server.remote_read import ssh_prompts as sp
from fichero_server.workflows.remote_jobs import HpcClusterConfig

CLUSTER = HpcClusterConfig(cluster_id="rorqual", name="Rorqual", host_alias="rorqual", username="u",
                           remote_base_dir="/project/def-lab/u", account="def-lab")

HYBRID = "ssh-mldsa44-ed25519@openssh.com"

# `ssh -Q key` lists $FAKE_KEYS; `-v` prints $FAKE_KEX; a login succeeds when the -i key's file holds $FAKE_GOOD.
FAKE_SSH = """#!/bin/sh
case " $* " in *" -Q key "*) tr ' ' '\\n' < "$FAKE_DIR/keys"; exit 0 ;; esac
case " $* " in *" -O exit "*) exit 0 ;; esac
case " $* " in *" -v "*) echo "debug1: kex: algorithm: $(cat "$FAKE_DIR/kex")" >&2 ;; esac
while [ $# -gt 0 ]; do [ "$1" = "-i" ] && key="$2"; shift; done
grep -q "$(cat "$FAKE_DIR/good")" "$key.pub" 2>/dev/null && exit 0
echo "Permission denied (publickey)." >&2
exit 255
"""

FAKE_KEYGEN = """#!/bin/sh
while [ $# -gt 0 ]; do
  case "$1" in -t) t="$2"; shift ;; -b) b="$2"; shift ;; -f) f="$2"; shift ;; esac
  shift
done
echo "KEY $t $b" > "$f"
echo "$t AAAA$b-$(od -An -N4 -tx1 /dev/urandom | tr -d ' ') fichero" > "$f.pub"
"""


@pytest.fixture
def fake(tmp_path, monkeypatch):
    bindir, state = tmp_path / "bin", tmp_path / "state"
    bindir.mkdir()
    state.mkdir()
    for name, body in (("ssh", FAKE_SSH), ("ssh-keygen", FAKE_KEYGEN)):
        f = bindir / name
        f.write_text(body)
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bindir}:/usr/bin:/bin")
    monkeypatch.setenv("FAKE_DIR", str(state))
    monkeypatch.setenv("FICHERO_BASE_PATH", str(tmp_path / "base"))
    (state / "good").write_text("NOTHING")
    (state / "kex").write_text("curve25519-sha256")

    def has(*keys):
        (state / "keys").write_text(" ".join(keys))

    def good(text):
        (state / "good").write_text(text)

    def kex(text):
        (state / "kex").write_text(text)

    has("ssh-ed25519")
    return type("Fake", (), {"has": staticmethod(has), "good": staticmethod(good), "kex": staticmethod(kex)})


ALL = (HYBRID, "ecdsa-sha2-nistp384", "ssh-rsa", "ssh-ed25519")


@pytest.mark.parametrize(
    "keys, expected, file_name",
    [
        (ALL, "mldsa", "id_mldsa"),
        (ALL[1:], "ecdsa-p384", "id_ecdsa"),
        (ALL[2:], "rsa-3072", "id_rsa"),
        (ALL[3:], "ed25519", "id_ed25519"),
    ],
)
def test_the_strongest_type_the_local_tools_can_make_is_chosen(fake, keys, expected, file_name):
    fake.has(*keys)
    made = sp.make_cluster_key("rorqual")
    assert made.key_type == expected
    assert sp.cluster_key_path("rorqual").name == file_name and sp.cluster_key_path("rorqual").exists()
    assert sp.cluster_key_type("rorqual") == expected
    assert made.public_key == sp.public_key("rorqual")
    assert ("weakest" in made.note) == (expected == "ed25519")


def test_the_hybrid_is_asked_for_by_the_name_ssh_lists(fake):
    fake.has("ssh-ed25519", HYBRID)
    sp.make_cluster_key("rorqual")
    assert HYBRID in sp.cluster_key_path("rorqual").read_text()


def test_an_explicit_type_is_made_and_one_the_tools_cannot_make_is_refused_in_words(fake):
    fake.has(*ALL)
    assert sp.make_cluster_key("a", "ecdsa-p384").key_type == "ecdsa-p384"
    fake.has("ssh-ed25519")
    with pytest.raises(RuntimeError, match="cannot make"):
        sp.make_cluster_key("b", "rsa-3072")
    with pytest.raises(ValueError, match="not a key type"):
        sp.make_cluster_key("c", "dsa")


def test_an_existing_id_ed25519_is_still_found_and_not_renamed(fake):
    fake.has(*ALL)
    old = sp.store_cluster_key("rorqual", "-----" + "BEGIN OPENSSH PRIVATE" + " KEY-----\nk\n")
    assert old.name == "id_ed25519"
    assert sp.cluster_key_path("rorqual") == old and sp.cluster_key_type("rorqual") == "ed25519"
    with pytest.raises(sp.KeyExists):
        sp.make_cluster_key("rorqual")
    assert old.exists()


def test_replace_key_deletes_the_old_pair_only_after_the_new_key_logs_in(fake):
    fake.has(*ALL)
    fake.good("ssh-ed25519")
    sp.make_cluster_key("rorqual", "ed25519")
    old_public = sp.public_key("rorqual")
    made = sp.start_replace_key("rorqual")  # the strongest type
    assert made.key_type == "mldsa" and made.public_key != old_public
    assert sp.public_key("rorqual") == old_public  # the old pair is untouched while the new one waits
    assert sp.cluster_key_path("rorqual").exists()

    fake.good("mldsa44")
    assert sp.finish_replace_key("rorqual", CLUSTER) == "mldsa"
    assert sp.cluster_key_type("rorqual") == "mldsa" and sp.public_key("rorqual") == made.public_key
    assert not sp.cluster_key_path("rorqual").with_name("id_ed25519").exists()
    assert not sp.cluster_key_path("rorqual").with_name("id_ed25519.pub").exists()
    assert sp.pending_replace_key("rorqual") is None


def test_a_failed_replace_key_login_keeps_the_old_pair_and_says_why(fake):
    fake.has(*ALL)
    fake.good("ssh-ed25519")
    sp.make_cluster_key("rorqual", "ed25519")
    old_public = sp.public_key("rorqual")
    made = sp.start_replace_key("rorqual")
    fake.good("NOTHING")  # the new public half was not added at the cluster
    with pytest.raises(sp.ReplaceFailed, match="Permission denied"):
        sp.finish_replace_key("rorqual", CLUSTER)
    assert sp.cluster_key_type("rorqual") == "ed25519" and sp.public_key("rorqual") == old_public
    assert sp.pending_replace_key("rorqual") == made.public_key  # still waiting: add it, then try again


def test_replace_key_without_a_started_replacement_is_refused(fake):
    fake.has(*ALL)
    with pytest.raises(sp.ReplaceFailed, match="no new key is waiting"):
        sp.finish_replace_key("rorqual", CLUSTER)


def test_the_exchange_line_is_parsed_for_a_post_quantum_and_a_plain_sample():
    pq = "debug1: kex: algorithm: mlkem768x25519-sha256\ndebug1: kex: host key algorithm: ssh-ed25519\n"
    plain = "debug1: kex: algorithm: curve25519-sha256\n"
    sntrup = "debug1: kex: algorithm: sntrup761x25519-sha512@openssh.com\n"
    assert sp.parse_exchange(pq) == ("mlkem768x25519-sha256", True)
    assert sp.parse_exchange(plain) == ("curve25519-sha256", False)
    assert sp.parse_exchange(sntrup)[1] is True
    assert sp.parse_exchange("no kex line") == ("", False)


def test_the_exchange_is_read_from_one_verbose_ssh_run(fake):
    fake.has(*ALL)
    fake.kex("mlkem768x25519-sha256")
    sp.make_cluster_key("rorqual", "ed25519")
    fake.good("ssh-ed25519")
    assert sp.negotiated_exchange(CLUSTER) == ("mlkem768x25519-sha256", True)
    fake.kex("curve25519-sha256")
    assert sp.negotiated_exchange(CLUSTER) == ("curve25519-sha256", False)


def test_the_routes_make_replace_and_audit(fake, client):
    fake.has(*ALL)
    fake.good("ssh-ed25519")
    cid = client.post("/api/hpc/clusters", json={"name": "R", "host_alias": "r", "username": "u",
                                                 "remote_base_dir": "/p", "account": "def-lab"}).json()["cluster_id"]
    made = client.post(f"/api/hpc/clusters/{cid}/key/make", json={"key_type": "ed25519"}).json()
    assert made["key_type"] == "ed25519" and "weakest" in made["note"]
    new = client.post(f"/api/hpc/clusters/{cid}/key/replace").json()
    assert new["key_type"] == "mldsa" and new["public_key"] != made["public_key"]
    refused = client.post(f"/api/hpc/clusters/{cid}/key/replace/confirm")
    assert refused.status_code == 409 and "old key stays in use" in refused.json()["detail"]
    assert client.get(f"/api/hpc/clusters/{cid}/key/public").json()["public_key"] == made["public_key"]
    fake.good("mldsa44")
    done = client.post(f"/api/hpc/clusters/{cid}/key/replace/confirm")
    assert done.status_code == 200 and done.json()["public_key"] == new["public_key"]

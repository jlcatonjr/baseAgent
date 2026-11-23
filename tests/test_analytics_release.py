"""baseagent.analytics.releases (plan P2, metaplan C4): signed release records, coverage, the CLI, the server gate and
the operator signing helper. Every key here is a THROWAWAY generated in a temporary folder; KEY_DIR, RELEASE_DIR and
PINNED_KEYS are monkeypatched to it. No real release record is written or signed."""
from __future__ import annotations

import base64
import datetime as dt
import gzip
import hashlib
import http.client
import json
import os
import pathlib
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics import releases, results  # noqa: E402

KEY_ID = "operator-k1"
NOW = dt.datetime(2026, 10, 30, 12, 0, tzinfo=dt.timezone.utc)
SHA_A = hashlib.sha256(b"a").hexdigest()
SHA_B = hashlib.sha256(b"b").hexdigest()


@pytest.fixture
def keys(tmp_path, monkeypatch):
    """A throwaway Ed25519 key pinned as the only release key, and an empty release folder."""
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.generate()
    kd, rd = tmp_path / "keys", tmp_path / "repo" / "references" / "releases"
    kd.mkdir()
    rd.mkdir(parents=True)
    pem = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    (kd / f"{KEY_ID}.pub.pem").write_bytes(pem)
    monkeypatch.setattr(releases, "KEY_DIR", kd)
    monkeypatch.setattr(releases, "RELEASE_DIR", rd)
    monkeypatch.setattr(releases, "PINNED_KEYS", {KEY_ID: hashlib.sha256(pem).hexdigest()})
    priv = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    return {"key": key, "dir": kd, "rel": rd, "pub": kd / f"{KEY_ID}.pub.pem", "priv_pem": priv}


def body(**over) -> dict:
    rec = {"schema": "baseagent-release/v1", "id": "r1",
           "released_by": [{"name": "John", "date": "2026-10-29", "channel": "e-mail"},
                           {"name": "Kevin", "date": "2026-10-29", "channel": "meeting"}],
           "recorded_by": "operator", "recipients": ["collaborators"], "publication": "Collaborators only.",
           "expires": "2026-12-31", "revoked": False,
           "files": [{"path": "data/a.json", "sha256": SHA_A}, {"path": "data/journal_1.jsonl", "sha256": SHA_B}],
           "excluded": ["*journal*"]}
    rec.update(over)
    return rec


def sign(rec: dict, key, key_id: str = KEY_ID) -> dict:
    out = dict(rec)
    out["signature"] = {"scheme": "ed25519", "key_id": key_id, "sig": key.sign(releases.canonical(rec)).hex()}
    return out


def save(keys, rec: dict, name: str | None = None) -> pathlib.Path:
    p = keys["rel"] / f"{name or rec['id']}.json"
    p.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return p


# -- verify -----------------------------------------------------------------------------------------------------------
def test_a_valid_signature_verifies(keys):
    v = releases.verify(sign(body(), keys["key"]), now=NOW)
    assert v.ok and v.record["id"] == "r1", v.reason


def test_the_canonical_form_is_key_order_free_and_utf8():
    a, b = body(publication="Kollaboratoren — nur"), dict(reversed(list(body(publication="Kollaboratoren — nur").items())))
    assert releases.canonical(a) == releases.canonical(b)
    assert "—".encode() in releases.canonical(a) and b'"signature"' not in releases.canonical({**a, "signature": {}})


def test_another_keys_signature_is_refused(keys):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    v = releases.verify(sign(body(), Ed25519PrivateKey.generate()), now=NOW)
    assert not v.ok and "does not verify" in v.reason


@pytest.mark.parametrize("field,value", [("publication", "Open to all."), ("expires", "2099-01-01"),
                                         ("files", [{"path": "data/a.json", "sha256": SHA_B}]), ("recipients", ["anyone"])])
def test_a_tampered_field_is_refused(keys, field, value):
    rec = sign(body(), keys["key"])
    rec[field] = value
    v = releases.verify(rec, now=NOW)
    assert not v.ok and "does not verify" in v.reason


def test_an_added_field_is_refused(keys):
    rec = sign(body(), keys["key"])
    rec["note"] = "added after signing"
    assert not releases.verify(rec, now=NOW).ok


@pytest.mark.parametrize("expires,ok", [("2026-10-29", False), ("2026-10-30", True), ("2026-10-30T11:59:59Z", False),
                                        ("2026-10-30T13:00:00+00:00", True), ("2026-10-30T13:00:00", False),
                                        ("soon", False), (None, True)])
def test_expiry(keys, expires, ok):
    v = releases.verify(sign(body(expires=expires), keys["key"]), now=NOW)
    assert v.ok is ok, v.reason


def test_expired_against_the_real_clock(keys):
    v = releases.verify(sign(body(expires="2000-01-01"), keys["key"]))
    assert not v.ok and "expired" in v.reason


def test_a_revoked_release_is_refused(keys):
    v = releases.verify(sign(body(revoked=True), keys["key"]), now=NOW)
    assert not v.ok and "revoked" in v.reason


@pytest.mark.parametrize("rid", ["TEMPLATE", "template", "test-1", "Testing"])
def test_template_and_test_ids_are_refused_even_when_signed(keys, rid):
    v = releases.verify(sign(body(id=rid), keys["key"]), now=NOW)
    assert not v.ok and "template or test" in v.reason


def test_an_unsigned_record_is_refused(keys):
    assert releases.verify(body(), now=NOW).reason == "the record is unsigned"
    assert not releases.verify({**body(), "signature": {"scheme": "ed25519", "key_id": KEY_ID, "sig": ""}}, now=NOW).ok


@pytest.mark.parametrize("key_id,why", [("someone-else", "not a pinned"), ("../keys/" + KEY_ID, "not a plain"),
                                        ("..", "not a plain"), ("/etc/x", "not a plain"), ("test-key", "test key")])
def test_an_unknown_or_path_shaped_key_id_is_refused(keys, key_id, why):
    v = releases.verify(sign(body(), keys["key"], key_id=key_id), now=NOW)
    assert not v.ok and why in v.reason, v.reason


def test_a_key_planted_in_the_key_folder_is_not_pinned(keys):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    other = Ed25519PrivateKey.generate()
    (keys["dir"] / "planted.pub.pem").write_bytes(other.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    v = releases.verify(sign(body(), other, key_id="planted"), now=NOW)
    assert not v.ok and "not a pinned release key" in v.reason


def test_a_replaced_pinned_key_file_is_refused(keys):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    other = Ed25519PrivateKey.generate()
    keys["pub"].write_bytes(other.public_key().public_bytes(serialization.Encoding.PEM,
                                                            serialization.PublicFormat.SubjectPublicKeyInfo))
    v = releases.verify(sign(body(), other), now=NOW)
    assert not v.ok and "pinned sha256" in v.reason


def test_a_symlinked_key_file_is_refused(keys, tmp_path):
    real = tmp_path / "elsewhere.pem"
    real.write_bytes(keys["pub"].read_bytes())
    keys["pub"].unlink()
    os.symlink(real, keys["pub"])
    assert not releases.verify(sign(body(), keys["key"]), now=NOW).ok


def test_a_schema_invalid_record_is_refused(keys):
    rec = body()
    del rec["files"][0]["sha256"]
    v = releases.verify(sign(rec, keys["key"]), now=NOW)
    assert not v.ok and "not a valid baseagent-release/v1" in v.reason
    assert not releases.verify("not a dict").ok and not releases.verify(None).ok


def test_without_cryptography_everything_is_refused(keys, monkeypatch):
    rec = sign(body(), keys["key"])
    monkeypatch.setitem(sys.modules, "cryptography", None)
    v = releases.verify(rec, now=NOW)
    assert not v.ok and "cryptography" in v.reason and "fail-closed" in v.reason


def test_any_exception_fails_closed(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("unexpected")
    monkeypatch.setattr(releases, "_verify", boom)
    v = releases.verify(body())
    assert not v.ok and "RuntimeError" in v.reason


# -- check and covers -------------------------------------------------------------------------------------------------
def test_check_loads_and_verifies_by_id(keys):
    save(keys, sign(body(), keys["key"]))
    assert releases.check("r1", now=NOW).ok
    assert not releases.check("r2", now=NOW).ok


@pytest.mark.parametrize("rid", ["../r1", "r1/../r1", "..", ".hidden", "", "a/b", "r1.json\0", None])
def test_check_refuses_unsafe_ids(keys, rid):
    save(keys, sign(body(), keys["key"]))
    assert not releases.check(rid, now=NOW).ok


def test_check_refuses_a_renamed_record_and_a_symlink(keys, tmp_path):
    rec = sign(body(), keys["key"])
    save(keys, rec, name="r9")
    v = releases.check("r9", now=NOW)
    assert not v.ok and "different id" in v.reason
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps(rec))
    os.symlink(outside, keys["rel"] / "r1.json")
    assert not releases.check("r1", now=NOW).ok


def test_check_refuses_non_json_and_oversized_files(keys):
    (keys["rel"] / "bad.json").write_text("{not json")
    assert not releases.check("bad").ok
    (keys["rel"] / "big.json").write_bytes(b" " * (releases.MAX_RECORD_BYTES + 1))
    assert not releases.check("big").ok


def test_covers(keys, monkeypatch):
    save(keys, sign(body(), keys["key"]))
    monkeypatch.setattr(releases, "_now", lambda: NOW)
    v = releases.covers("data/a.json", SHA_A)
    assert v is not None and v.ok and v.record["id"] == "r1"
    assert releases.covers("data/a.json", SHA_B) is None                   # wrong sha256
    assert releases.covers("data/journal_1.jsonl", SHA_B) is None          # listed, but an excluded glob matches
    assert releases.covers("data/other.json", SHA_A) is None               # not listed
    for bad in ("/data/a.json", "./data/a.json", "data/../data/a.json", "data//a.json", "data\\a.json"):
        assert releases.covers(bad, SHA_A) is None
    assert releases.covers("data/a.json", SHA_A.upper()) is None and releases.covers("data/a.json", None) is None


def test_covers_applies_the_default_journal_exclusion_and_skips_invalid_releases(keys, monkeypatch):
    monkeypatch.setattr(releases, "_now", lambda: NOW)
    rec = body()
    del rec["excluded"]
    save(keys, sign(rec, keys["key"]))
    assert releases.covers("data/journal_1.jsonl", SHA_B) is None
    assert releases.covers("data/a.json", SHA_A) is not None
    save(keys, sign(body(id="r1", expires="2026-01-01"), keys["key"]))  # replace with an expired one
    assert releases.covers("data/a.json", SHA_A) is None
    save(keys, sign(body(id="r2", excluded=[]), keys["key"]))
    assert releases.covers("data/journal_1.jsonl", SHA_B).record["id"] == "r2"   # an explicit, signed decision


def test_the_defaults_are_the_pinned_operator_key():
    kd = ROOT / ".github" / "agents" / "references" / "authorized-verify-keys"
    assert releases.KEY_DIR == kd and releases.RELEASE_DIR == ROOT / "references" / "releases"
    assert set(releases.PINNED_KEYS) == {"jim-operator-2026-10", "opr-2026-11"}
    for kid in ("jim-operator-2026-10", "opr-2026-11"):
        assert hashlib.sha256((kd / f"{kid}.pub.pem").read_bytes()).hexdigest() == releases.PINNED_KEYS[kid]


def test_the_shipped_template_never_verifies_and_every_committed_record_is_signed():
    tpl = json.loads((ROOT / "references" / "releases" / "TEMPLATE.json").read_text())
    assert tpl["id"] == "TEMPLATE" and "signature" not in tpl
    assert not releases.verify(tpl).ok and not releases.check("TEMPLATE").ok
    # Since exp1-defaults-2026-11-12 (Jim, 12 Nov 2026) real records are committed. Each must carry a valid signature
    # by the pinned operator key: it verifies, or it fails only on revocation or expiry, which `verify` checks after
    # the signature. An unsigned, tampered or agent-written record fails here.
    for rid in releases.release_ids():
        if rid == "TEMPLATE":
            continue
        v = releases.check(rid)
        assert v.ok or v.reason == f"release {rid!r} is revoked" or v.reason.startswith(f"release {rid!r} expired ("), \
            (rid, v.reason)


# -- the CLI ------------------------------------------------------------------------------------------------------------
def test_cli(keys, capsys, monkeypatch):
    monkeypatch.setattr(releases, "_now", lambda: NOW)
    p = save(keys, sign(body(), keys["key"]))
    save(keys, body(id="r2"))                                      # unsigned
    assert releases.main(["list"]) == 0
    out = capsys.readouterr().out
    assert "VERIFIED  r1" in out and "REFUSED   r2" in out and "unsigned" in out
    assert releases.main(["check", "r1"]) == 0 and releases.main(["check", "r2"]) == 1
    assert releases.main(["verify", str(p)]) == 0
    assert releases.main(["verify", str(keys["rel"] / "missing.json")]) == 1
    capsys.readouterr()
    assert releases.main(["covers", "data/a.json", "--sha256", SHA_A]) == 0
    assert "COVERED" in capsys.readouterr().out
    assert releases.main(["covers", "../etc/passwd"]) == 1
    assert releases.main(["covers", "data/a.json", "--sha256", SHA_B]) == 1


def test_cli_covers_hashes_a_repository_file_without_printing_it(keys, capsys, monkeypatch, tmp_path):
    repo = keys["rel"].parents[1]
    (repo / "data").mkdir()
    (repo / "data" / "a.json").write_bytes(b"a")
    monkeypatch.setattr(releases, "REPO", repo)
    monkeypatch.setattr(releases, "_now", lambda: NOW)
    save(keys, sign(body(), keys["key"]))
    assert releases.main(["covers", "data/a.json"]) == 0
    out = capsys.readouterr().out
    assert SHA_A in out and "by release 'r1'" in out


# -- the server -----------------------------------------------------------------------------------------------------
def _get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", path, headers={"Host": f"127.0.0.1:{port}"})
    r = c.getresponse()
    return r.status, r.read()


def test_server_withholds_an_imported_experiment_without_a_valid_release_and_serves_it_with_one(keys, tmp_path,
                                                                                              monkeypatch):
    monkeypatch.setenv("BASEAGENT_RESULTS_REGISTRY", str(tmp_path / "reg" / "roots.json"))
    root = tmp_path / "root"
    for name, rid in (("released", "r1"), ("unreleased", "r-absent"), ("expired", "r-old")):
        d = root / name
        (d / "runs").mkdir(parents=True)
        man = {"schema": "baseagent-manifest/v1", "model": "m", "runs": [], "configs": [],
               "runs_table": {"path": "runs.jsonl.gz", "sha256": "0" * 64, "bytes": 0, "rows": 1},
               "source": {"adapter": "exp1"}, "release": {"id": rid}}
        (d / "manifest.json").write_text(json.dumps(man))
        (d / "runs.jsonl.gz").write_bytes(gzip.compress(b"{}\n"))
    save(keys, sign(body(expires=None), keys["key"]))
    save(keys, sign(body(id="r-old", expires="2000-01-01"), keys["key"]))
    rid = results.add_root(str(root), "r")["id"]
    holder = {}
    t = threading.Thread(target=results.serve, kwargs={"port": 0, "ready": lambda h: holder.update(h=h)}, daemon=True)
    t.start()
    for _ in range(100):
        if "h" in holder:
            break
        threading.Event().wait(0.02)
    port = holder["h"].server_address[1]
    try:
        assert _get(port, f"/api/file/{rid}/released/manifest.json")[0] == 200
        assert _get(port, f"/api/file/{rid}/released/runs.jsonl.gz")[0] == 200
        for name, why in (("unreleased", b"no release record"), ("expired", b"expired")):
            code, text = _get(port, f"/api/file/{rid}/{name}/manifest.json")
            assert code == 403 and b"withheld" in text and why in text, text
        # /api/experiments (S1): a withheld experiment is listed with its name, folder and reason only
        VALUE_FIELDS = {"counts", "checks", "runs", "runs_in_table", "phase", "configs", "seeds", "model"}
        code, text = _get(port, f"/api/experiments?root={rid}")
        exps = {e["rel"]: e for e in json.loads(text)["experiments"]}
        assert code == 200 and exps["released"]["runs"] == 1 and exps["released"]["counts"] is None
        for name, why in (("unreleased", "no release record"), ("expired", "expired")):
            e = exps[name]
            assert set(e) == {"rel", "name", "recorded", "status", "finished", "status_note"}, e
            assert e["status"].startswith("withheld: ") and why in e["status"] and not VALUE_FIELDS & set(e)
        (keys["rel"] / "r1.json").unlink()                       # the gate is re-checked on every request
        assert _get(port, f"/api/file/{rid}/released/manifest.json")[0] == 403
        e = {e["rel"]: e for e in json.loads(_get(port, f"/api/experiments?root={rid}")[1])["experiments"]}["released"]
        assert e["status"].startswith("withheld: ") and not VALUE_FIELDS & set(e)
    finally:
        holder["h"].shutdown()


# -- the operator signing helper (never the real key) --------------------------------------------------------------
HELPER = ROOT / "scripts" / "operator" / "sign_release.py"
SHELL = ROOT / "scripts" / "operator" / "sign-release.sh"


def _helper(args, stdin=b""):
    return subprocess.run([sys.executable, "-I", str(HELPER), *args], input=stdin, capture_output=True, timeout=60)


@pytest.mark.parametrize("encode", [lambda pem: pem, lambda pem: base64.b64encode(pem) + b"\n", lambda pem: pem.hex().encode()])
def test_the_helper_signs_what_releases_verifies(keys, encode, monkeypatch):
    # the helper always names the operator's key id; here that name points at the THROWAWAY key in the tmp key folder
    monkeypatch.setattr(releases, "_now", lambda: NOW)
    (keys["dir"] / "jim-operator-2026-10.pub.pem").write_bytes(keys["pub"].read_bytes())
    monkeypatch.setattr(releases, "PINNED_KEYS", {"jim-operator-2026-10": releases.PINNED_KEYS[KEY_ID]})
    p = save(keys, body())
    s = _helper(["summary", str(p)])
    assert s.returncode == 0 and b"released by  John" in s.stdout and b"payload      sha256" in s.stdout
    shown = next(x.split()[-1] for x in s.stdout.decode().splitlines() if x.startswith("payload"))
    assert shown == hashlib.sha256(releases.canonical(body())).hexdigest()
    r = _helper(["sign", str(p), str(keys["pub"]), shown], stdin=encode(keys["priv_pem"]))
    assert r.returncode == 0, r.stderr
    assert keys["priv_pem"] not in r.stdout + r.stderr and b"PRIVATE" not in r.stdout + r.stderr
    assert releases.check("r1").ok
    assert _helper(["sign", str(p), str(keys["pub"]), shown], stdin=keys["priv_pem"]).returncode == 1   # already signed


def test_the_helper_signs_only_the_payload_the_summary_showed(keys):
    p = save(keys, body())
    shown = next(x.split()[-1] for x in _helper(["summary", str(p)]).stdout.decode().splitlines() if x.startswith("payload"))
    save(keys, body(publication="Edited after review."))
    r = _helper(["sign", str(p), str(keys["pub"]), shown], stdin=keys["priv_pem"])
    assert r.returncode == 1 and b"changed after review" in r.stderr and "signature" not in json.loads(p.read_text())
    assert _helper(["sign", str(p), str(keys["pub"])], stdin=keys["priv_pem"]).returncode == 2       # no hash: usage
    r = _helper(["sign", str(p), str(keys["pub"]), "not-a-hash"], stdin=keys["priv_pem"])
    assert r.returncode == 1 and b"not a sha256" in r.stderr


def test_the_helper_refuses_a_key_that_is_not_the_pinned_one_and_templates(keys):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    other = Ed25519PrivateKey.generate().private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                       serialization.NoEncryption())
    p = save(keys, body())
    shown = hashlib.sha256(releases.canonical(body())).hexdigest()
    r = _helper(["sign", str(p), str(keys["pub"]), shown], stdin=other)
    assert r.returncode == 1 and b"not the private half" in r.stderr and "signature" not in json.loads(p.read_text())
    assert _helper(["sign", str(p), str(keys["pub"]), shown], stdin=b"").returncode == 1
    t = save(keys, {**body(id="TEMPLATE")})
    assert _helper(["summary", str(t)]).returncode == 1
    tpl = save(keys, {**body(id="r5"), "_about": "x"})
    assert _helper(["summary", str(tpl)]).returncode == 1


def test_the_signing_script_pins_the_helper_and_refuses_agent_sessions():
    text = SHELL.read_text()
    pin = next(line.split("=", 1)[1].split()[0] for line in text.splitlines() if line.startswith("HELPER_SHA256="))
    assert pin == hashlib.sha256(HELPER.read_bytes()).hexdigest()
    assert f"PUB_SHA256={releases.PINNED_KEYS['jim-operator-2026-10']}" in text
    assert 'sign "$FILE" "$PUB" "$PAYLOAD_SHA256"' in text          # the summary's payload hash is what is signed
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "CLAUDECODE": "1"}
    r = subprocess.run(["/bin/bash", "-p", str(SHELL), "references/releases/x.json"], env=env, capture_output=True,
                       text=True, timeout=30)
    assert r.returncode == 1 and "agent session" in r.stderr
    r = subprocess.run(["/bin/bash", str(SHELL), "references/releases/x.json"], env=env, capture_output=True, text=True,
                       timeout=30)
    assert r.returncode == 1 and "/bin/bash -p" in r.stderr

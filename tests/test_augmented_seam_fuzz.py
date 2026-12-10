"""Fuzz the native augmented decision seam (ports/c/core/ba_augmented.h and ports/cpp/include/baseagent/augmented.hpp)
with hostile and random reply lines, under AddressSanitizer and UndefinedBehaviorSanitizer.

In a native `--augmented` run the binary prints "ASK ..." and reads one reply line from its host with
fgets(buf, 64) + strtol, then fails closed to the rule's own pick unless the value is an integer in [0, n). Today's
host (experiments/battery/native_augmented_host.mjs) writes back only an integer, but nothing on the C side enforces
that, so this test feeds the seam what a hostile or careless host could send:
- overlong lines;
- huge and negative numbers;
- signs, whitespace and leading garbage;
- format specifiers;
- NUL bytes and high bytes;
- EOF;
- several thousand seeded random lines.

It checks, for every pick, that the result equals a Python model of fgets(64) + strtol + the range check, and that
the sanitizers report nothing.

Drivers: ports/c/tests/augmented_seam_fuzz.c and ports/cpp/tests/augmented_seam_fuzz.cpp. Skipped when clang is
absent (as tests/test_port_reach_c.py is). If AddressSanitizer cannot build or start here, the build falls back to
UndefinedBehaviorSanitizer alone and the test says so in its output rather than passing silently."""
import random
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CLANG, CLANGXX = shutil.which("clang"), shutil.which("clang++")
pytestmark = pytest.mark.skipif(CLANG is None or CLANGXX is None, reason="clang/clang++ not installed")

BUF = 64                      # the seam's `char buf[64]`: fgets reads at most 63 bytes per call
WS = b" \t\n\v\f\r"           # isspace() in the C locale
SAN_FULL = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
SAN_UB = ["-fsanitize=undefined", "-fno-sanitize-recover=all"]


def fgets_chunks(data: bytes):
    """What successive fgets(buf, 64, stdin) calls return: up to 63 bytes, ending after the first newline."""
    i = 0
    while i < len(data):
        nl = data.find(b"\n", i, i + BUF - 1)
        end = nl + 1 if nl != -1 else min(i + BUF - 1, len(data))
        yield data[i:end]
        i = end


def strtol10(chunk: bytes):
    """strtol(buf, &end, 10) as the seam uses it: None when no digits were consumed (end == buf)."""
    s = chunk.split(b"\0", 1)[0]                     # the C string ends at the first NUL
    i = 0
    while i < len(s) and s[i] in WS:
        i += 1
    sign = 1
    if i < len(s) and s[i] in b"+-":
        sign = -1 if s[i] == ord("-") else 1
        i += 1
    j = i
    while j < len(s) and 48 <= s[j] <= 57:
        j += 1
    return None if j == i else sign * int(s[i:j])    # overflow clamps to LONG_MAX/MIN: still out of [0, n)


def expected(data: bytes, calls: int):
    chunks = list(fgets_chunks(data))
    out = []
    for i in range(calls):
        n = 1 + i % 9
        rule = i % n
        v = strtol10(chunks[i]) if i < len(chunks) else None    # past the stream: EOF, fgets returns NULL
        out.append(f"{n} {rule} {v if v is not None and 0 <= v < n else rule}")
    return out


def hostile_stream(seed: int = 20261201) -> bytes:
    fixed = [
        b"0\n", b"8\n", b"-1\n", b"9\n", b"-0\n", b"+3\n", b"  2\n", b"\t\v\f 1\n", b"3abc\n", b"abc3\n",
        b"\n", b"", b"9" * 40 + b"\n", b"9" * 200 + b"\n", b"-" + b"9" * 30 + b"\n",
        b"%n%n%n%s%s%x\n", b"1%n\n", b"\x00 7\n", b"2\x00junk\n", b"\xff\xfe\x80 4\n",
        b"0x5\n", b"1e3\n", b"4.9\n", b" " * 62 + b"5\n", b" " * 63 + b"5\n", b"A" * 500 + b"\n",
        b"18446744073709551616\n", b"-9223372036854775809\n", b"2147483648\n",
    ]
    rng = random.Random(seed)
    alphabet = b"0123456789+- \t\r\x0b\x0c%nsx\x00\xff\x80abcXYZ.,;"
    rand = []
    for _ in range(3000):
        k = rng.choice([0, 1, 2, 3, 5, 8, 30, 62, 63, 64, 65, 127, 300])
        rand.append(bytes(rng.choice(alphabet) for _ in range(k)) + (b"\n" if rng.random() < 0.9 else b""))
    return b"".join(fixed + rand)


def build(tmp_path: Path, lang: str):
    """Build the driver with ASan+UBSan, or UBSan alone if ASan can't build or start. Returns (binary, flags)."""
    if lang == "c":
        cc, src, extra = CLANG, REPO / "ports/c/tests/augmented_seam_fuzz.c", []
    else:
        cc, src, extra = CLANGXX, REPO / "ports/cpp/tests/augmented_seam_fuzz.cpp", [
            "-std=c++17", f"-I{REPO / 'ports/cpp/include'}"]
    exe = tmp_path / f"seam_fuzz_{lang}"
    for flags in (SAN_FULL, SAN_UB):
        r = subprocess.run([cc, "-g", "-O1", *flags, *extra, str(src), "-o", str(exe)], capture_output=True, text=True)
        if r.returncode == 0 and subprocess.run([str(exe), "0"], capture_output=True).returncode == 0:
            return exe, flags
    pytest.fail(f"could not build {src.name} with sanitizers:\n{r.stderr[-2000:]}")


@pytest.mark.parametrize("lang", ["c", "cpp"])
def test_hostile_replies_fail_closed_without_memory_errors(tmp_path, lang, capsys):
    exe, flags = build(tmp_path, lang)
    data = hostile_stream()
    calls = len(list(fgets_chunks(data))) + 7          # the last seven picks meet EOF
    r = subprocess.run([str(exe), str(calls)], input=data, capture_output=True, timeout=120)
    err = r.stderr.decode("utf-8", "replace")
    assert "Sanitizer" not in err and "runtime error" not in err, err[-3000:]
    assert r.returncode == 0, err[-3000:]
    got = [ln for ln in err.splitlines() if ln and ln[0].isdigit()]
    assert got == expected(data, calls)
    with capsys.disabled():
        print(f"\n[{lang}] {calls} picks under {' '.join(flags)}")


def test_the_model_reads_overlong_lines_as_the_seam_does():
    # A 70-byte line is two fgets reads; the remainder of an overlong reply becomes the NEXT pick's input.
    data = b"7" * 70 + b"\n"
    assert [len(c) for c in fgets_chunks(data)] == [63, 8]
    assert expected(data, 2) == ["1 0 0", "2 1 1"]      # 777... is out of range; "7777777\n" is too (n = 2)

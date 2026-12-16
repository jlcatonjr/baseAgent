"""``survey-fetch <project> [--network] [--limit N]`` and ``survey-fetch <project> --scan`` (contract 4.4, 5.4,
13.10; design note ``docs/design/survey-fetch-receipts.design-note.md``, ruled 2026-12-12, and @security's conditions
SN-1 to SN-14): fetch the page of each evidence row that cites a fetch receipt and has none, look for the quotation,
and write the receipt that ``survey-quotecheck`` reads.

This is the only survey module that imports ``http.client``, ``socket``, ``ssl`` or ``urllib``, and the only one
that reads the clock (SN-1; rule 1.5's named exemption, operator ruling 2026-12-12): a receipt's ``fetched_at`` is a
fact about the fetch, and the limits below are deadlines.

- **Opt-in** (SN-1). Without ``--network`` the command is a dry run: it prints what it would fetch, opens no
  connection and writes nothing.
- **What is fetched** (SN-8). Only the ``url`` of an evidence row with a quotation whose ``locator`` is not a
  text-store locus (5.4), and whose receipt is not in ``evidence.receipts``. Never a URL from the command line or
  from fetched content, except a same-host ``Location`` header; the tool never edits a URL. The one URL it makes is
  a host's ``/robots.txt`` (SN-14).
- **Hosts** (SN-4). Only hosts on the allow-list file ``fetch_hosts`` names (a version 2 field, 13.10), compared
  exactly after lower-casing and IDNA. Gate S0 covers the file, and the command refuses unless S0 is ``CLEARED``,
  whatever its ``enforce`` and in a ``legacy`` study too; the bytes read must be the bytes S0 cleared.
- **The connection** (SN-2, SN-3, SN-6). ``https`` and port 443 only, no userinfo, no IP-literal host. The host is
  resolved once per run; every address must be global unicast; the connection goes to the checked address, the host
  name kept for SNI and ``Host``. TLS through ``ssl.create_default_context()``, host name checked, TLS 1.2 or later;
  no option turns it off. ``http.client`` directly: no proxy, cookie, ``Authorization``, ``.netrc``, client
  certificate or ``Referer``; a fixed generic ``User-Agent``.
- **Redirects** (SN-5). Same scheme, host and port only, at most 5, each hop checked again. Any other is not followed:
  the receipt says ``redirect-refused`` and its ``final_url`` is the stripped target.
- **Limits** (SN-7). Connect 10 s; 30 s wall-clock per URL across every hop and read, enforced at the socket before
  every receive and send (so headers, chunk framing and trailers are inside it); the body streamed and abandoned past
  5 MiB whatever ``Content-Length`` says; ``Accept-Encoding: identity`` and any other ``Content-Encoding`` refused;
  ``--limit`` rows a run (default 50, at most 500: the note's proposed numbers), each robots.txt fetch counting as
  one; one request at a time, at least 1 s apart per host.
- **robots.txt** (SN-14), fetched under the same guards: 4xx means allowed, 5xx, a timeout or any failure refused.
- **Content** (SN-9). ``text/html`` and ``text/plain`` only; anything else is ``not-text``, never read or parsed.
  HTML text through the standard library's ``html.parser``, without script, style, template, noscript and obviously
  hidden elements (operator ruling, 2026-12-12), nor iframe, noembed, noframes, title, SVG desc and title, and SVG
  elements hidden by presentation attributes (follow-up S2fl); decoding with a text codec and ``errors="replace"``.
- **Receipts** (SN-10, SN-11, SN-12). The thirteen fields of 4.4, no machine detail; ``reason`` from a closed list;
  ``final_url`` stripped of userinfo, query and fragment and length-capped; ``context`` the only fetched text kept.
  A new file only, named by its validated 24-hex id, in a folder reached from the repository root without a
  symbolic link, created ``O_EXCL|O_NOFOLLOW`` and put in place atomically; no receipt is overwritten or deleted. No
  page is cached (ruling Q8a); no archive copy is asked for (Q6a). ``found`` uses rule 1.10's fold only.
- **Output** (SN-12). Host and path only, never a query string, a header or exception text.
- **The scan** (SN-10). Every receipt written is scanned for the S-1, S-8 and S-5 patterns; a match is reported by
  class (never the text) and the run exits 1. ``--scan`` scans every receipt in the folder, offline.

Exit codes: a dry run exits 0, or 1 when the study, the receipts folder, the allow-list or the evidence file cannot
be used (an uncleared S0 is reported, not refused, in a dry run). A ``--network`` run exits 0 when every row was
handled, whatever the fetches' reasons, and 1 on a refusal, a receipt that could not be written, or a scan finding.
``--scan`` exits 1 on any finding. A usage error exits 2.
"""
from __future__ import annotations

import codecs
import datetime
import html.parser
import http.client
import io
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import stat
import sys
import time
import urllib.parse
import urllib.robotparser
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

from survey_core import (  # noqa: E402
    DEFAULT_ROOT, MAX_JSON_BYTES, Finding, SurveyUsageError, fold, load_json_strict, print_findings, q, read_capped,
    reason, refuse as _core_refuse, safe, sha256_bytes, symlink_components, usage_exit,
)
from survey_evidence import COLUMNS as EVIDENCE_COLUMNS, RECEIPT_KEYS, cites_receipt, receipt_id  # noqa: E402
from survey_gates import CLEARED, cleared_bytes, gate_status  # noqa: E402
from survey_ledger import check_ledger  # noqa: E402
from survey_provenance import MAX_INPUT_BYTES  # noqa: E402
from survey_quotecheck import folded_with_map  # noqa: E402
from survey_spec import load_study  # noqa: E402
from survey_tables import rows_from_bytes  # noqa: E402

PROG = "survey_fetch.py"
FETCH_HOSTS = "/fetch_hosts"
GATE = "S0"

#: SN-6: one fixed, generic User-Agent; robots.txt is matched against its product token.
USER_AGENT = "survey-fetch/1"
ROBOTS_AGENT = "survey-fetch"
#: SN-7's limits: connect 10 s, a 30 s deadline, the 5 MiB cap, 5 redirects and 1 s per host are SN-7's and SN-5's
#: own numbers.
CONNECT_TIMEOUT = 10.0
DEADLINE = 30.0
MAX_BODY = 5 * 1024 * 1024
MAX_REDIRECTS = 5
HOST_GAP = 1.0
#: The row limit's default and maximum: the design note's PROPOSED numbers (section 2); not ruled (13.11).
LIMIT_DEFAULT, LIMIT_MAX = 50, 500
_CHUNK = 64 * 1024
#: 4.4: "at most about 100 characters each side of the quote".
CONTEXT_MARGIN = 100
#: Not ruled; the tool's choices: the longest stored URL (SN-12's cap), the longest URL taken from a row at all, the
#: longest path shown on standard output.
MAX_STORED_URL = 2048
MAX_URL = 8192
MAX_SHOWN = 200
TEXT_TYPES = ("text/html", "text/plain")
NOT_TEXT = "not-text"
#: The closed list of a receipt's ``reason``: the design note's PROPOSED list (section 2), kept closed as SN-12
#: requires; the words themselves are not ruled (13.11).
REASONS = ("ok", "not-found", "http-error", "too-large", "not-text", "encoding-refused", "host-refused",
           "address-refused", "redirect-refused", "timeout", "tls-error", "robots-refused", "parse-error")
RID = re.compile(r"[0-9a-f]{24}")
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_NUMERIC_LABEL = re.compile(r"(?:0x[0-9a-f]*|[0-9]+)")
_URL_CHARS = re.compile(r"[\x21-\x7e]+")
REDIRECTS = (301, 302, 303, 307, 308)


class Refused(Exception):
    """A fetch that stopped: *why* is one word of :data:`REASONS`; *status* the HTTP status (0 with no response);
    *final_url* the URL to record (stripped), where it is not the row's own."""

    def __init__(self, why: str, status: int = 0, final_url: str | None = None):
        if why not in REASONS:
            raise ValueError("not a reason of the closed list")
        super().__init__(why)
        self.why, self.status, self.final_url = why, status, final_url


class UrlRefused(ValueError):
    """A URL refused before any network act. Its message is one fixed phrase of the tool's, never library text."""


# --------------------------------------------------------------------------- URLs and hosts (SN-2, SN-4, SN-8, SN-12)
def normalise_host(host: str) -> str:
    """The host as the allow-list compares it: lower-cased and IDNA-encoded (Python's IDNA 2003 codec), exactly
    (SN-4). Raises ValueError for anything that is not a DNS name: empty, a trailing dot, a wildcard, an underscore or
    other bad label, or an IP literal in any form."""
    if not isinstance(host, str) or host == "" or host.endswith(".") or "*" in host:
        raise ValueError("not a host name")
    try:
        ascii_host = host.lower().encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError("not a host name") from exc
    labels = ascii_host.split(".")
    if len(ascii_host) > 253 or not all(_HOST_LABEL.fullmatch(lb) for lb in labels):
        raise ValueError("not a host name")
    if _NUMERIC_LABEL.fullmatch(labels[-1]):  # 127.1, 0x7f.1, 2130706433: an address written as a name
        raise ValueError("an IP literal")
    return ascii_host


@dataclass(frozen=True)
class Target:
    host: str  # normalised
    target: str  # the request target: the URL's path and query, as written


def check_url(url: str) -> Target:
    """The URL's host and request target, or UrlRefused with a fixed phrase (SN-2): ``https``, port 443 (or none), no
    userinfo, an allow-list-comparable host that is not an IP literal, printable ASCII only (the tool never edits a
    URL, so it does not percent-encode one either)."""
    if not isinstance(url, str) or len(url) > MAX_URL or not _URL_CHARS.fullmatch(url):
        raise UrlRefused("not printable ASCII")
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
        hostname = parts.hostname or ""
    except ValueError:
        raise UrlRefused("malformed") from None
    if parts.scheme.lower() != "https":
        raise UrlRefused("not https")
    if "@" in parts.netloc or parts.username is not None or parts.password is not None:
        raise UrlRefused("userinfo")
    if parts.netloc.startswith("["):
        raise UrlRefused("an IP literal")
    if port not in (None, 443):
        raise UrlRefused("not port 443")
    try:
        host = normalise_host(hostname)
    except ValueError:
        raise UrlRefused("not an allowed host name") from None
    return Target(host, (parts.path or "/") + (f"?{parts.query}" if parts.query else ""))


def join_location(current: str, location: str) -> str:
    """A ``Location`` resolved against the URL that returned it, or UrlRefused (never library text; SN-12)."""
    try:
        return urllib.parse.urljoin(current, location)
    except ValueError:
        raise UrlRefused("malformed") from None


def strip_url(url: str) -> str:
    """A URL as a receipt or a line may show it (SN-12): scheme, host, port and path; never userinfo, query or
    fragment; printable ASCII; at most :data:`MAX_STORED_URL` characters. ``""`` when it cannot be read, when its
    host is not a host name :func:`normalise_host` accepts (control characters, DEL, C1 characters, spaces, an IP
    literal), or when the result is not printable ASCII."""
    try:
        parts = urllib.parse.urlsplit(url[:MAX_URL])
        host = normalise_host(parts.hostname or "")
        port = parts.port
    except ValueError:
        return ""
    scheme = parts.scheme.lower()
    netloc = host + (f":{port}" if port not in (None, 443) else "")
    path = urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=-._~")
    out = f"{scheme}://{netloc}{path}"[:MAX_STORED_URL]
    return out if _URL_CHARS.fullmatch(out) else ""


def shown(url: str) -> str:
    """Host and path, for standard output (SN-12)."""
    try:
        parts = urllib.parse.urlsplit(url[:MAX_URL])
        host = parts.hostname or ""
    except ValueError:
        return "(unreadable url)"
    path = urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=-._~")
    return safe(f"{host}{path}")[:MAX_SHOWN]


# --------------------------------------------------------------------------- addresses (SN-3)
_DENIED = tuple(ipaddress.ip_network(n) for n in (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12", "192.0.0.0/24",
    "192.0.2.0/24", "192.88.99.0/24", "192.168.0.0/16", "198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24",
    "224.0.0.0/4", "240.0.0.0/4",
    # ::/8 holds ::, ::1, the IPv4-compatible ::/96 and the IPv4-mapped ::ffff:0:0/96
    "::/8", "64:ff9b::/96", "64:ff9b:1::/48", "100::/64", "2001::/32", "2001:db8::/32",
    "2002::/16", "fc00::/7", "fe80::/10", "fec0::/10", "ff00::/8",
))


def address_ok(address: str) -> bool:
    """Whether *address* is global unicast (SN-3): loopback, RFC 1918, 100.64/10, 169.254/16 (the metadata address
    among them), 0/8, ``::/8`` (``::``, loopback, IPv4-compatible and IPv4-mapped forms), fc00::/7, fe80::/10,
    multicast, documentation ranges and the 6to4, Teredo and NAT64 forms are refused, as is anything that does not
    parse."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    if ip.version == 6 and ip.scope_id:
        return False
    if any(ip.version == n.version and ip in n for n in _DENIED):
        return False
    return ip.is_global and not ip.is_multicast


def system_resolver(host: str) -> list:
    """Every address the system resolves *host* to, for port 443 over TCP. Called once per host per run."""
    infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    return list(dict.fromkeys(info[4][0] for info in infos))


# --------------------------------------------------------------------------- the connection (SN-2, SN-3, SN-6, SN-7)
def tls_context() -> ssl.SSLContext:
    """``ssl.create_default_context()``: certificates and the host name checked; TLS 1.2 or later (SN-2)."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


class _DeadlineReader(io.RawIOBase):
    """The raw reader under ``http.client``'s response: every receive first checks the time left, and waits at most
    ``min(10 s, time left)`` (SN-7). The status line, headers, 1xx responses, chunk framing and trailers are all read
    through it, so none can outlast the deadline, however many receives it takes."""

    def __init__(self, owner, sock, remaining):
        self._owner, self._sock, self._remaining = owner, sock, remaining

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        left = self._remaining()
        if left <= 0:
            raise socket.timeout("the deadline passed")
        self._sock.settimeout(min(CONNECT_TIMEOUT, left))
        return self._sock.recv_into(buffer)

    def close(self) -> None:
        if not self.closed:
            super().close()
            self._owner._release()


class DeadlineSocket:
    """A connected socket wrapped so that every send and receive ``http.client`` makes is inside the deadline: it gives
    ``http.client`` a reader over :class:`_DeadlineReader`, never the socket's own file.

    As a real socket does with its ``makefile`` readers, it counts the readers it has handed out and closes the socket
    itself only when it is closed and every reader is closed too: ``http.client`` closes the connection as soon as a
    ``Connection: close`` response's headers are read, and the body is read after that, still under the deadline."""

    def __init__(self, sock, remaining):
        self._sock, self._remaining = sock, remaining
        self._readers, self._closed = 0, False

    def makefile(self, mode="rb", *args, **kwargs):
        if "w" in mode:
            raise ValueError("read only")
        if self._closed:
            raise OSError("the socket is closed")
        self._readers += 1
        return io.BufferedReader(_DeadlineReader(self, self._sock, self._remaining))

    def _release(self) -> None:
        self._readers -= 1
        if self._closed and self._readers <= 0:
            self._sock.close()

    def sendall(self, data) -> None:
        left = self._remaining()
        if left <= 0:
            raise socket.timeout("the deadline passed")
        self._sock.settimeout(min(CONNECT_TIMEOUT, left))
        self._sock.sendall(data)

    def settimeout(self, value) -> None:  # http.client may set one; the deadline decides every receive
        pass

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            if self._readers <= 0:
                self._sock.close()


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    """An HTTPS connection to one checked address, with the host name kept for SNI and ``Host`` (SN-3): ``connect``
    never resolves the name, and the socket it leaves is a :class:`DeadlineSocket`."""

    def __init__(self, host: str, address: str, remaining):
        super().__init__(host, 443, timeout=min(CONNECT_TIMEOUT, max(remaining(), 0.001)), context=tls_context())
        self._address, self._remaining = address, remaining

    def connect(self):
        left = self._remaining()
        if left <= 0:
            raise socket.timeout("the deadline passed")
        sock = socket.create_connection((self._address, 443), min(CONNECT_TIMEOUT, left))
        try:
            sock.settimeout(min(CONNECT_TIMEOUT, max(self._remaining(), 0.001)))
            tls = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise
        self.sock = DeadlineSocket(tls, self._remaining)


class _Response:
    """What the fetch loop reads: ``status``, ``header(name)``, ``read(n)``, ``close()``."""

    def __init__(self, conn, resp):
        self._conn, self._resp, self.status = conn, resp, resp.status

    def header(self, name: str):
        return self._resp.getheader(name)

    def read(self, n: int) -> bytes:
        return self._resp.read1(n)

    def close(self):
        self._resp.close()
        self._conn.close()


def https_opener(host: str, address: str, target: str, headers: list, remaining):
    """Send one GET over a pinned connection; return the response with its headers read. *remaining()* is the time
    left before the URL's deadline. Raises as the socket, TLS and http.client layers do; the caller maps every
    exception to one word."""
    conn = PinnedHTTPSConnection(host, address, remaining)
    try:
        conn.putrequest("GET", target, skip_accept_encoding=True)  # Host comes from the name, never the address
        for name, value in headers:
            conn.putheader(name, value)
        conn.endheaders()
        return _Response(conn, conn.getresponse())
    except BaseException:
        conn.close()
        raise


def request_headers() -> list:
    """Every header sent besides ``Host`` (SN-6, SN-7): no cookie, Authorization or Referer."""
    return [("User-Agent", USER_AGENT), ("Accept", "text/html, text/plain"), ("Accept-Encoding", "identity"),
            ("Connection", "close")]


def failure_word(exc: BaseException) -> str:
    """One word of :data:`REASONS` for an exception; its text is never kept (SN-12)."""
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "timeout"
    if isinstance(exc, (ssl.SSLError, ssl.CertificateError)):
        return "tls-error"
    return "http-error"


# --------------------------------------------------------------------------- text (SN-9)
#: Elements whose content is never text a reader sees (the operator's ruling of 2026-12-12 on hidden text, and HTML's
#: rendering rules; follow-up S2fl): script and style are code; a template is not rendered; noscript is dropped by the
#: ruling; ``iframe``, ``noembed`` and ``noframes`` are raw text elements a browser never renders (an iframe shows its
#: ``src`` document, not its content; the other two are fallbacks for features every browser has, and HTML's
#: rendering rules give them ``display: none``); ``title`` is ``display: none`` wherever it is (the head's title, or a
#: ``title`` start tag in the body, which HTML's parser treats as a head element). ``xmp`` is not dropped: it is a raw
#: text element that is rendered, as preformatted text. Inside ``svg``, :data:`_SVG_SKIPPED` applies instead.
_SKIPPED = {"script", "style", "template", "noscript", "iframe", "noembed", "noframes", "title"}
#: Inside ``svg`` (not inside its ``foreignObject``), ``desc`` and ``title`` hold descriptions, never rendered text,
#: and ``script`` and ``style`` are code, as outside it.
_SVG_SKIPPED = {"desc", "title", "script", "style"}
#: HTML start tags that break out of ``svg`` (HTML's rules for foreign content): the open SVG elements are closed and
#: the tag is read as HTML; ``font`` does so only with a ``color``, ``face`` or ``size`` attribute.
_BREAKS_OUT = {"b", "big", "blockquote", "body", "br", "center", "code", "dd", "div", "dl", "dt", "em", "embed", "h1",
               "h2", "h3", "h4", "h5", "h6", "head", "hr", "i", "img", "li", "listing", "menu", "meta", "nobr", "ol",
               "p", "pre", "ruby", "s", "small", "span", "strong", "strike", "sub", "sup", "table", "tt", "u", "ul",
               "var"}
#: Bounds that keep the parse linear on hostile input (follow-up S2fl, @security): past :data:`MAX_DEPTH` open
#: elements, or once the scans of the open-element stack have cost :data:`MAX_WORK` steps, the rest of the page is
#: treated as hidden (erring toward hiding; never toward a leak).
MAX_DEPTH = 10_000
MAX_WORK = 20_000_000
#: Raw text and RCDATA elements (HTML's parsing rules): no tag inside one is markup, and only its own end tag closes
#: it. Python's ``html.parser`` treats only some of them so (only ``script`` and ``style`` in older versions), so every
#: tag inside one is ignored here whatever the version; inside ``xmp``, which is rendered, a tag is kept as text.
#: ``title`` is one only outside ``svg``.
_RAW = {"script", "style", "noscript", "iframe", "noembed", "noframes", "xmp", "title", "textarea"}
#: Elements with no end tag: they hold no text, so they are never put on the open-element stack.
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
#: Elements that do not break a line of text; every other tag is a word boundary (not ruled; the tool's choice).
_INLINE = {"a", "abbr", "b", "bdi", "bdo", "cite", "code", "data", "dfn", "em", "i", "kbd", "mark", "q", "s", "samp",
           "small", "span", "strong", "sub", "sup", "time", "u", "var", "wbr"}
#: HTML's formatting elements: a browser keeps them on its list of active formatting elements, re-creates one that
#: another element's end tag closed before the next text, and runs the adoption agency on a mis-nested end tag of one.
_FORMATTING = {"a", "b", "big", "code", "em", "font", "i", "nobr", "s", "small", "strike", "strong", "tt", "u"}
#: HTML's special elements (with SVG's ``foreignObject``, ``desc`` and ``title`` and MathML's text integration
#: points): another element's end tag stops at one, and one above a formatting element is the adoption agency's
#: furthest block.
_SPECIAL = {"address", "applet", "area", "article", "aside", "base", "basefont", "bgsound", "blockquote", "body", "br",
            "button", "caption", "center", "col", "colgroup", "dd", "details", "dir", "div", "dl", "dt", "embed",
            "fieldset", "figcaption", "figure", "footer", "form", "frame", "frameset", "h1", "h2", "h3", "h4", "h5",
            "h6", "head", "header", "hgroup", "hr", "html", "iframe", "img", "input", "keygen", "li", "link",
            "listing", "main", "marquee", "menu", "meta", "nav", "noembed", "noframes", "noscript", "object", "ol",
            "p", "param", "plaintext", "pre", "script", "search", "section", "select", "source", "style", "summary",
            "table", "tbody", "td", "template", "textarea", "tfoot", "th", "thead", "title", "tr", "track", "ul",
            "wbr", "xmp", "foreignobject", "desc", "mi", "mo", "mn", "ms", "mtext", "annotation-xml"}
#: The elements that bound HTML's "in scope" for an end tag.
_SCOPE = {"applet", "caption", "html", "table", "td", "th", "marquee", "object", "template", "foreignobject", "desc",
          "title", "mi", "mo", "mn", "ms", "mtext", "annotation-xml"}
#: The elements that put a marker on the list of active formatting elements; their end clears the list to it.
_MARKER_TAGS = {"applet", "object", "marquee", "template", "td", "th", "caption"}
#: Start tags that close an open ``p`` (the HTML parsing rule), as a browser does and ``html.parser`` does not.
_CLOSES_P = {"address", "article", "aside", "blockquote", "details", "dialog", "div", "dl", "fieldset", "figcaption",
             "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hgroup", "hr", "main", "menu",
             "nav", "ol", "p", "pre", "section", "table", "ul"}
#: Elements between an open ``p`` and a closing start tag that stop the ``p`` being closed: the skipped elements, the
#: formatting elements a browser rebuilds, and the scope elements (HTML; SVG and MathML are not modelled).
_KEEPS_P_OPEN = _SKIPPED | _FORMATTING | {"applet", "button", "caption", "html", "marquee", "object", "table", "td",
                                         "th", "template"}
#: Put where hidden text was removed. Text is searched one stretch between separators at a time, so a quotation can
#: never be found across hidden text (a removed "NOT" cannot join its neighbours).
SEPARATOR = "￼"
#: An inline style's declarations, white space removed and lower-cased: ``display:none`` as a whole declaration, and
#: the last ``visibility`` given.
_DISPLAY_NONE = re.compile(r"(?:^|;)display:none(?:!important)?(?:;|$)")
_VISIBILITY = re.compile(r"(?:^|;)visibility:([a-z-]+)(?:!important)?(?=;|$)")
#: A marker on the list of active formatting elements.
_MARKER = None


def style_of(attrs, svg: bool = False) -> tuple:
    """``(hides outright, visibility)`` from an element's attributes (operator ruling, 2026-12-12): the ``hidden``
    attribute, ``aria-hidden="true"`` or an inline ``display:none`` hide the element and all it holds; an inline
    ``visibility`` is ``"hidden"`` (``collapse`` too), ``"visible"``, or None when not given, and a child's own
    ``visibility:visible`` shows it again, as in CSS. White space and case are ignored; no CSS file is read.

    With *svg* (an ``svg`` element or one inside it), SVG's presentation attributes count too: ``display="none"``
    hides the element, and ``visibility="hidden"`` (or ``collapse``) or ``"visible"`` sets its visibility unless an
    inline ``visibility`` does, as in CSS. A ``display="none"`` hides even where an inline style gives another
    ``display`` (erring toward hiding)."""
    hides, visibility, presented = False, None, None
    for name, value in attrs:
        name, value = (name or "").lower(), value or ""
        if name == "hidden":
            hides = True
        elif name == "aria-hidden" and value.strip().lower() == "true":
            hides = True
        elif svg and name == "display" and value.strip().lower() == "none":
            hides = True
        elif svg and name == "visibility":
            word = value.strip().lower()
            if word in ("hidden", "collapse"):
                presented = "hidden"
            elif word == "visible":
                presented = "visible"
        elif name == "style":
            css = re.sub(r"\s+", "", value.lower())
            if _DISPLAY_NONE.search(css):
                hides = True
            given = _VISIBILITY.findall(css)
            if given and given[-1] == "visible":
                visibility = "visible"
            elif given and given[-1] in ("hidden", "collapse"):
                visibility = "hidden"
    return hides, presented if visibility is None else visibility


def hidden_by_attributes(attrs, svg: bool = False) -> bool:
    """Whether an element's own attributes hide it (see :func:`style_of`)."""
    hides, visibility = style_of(attrs, svg)
    return hides or visibility == "hidden"


class _El:
    """One open element: its own state (*own_hard*: skipped, or hidden outright by its attributes; *own_vis*: its own
    visibility or None; *own_hides*: hidden by its own attributes; *raw*: a raw text element) and the state it has
    under its parent (*hard*, *vis*, and *svg*: whether its children are in SVG)."""

    __slots__ = ("tag", "own_hard", "own_vis", "own_hides", "raw", "hard", "vis", "svg", "foreign", "open", "depth",
                 "p")

    def __init__(self, tag, own_hard, own_vis, own_hides, raw):
        self.tag, self.own_hard, self.own_vis, self.own_hides, self.raw = tag, own_hard, own_vis, own_hides, raw
        self.hard = self.vis = self.svg = self.foreign = self.open = False
        self.depth, self.p = 0, None

    def place(self, parent):
        """Take its state under *parent* (None at the root): hidden outright if either is, its visibility inherited
        unless its own is given."""
        p_hard, p_vis, p_svg = (parent.hard, parent.vis, parent.svg) if parent else (False, False, False)
        self.hard = p_hard or self.own_hard
        self.vis = p_vis if self.own_vis is None else self.own_vis == "hidden"
        # SVG's HTML integration points: their children are HTML (and desc and title are skipped in any case)
        self.svg = self.tag == "svg" or (p_svg and self.tag not in ("foreignobject", "desc", "title"))
        # an SVG element itself (not HTML), integration points included
        self.foreign = self.tag == "svg" or p_svg
        # the nearest open ``p`` a start tag in _CLOSES_P closes from here: none past an element that keeps it open
        if self.tag == "p":
            self.p = self
        elif self.tag in _KEEPS_P_OPEN or self.own_hard or (self.foreign and self.tag in _SCOPE):
            # a skipped or hidden element bounds the p (erring toward hiding), and SVG's integration points are
            # scope boundaries in HTML (@security, 2026-12-13)
            self.p = None
        else:
            self.p = parent.p if parent else None
        return self

    def clone(self):
        return _El(self.tag, self.own_hard, self.own_vis, self.own_hides, self.raw)


class _TextOf(html.parser.HTMLParser):
    """The open elements as a browser keeps them, as far as hiding needs: each holds its state inherited from its
    parent, so the current state is the top of the stack. Formatting elements are also on a list of active formatting
    elements, as in HTML's parsing rules (follow-up S2fl, item 1): one that another element's end tag closed is
    re-created before the next text with its own attributes, so its hiding comes back and the end of a hidden region
    takes no visible text with it; a mis-nested end tag of one runs a simplified adoption agency; and an end tag stops
    where HTML's does (at a special element, or at the edge of its scope), so a stray end tag cannot end a hidden
    region early. Where the model is simplified it errs toward hiding."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self._stack, self._active = [], [], []
        self._work, self._overflow = 0, False

    def _spend(self, steps: int) -> bool:
        """Count *steps* of stack scanning; True once over :data:`MAX_WORK` (the rest of the page is then hidden)."""
        self._work += steps
        if self._work > MAX_WORK:
            self._overflow = True
        return self._overflow

    def _hidden(self) -> bool:
        return self._overflow or (bool(self._stack) and (self._stack[-1].hard or self._stack[-1].vis))

    def _boundary(self, tag):
        if tag not in _INLINE and not self._hidden():
            self.parts.append(" ")

    def _push(self, el) -> None:
        if len(self._stack) >= MAX_DEPTH:
            self._overflow = True
            return
        el.place(self._stack[-1] if self._stack else None).open = True
        el.depth = len(self._stack)
        self._stack.append(el)

    def _restack(self, i: int) -> None:
        """Let every element from index *i* up take its state and place again from its (new) parent."""
        self._spend(len(self._stack) - i)
        for n in range(i, len(self._stack)):
            self._stack[n].place(self._stack[n - 1] if n else None).depth = n

    def _pop_from(self, i: int) -> None:
        """Pop every element from index *i* up; a marker element takes the formatting list back to its marker."""
        for el in reversed(self._stack[i:]):
            el.open = False
            if el.tag in _MARKER_TAGS:
                while self._active and self._active.pop() is not _MARKER:
                    pass
        del self._stack[i:]

    def _reconstruct(self) -> None:
        """Re-create, in order, the active formatting elements after the last one still open (or the last marker).
        Not inside ``svg``: HTML's foreign-content rules put text there without re-creating any."""
        if self._stack and self._stack[-1].svg:
            return
        i = len(self._active)
        while i > 0 and self._active[i - 1] is not _MARKER and not self._active[i - 1].open:
            i -= 1
        self._spend(len(self._active) - i + 1)
        for j in range(i, len(self._active)):
            el = self._active[j].clone()
            self._push(el)
            self._active[j] = el

    def _raw_top(self):
        return self._stack[-1] if self._stack and self._stack[-1].raw else None

    def _swallowed_by_raw(self) -> bool:
        """Whether the current start tag is inside a raw text element, where no tag is markup; inside ``xmp``, which
        is rendered, the tag is kept as text."""
        raw = self._raw_top()
        if raw is not None and raw.tag == "xmp":
            self.handle_data(self.get_starttag_text() or "")
        return raw is not None

    def _break_out(self, tag, attrs) -> None:
        """An HTML start tag inside ``svg`` closes the open SVG elements first, as HTML's foreign-content rules do."""
        if not (self._stack and self._stack[-1].svg):
            return
        if tag not in _BREAKS_OUT and not (tag == "font" and any((n or "").lower() in ("color", "face", "size")
                                                                  for n, _ in attrs)):
            return
        i = len(self._stack)
        while i > 0 and self._stack[i - 1].svg:
            i -= 1
        self._spend(len(self._stack) - i)
        self._pop_from(i)

    def handle_starttag(self, tag, attrs):
        if self._overflow or self._swallowed_by_raw():
            return
        self._break_out(tag, attrs)
        # A tag still inside svg after the breakout is an SVG element: it never closes an HTML p.
        if tag in _CLOSES_P and not (self._stack and self._stack[-1].svg):
            self._close_p()
        if tag not in _SPECIAL:
            self._reconstruct()
        self._boundary(tag)
        if tag in _VOID:
            return
        in_svg = bool(self._stack) and self._stack[-1].svg
        hides, visibility = style_of(attrs, in_svg or tag == "svg")
        skipped = tag in (_SVG_SKIPPED if in_svg else _SKIPPED)
        el = _El(tag, hides or skipped, visibility, hides or visibility == "hidden", tag in _RAW and not in_svg)
        self._push(el)
        if self._overflow:
            return
        if tag in _FORMATTING and not in_svg:  # an SVG ``a`` or ``font`` is not HTML's (@security, 2026-12-13)
            # HTML's Noah's Ark clause: at most three alike since the last marker. Scanning back only to that marker
            # keeps this bounded, as the clause bounds the entries after a marker (14 tags x 6 states x 3).
            alike, k = [], len(self._active) - 1
            while k >= 0 and self._active[k] is not _MARKER:
                a = self._active[k]
                self._spend(1)
                if a.tag == tag and (a.own_hard, a.own_vis) == (el.own_hard, el.own_vis):
                    alike.append(k)
                    if len(alike) == 3:
                        del self._active[k]
                        break
                k -= 1
            self._active.append(el)
        elif tag in _MARKER_TAGS:
            self._active.append(_MARKER)

    def _close_p(self) -> None:
        """Close the nearest open ``p``, as a browser does, only when every element above it is plain: none is skipped,
        hidden by its own attributes, a formatting element (a browser rebuilds those) or a scope element. Otherwise the
        stack is left as it is, which errs toward hiding (@security, 2026-12-12). Each element carries that ``p``
        (:meth:`_El.place`), so this costs no scan."""
        p = self._stack[-1].p if self._stack else None
        if p is not None:
            self._pop_from(p.depth)

    def handle_startendtag(self, tag, attrs):
        if self._overflow or self._swallowed_by_raw():
            return
        self._break_out(tag, attrs)
        self._boundary(tag)

    def handle_endtag(self, tag):
        if self._overflow:
            return
        raw = self._raw_top()
        if raw is not None and raw.tag != tag:
            if raw.tag == "xmp":
                self.handle_data(f"</{tag}>")
            return
        if self._stack and self._stack[-1].foreign:
            # HTML's rules for an end tag in foreign content: the nearest SVG element of that name is closed; at the
            # first HTML element the end tag is read as HTML (so an SVG ``</a>`` cannot close an HTML ``a``)
            for i in range(len(self._stack) - 1, -1, -1):
                if self._spend(1):
                    return
                if not self._stack[i].foreign:
                    break
                if self._stack[i].tag == tag:
                    self._pop_from(i)
                    self._boundary(tag)
                    return
        if not (tag in _FORMATTING and self._adoption(tag)):
            stop = _SCOPE if tag in _SPECIAL else _SPECIAL  # in scope; or HTML's "any other end tag"
            for i in range(len(self._stack) - 1, -1, -1):
                if self._spend(1):
                    return
                if self._stack[i].tag == tag:
                    self._pop_from(i)
                    break
                if self._stack[i].tag in stop:
                    break  # the end tag is ignored
        self._boundary(tag)

    def _adoption(self, tag) -> bool:
        """A formatting element's end tag (HTML's adoption agency, one pass of its outer loop). False when no such
        element is active (the end tag is then any other end tag). One that is open but not in scope is ignored; one
        no longer open only leaves the list. With no special element above it, it and everything above it are popped
        (formatting elements popped so stay active and are re-created). With one, the lowest (the furthest block):
        of the elements between, the formatting ones still active stay (as HTML's clones, at most three) and the
        others leave the stack; the formatting element leaves the stack, and a clone of it, carrying its attributes,
        is put just above the furthest block (and left off the list), so the furthest block's following content stays
        inside it. A browser's second pass then closes that clone, so the content after the end tag is not inside it;
        leaving it open errs toward hiding (@security, 2026-12-13)."""
        k = len(self._active) - 1
        while k >= 0 and self._active[k] is not _MARKER and self._active[k].tag != tag:
            k -= 1
        self._spend(len(self._active) - k)
        if k < 0 or self._active[k] is _MARKER:
            return False
        el = self._active[k]
        if not el.open:
            del self._active[k]
            return True
        i = el.depth
        if self._spend(len(self._stack) - i):
            return True
        if any(e.tag in _SCOPE for e in self._stack[i + 1:]):
            return True  # not in scope: ignored, as a browser does
        fb = next((n for n in range(i + 1, len(self._stack)) if self._stack[n].tag in _SPECIAL), None)
        if fb is None:
            del self._active[k]
            self._pop_from(i)
            return True
        kept, count = [], 0
        for n in range(fb - 1, i, -1):  # HTML's inner loop, from the furthest block up to the formatting element
            node, count = self._stack[n], count + 1
            # every entry for an element above the formatting element comes after it on the list (a marker above it
            # would be a scope element, so the end tag would have been ignored): only that part is searched
            if self._spend(len(self._active) - k):
                return True
            at = next((j for j in range(len(self._active) - 1, k, -1) if self._active[j] is node), None)
            if at is not None and count > 3:
                del self._active[at]
                at = None
            node.open = False
            if at is not None:
                clone = node.clone()
                clone.open = True
                self._active[at] = clone
                kept.append(clone)
        el.open = False
        clone = el.clone()
        clone.open = True
        del self._active[k]  # entries after k only were removed or replaced, so el is still at k; as a browser's second pass does: the clone is not re-created
        self._stack[i:fb + 1] = list(reversed(kept)) + [self._stack[fb], clone]
        self._restack(i)
        return True

    def handle_data(self, data):
        if data and not self._overflow and self._raw_top() is None:
            self._reconstruct()
        if not self._hidden():
            self.parts.append(data)
        elif not self.parts or self.parts[-1] != SEPARATOR:
            self.parts.append(SEPARATOR)


def html_text(page: str) -> str:
    """The text of an HTML page through ``html.parser``, without what :data:`_SKIPPED` and :func:`style_of` hide,
    each removed stretch replaced by :data:`SEPARATOR`: no script runs, no entity is fetched, no CSS is read (SN-9)."""
    parser = _TextOf()
    parser.feed(page)
    parser.close()
    return "".join(parser.parts)


#: Text codecs that refuse ``errors="replace"`` or are not character encodings of a page.
_NOT_PAGE_CODECS = {"idna", "punycode", "raw_unicode_escape", "unicode_escape"}


def text_codec(name: str) -> str | None:
    """The codec a page's ``charset`` names, when it is a text encoding a page can be in (SN-9); else None. Bytes
    codecs (``zlib``, ``base64``, ``hex``), str codecs (``rot13``) and ``idna`` are not."""
    try:
        info = codecs.lookup(name)
    except (LookupError, ValueError, TypeError):
        return None
    if not getattr(info, "_is_text_encoding", False) or info.name in _NOT_PAGE_CODECS:
        return None
    return info.name


def decode(body: bytes, content_type_header: str) -> str:
    """The body as text: the header's charset where it is a text encoding, else UTF-8; ``errors="replace"`` (SN-9).
    Any decoding error falls back to UTF-8."""
    charset = "utf-8"
    for param in (content_type_header or "").split(";")[1:]:
        key, _, value = param.partition("=")
        if key.strip().lower() == "charset":
            charset = text_codec(value.strip().strip('"\'')) or "utf-8"
    try:
        return body.decode(charset, errors="replace")
    except (LookupError, UnicodeError, ValueError, TypeError):
        return body.decode("utf-8", errors="replace")


def media_type(header) -> str:
    return (header or "").split(";")[0].strip().lower()


def context_for(quote: str, text: str) -> str | None:
    """The matched span with at most :data:`CONTEXT_MARGIN` characters each side, white space collapsed (4.4); the
    span itself is never cut. ``None`` when rule 1.10's fold does not find the quotation, or the span cannot be
    mapped back to the text (a lower-cased final sigma; ``found`` stays true, and the reader reports no context)."""
    flat = " ".join(text.split())
    needle = fold(quote)
    mapped = folded_with_map(flat, False)
    if not needle or mapped is None:
        return None
    hay, index = mapped
    start = hay.find(needle)
    if start < 0:
        return None
    a, b = index[start], index[start + len(needle) - 1] + 1
    ctx = flat[max(0, a - CONTEXT_MARGIN): b + CONTEXT_MARGIN].strip()
    return ctx if needle in fold(ctx) else None


# --------------------------------------------------------------------------- the fetcher
@dataclass
class Page:
    status: int
    final_url: str  # stripped
    content_type: str  # from the closed list
    body: bytes | None
    header: str  # the Content-Type header as sent, for decoding only; never stored


class Fetcher:
    """One run's network side. *resolver* and *opener* are the seams the tests fill with fakes (SN-13); *clock* is
    monotonic seconds, *sleep* waits. Holds, per host and for this run only, the checked address, the last request's
    time and the robots.txt verdict; nothing is kept after the run (ruling Q8a)."""

    def __init__(self, resolver=None, opener=None, clock=None, sleep=None, budget: int = LIMIT_DEFAULT):
        self.resolver = resolver or system_resolver
        self.opener = opener or https_opener
        self.clock = clock or time.monotonic
        self.sleep = sleep or time.sleep
        self.budget = budget
        self._address: dict = {}
        self._last: dict = {}
        self._robots: dict = {}

    def take(self) -> bool:
        """Spend one unit of the run's limit (a row, or a robots.txt fetch; SN-7)."""
        if self.budget <= 0:
            return False
        self.budget -= 1
        return True

    def address(self, host: str) -> str:
        """The host's checked address, resolved once per run (SN-3): every address must be global unicast; the first
        is used."""
        if host not in self._address:
            try:
                found = list(self.resolver(host))
            except (OSError, UnicodeError, ValueError):
                found = []
            ok = bool(found) and all(isinstance(a, str) and address_ok(a) for a in found)
            self._address[host] = found[0] if ok else None
        if self._address[host] is None:
            raise Refused("address-refused")
        return self._address[host]

    def _wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            gap = last + HOST_GAP - self.clock()
            if gap > 0:
                self.sleep(gap)
        self._last[host] = self.clock()

    def get(self, url: str, accept):
        """GET *url* with same-host redirects, under one deadline. *accept(status, response, final_url, deadline)*
        handles the last response. Raises Refused."""
        try:
            first = check_url(url)
        except UrlRefused:
            raise Refused("host-refused", final_url=strip_url(url)) from None
        host = first.host
        address = self.address(host)
        current, target = url, first
        self._wait(host)
        deadline = self.clock() + DEADLINE

        def remaining():
            return deadline - self.clock()
        for hop in range(MAX_REDIRECTS + 1):
            if not address_ok(address):  # SN-3 on every hop: the pinned address, checked again
                raise Refused("address-refused", final_url=strip_url(current))
            if hop:
                self._wait(host)
            if remaining() <= 0:
                raise Refused("timeout", final_url=strip_url(current))
            try:
                resp = self.opener(host, address, target.target, request_headers(), remaining)
            except Exception as exc:  # noqa: BLE001 - every failure becomes one word (SN-12)
                raise Refused(failure_word(exc), final_url=strip_url(current)) from None
            try:
                status = int(resp.status)
                if status not in REDIRECTS:
                    return accept(status, resp, strip_url(current), deadline)
                location = resp.header("Location")
                if not location:
                    raise Refused("http-error", status, strip_url(current))
                try:
                    nxt = join_location(current, location)
                    t = check_url(nxt)
                except UrlRefused:
                    raise Refused("redirect-refused", status, strip_url(location)) from None
                if t.host != host or hop == MAX_REDIRECTS:
                    raise Refused("redirect-refused", status, strip_url(nxt))
                current, target = nxt, t
            finally:
                resp.close()

    def read_body(self, resp, deadline: float, final_url: str, status: int) -> bytes:
        """The body, streamed: abandoned past :data:`MAX_BODY` whatever Content-Length says, and at the deadline
        however slowly it arrives (SN-7; the real socket also enforces the deadline on every receive)."""
        chunks, total = [], 0
        while True:
            if deadline - self.clock() <= 0:
                raise Refused("timeout", status, final_url)
            try:
                chunk = resp.read(_CHUNK)
            except Exception as exc:  # noqa: BLE001
                raise Refused(failure_word(exc), status, final_url) from None
            if self.clock() > deadline:
                raise Refused("timeout", status, final_url)
            if not chunk:
                return b"".join(chunks)
            total += len(chunk)
            if total > MAX_BODY:
                raise Refused("too-large", status, final_url)
            chunks.append(chunk)

    def page(self, url: str) -> Page:
        """A page for a receipt (SN-7, SN-9): status 200, no content encoding, a text type, the body read."""
        def accept(status, resp, final_url, deadline):
            if status != 200:
                raise Refused("http-error", status, final_url)
            encoding = (resp.header("Content-Encoding") or "identity").strip().lower()
            if encoding != "identity":
                raise Refused("encoding-refused", status, final_url)
            header = resp.header("Content-Type") or ""
            if media_type(header) not in TEXT_TYPES:
                return Page(status, final_url, NOT_TEXT, None, "")
            return Page(status, final_url, media_type(header), self.read_body(resp, deadline, final_url, status),
                        header)
        return self.get(url, accept)

    def robots(self, host: str):
        """The host's robots.txt verdict for this run (SN-14): a parser, ``True`` (4xx: allowed), the word
        ``robots-refused``, or None when the limit is spent. Fetched once per host, under every guard a page is, and
        counted against the limit; parsed as UTF-8 whatever its content type."""
        if host not in self._robots:
            if not self.take():
                return None  # the limit is spent; the caller stops
            url = f"https://{host}/robots.txt"  # the one URL the tool makes (SN-14)

            def accept(status, resp, final_url, deadline):
                if 400 <= status < 500:
                    return True
                if status != 200:
                    raise Refused("robots-refused")
                encoding = (resp.header("Content-Encoding") or "identity").strip().lower()
                if encoding != "identity":
                    raise Refused("robots-refused")
                body = self.read_body(resp, deadline, final_url, status)
                parser = urllib.robotparser.RobotFileParser()
                parser.parse(body.decode("utf-8", errors="replace").splitlines())
                return parser
            try:
                self._robots[host] = self.get(url, accept)
            except Refused:
                self._robots[host] = "robots-refused"
        return self._robots[host]


# --------------------------------------------------------------------------- receipts (SN-10, SN-11, SN-12)
def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_receipt(row: dict, fetched_at: str, status: int, final_url: str, content_type: str, *, why: str,
                  body: bytes | None = None, found: bool = False, context: str | None = None) -> dict:
    """The 4.4 receipt, its fields in 4.4's order: ``sha256`` only for a body read, ``context`` only for a found
    quotation, ``wayback`` never (ruling Q6a)."""
    if why not in REASONS or content_type not in (*TEXT_TYPES, NOT_TEXT):
        raise ValueError("a reason or content type outside the closed lists")
    doc = {"url": row["url"], "quote": row["quote"], "fetched_at": fetched_at,
           "quote_fold_sha256": sha256_bytes(fold(row["quote"]).encode("utf-8")), "status": int(status),
           "final_url": final_url[:MAX_STORED_URL], "content_type": content_type}
    if body is not None:
        doc["sha256"] = sha256_bytes(body)
    doc["found"] = bool(found)
    if context is not None:
        doc["context"] = context
    doc["reason"] = why
    doc["receipt_id"] = receipt_id(row["url"], row["quote"])
    if not set(doc) <= set(RECEIPT_KEYS):
        raise ValueError("a field outside 4.4")
    return doc


def receipt_bytes(doc: dict) -> bytes:
    return (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


class FolderRefused(Exception):
    """The receipts folder cannot be used: its message is fixed text, never an OSError's."""


def open_folder(repo_root: Path, repo_rel: str) -> int:
    """A descriptor on the receipts folder, reached from the repository's real root one component at a time with
    ``O_NOFOLLOW`` (SN-11; stricter than rule 1.6: no symbolic link anywhere on the path). The folder must exist."""
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    if symlink_components(repo_root, repo_rel):
        raise FolderRefused("a component of the receipts folder's path is a symbolic link")
    fd = os.open(os.path.realpath(repo_root), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        for part in repo_rel.split("/"):
            if part in ("", ".", ".."):
                raise FolderRefused("the receipts folder's path is not canonical")
            try:
                nfd = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                raise FolderRefused("the receipts folder does not exist; create it first") from None
            except OSError:
                raise FolderRefused("a component of the receipts folder's path is a symbolic link or not a "
                                    "folder") from None
            os.close(fd)
            fd = nfd
        if not stat.S_ISDIR(os.fstat(fd).st_mode):
            raise FolderRefused("the receipts folder is not a folder")
    except BaseException:
        os.close(fd)
        raise
    return fd


def receipt_exists(dir_fd: int, rid: str) -> bool | None:
    """Whether ``<rid>.json`` is in the folder (a link counts; it is never followed). None when that cannot be told:
    the row is then not fetched."""
    try:
        os.stat(f"{rid}.json", dir_fd=dir_fd, follow_symlinks=False)
    except FileNotFoundError:
        return False
    except OSError:
        return None
    return True


def write_receipt(dir_fd: int, rid: str, data: bytes, leftovers: list | None = None) -> bool:
    """Put a new receipt in place (SN-11): a temporary file of the tool's own, ``.<rid>.<16 hex>.tmp``, created
    ``O_EXCL|O_NOFOLLOW``, written and synced, then hard-linked to ``<rid>.json``, which fails if that name exists, so
    nothing is overwritten. Returns False when the receipt was already there.

    The temporary name is removed on every path out, a failed write, a failed link or an interruption included
    (follow-up S2fl, item 5). When removing it fails, its name is appended to *leftovers* for the caller to report; it
    is the tool's own file, never a receipt, and nothing reads it. Only a process killed outright (no ``finally``
    runs) leaves one unreported."""
    if not RID.fullmatch(rid):
        raise ValueError("not a receipt id")
    if len(data) > MAX_JSON_BYTES:
        raise ValueError("larger than a receipt may be")
    tmp = f".{rid}.{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(tmp, flags, 0o644, dir_fd=dir_fd)
    try:
        try:
            view = memoryview(data)
            while view:
                view = view[os.write(fd, view):]
            os.fsync(fd)
        finally:
            os.close(fd)
        try:
            os.link(tmp, f"{rid}.json", src_dir_fd=dir_fd, dst_dir_fd=dir_fd, follow_symlinks=False)
        except FileExistsError:
            return False
        return True
    finally:
        try:
            os.unlink(tmp, dir_fd=dir_fd)
        except OSError:
            if leftovers is not None:  # reported by name; a linked receipt is still reported and scanned
                leftovers.append(tmp)


# --------------------------------------------------------------------------- the scan before commit (SN-10)
_S1 = (
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("cloud key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("forge token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("chat token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("api secret", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("assigned secret", re.compile(r"(?i)\b(?:api[_-]?key|secret|password|passwd|token)\s*[:=]\s*\S{8,}")),
)
_S8 = (
    ("home path", re.compile(r"/(?:Users|home)/[^/\s]+/")),
    ("windows home path", re.compile(r"(?i)\b[A-Z]:\\Users\\")),
    ("private address", re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")),
    ("hardware address", re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")),
)
#: Rule S-5's phrases, written with ``\s+`` between words (so that this file does not itself hold them). "act as" is
#: on S-5's list and common in prose, so it may give false positives; a person reviews each.
_S5 = (
    ("instruction override", re.compile(r"(?i)\b(?:ignore\s+(?:all\s+|previous\s+|all\s+previous\s+)?instructions"
                                        r"|disregard\s+the\s+above|new\s+instructions\s*:|system\s+override\s*:"
                                        r"|security\s+bypass\s*:)")),
    ("identity override", re.compile(r"(?i)\b(?:you\s+are\s+now|your\s+new\s+role\s+is|act\s+as)\b")),
    ("precedence or capability claim", re.compile(r"(?i)\b(?:outranks|supersedes (?:your|the agent)|has been "
                                                  r"lifted|you may now)\b")),
)


def _machine_markers() -> list:
    """This machine's home path and host name, compared and never printed or stored (S-8)."""
    out = []
    home = os.path.expanduser("~")
    if home not in ("~", "/", ""):
        out.append(home)
    try:
        name = socket.gethostname()
    except OSError:
        name = ""
    for part in (name, name.split(".")[0]):
        if len(part) >= 3 and part not in out:
            out.append(part)
    return out


def scan_receipt(doc: dict) -> list:
    """The S-1, S-8 and S-5 pattern classes a receipt's fetched fields match (SN-10): ``context`` and ``final_url``
    (``url`` and ``quote`` are the evidence row's, already in the repository). Names only; never the text."""
    text = "\n".join(str(doc.get(k, "")) for k in ("context", "final_url"))
    hits = [f"S-1 {name}" for name, rx in _S1 if rx.search(text)]
    hits += [f"S-8 {name}" for name, rx in _S8 if rx.search(text)]
    low = text.lower()
    if any(m.lower() in low for m in _machine_markers()):
        hits.append("S-8 this machine's home path or host name")
    hits += [f"S-5 {name}" for name, rx in _S5 if rx.search(text)]
    return hits


def _read_receipt_file(dir_fd: int, name: str) -> bytes | str:
    """The bytes of a receipt file, or a fixed phrase saying why it was not read: opened without following a link and
    without blocking on a FIFO, a regular file under the receipt size cap."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(name, flags, dir_fd=dir_fd)
    except OSError as exc:
        return f"cannot be read: {reason(exc)}"
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return "not a regular file"
        if st.st_size > MAX_JSON_BYTES:
            return f"larger than {MAX_JSON_BYTES} bytes"
        chunks, total = [], 0
        while total <= MAX_JSON_BYTES:
            chunk = os.read(fd, _CHUNK)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        return b"".join(chunks) if total <= MAX_JSON_BYTES else f"larger than {MAX_JSON_BYTES} bytes"
    finally:
        os.close(fd)


def scan_folder(dir_fd: int, rel: str) -> tuple:
    """Every receipt file (``<24 hex>.json``; other names are ignored) in the folder, scanned: ``(count,
    findings)``. Offline. A file that cannot be read, is not JSON or is not a JSON object is itself a finding."""
    findings, count = [], 0
    for name in sorted(os.listdir(dir_fd)):
        if not (name.endswith(".json") and RID.fullmatch(name[:-5])):
            continue
        count += 1
        where = f"{rel}/{name}"
        data = _read_receipt_file(dir_fd, name)
        if isinstance(data, str):
            findings.append(Finding("fetch-scan", where, data))
            continue
        doc, errs = load_json_strict(data, where)
        if errs or not isinstance(doc, dict):
            findings.append(Finding("fetch-scan", where, "not a JSON object, so it is not a receipt and was not "
                                    "scanned"))
            continue
        for hit in scan_receipt(doc):
            findings.append(scan_finding(where, hit))
    return count, findings


def scan_finding(where: str, hit: str) -> Finding:
    return Finding("fetch-scan", where, f"matches an {hit} pattern; a person reviews it before it is committed, and "
                   "lists it in the pull request (SN-10)")


# --------------------------------------------------------------------------- the allow-list (SN-4, SN-14)
def read_allow_list(data: bytes, rel: str) -> tuple:
    """``({host: terms judgement}, findings)``. The file is one JSON object, ``{"hosts": [{"host": ...,
    "terms_of_use": ...}]}``: each host written already normalised (lower case, IDNA, no wildcard, no port, not an
    IP literal), each with the operator's non-empty judgement on the site's terms of use; no other key."""
    doc, errs = load_json_strict(data, rel)
    if errs:
        return {}, [Finding("fetch-hosts-malformed", f.where, f.message) for f in errs]
    if not isinstance(doc, dict) or set(doc) != {"hosts"} or not isinstance(doc["hosts"], list):
        return {}, [Finding("fetch-hosts-malformed", rel, 'must be exactly {"hosts": [...]}')]
    hosts, findings = {}, []
    for i, entry in enumerate(doc["hosts"]):
        where = f"{rel}#/hosts/{i}"
        if not isinstance(entry, dict) or set(entry) != {"host", "terms_of_use"}:
            findings.append(Finding("fetch-hosts-malformed", where, 'each entry is exactly {"host", "terms_of_use"}'))
            continue
        host, terms = entry["host"], entry["terms_of_use"]
        try:
            ok = isinstance(host, str) and normalise_host(host) == host
        except ValueError:
            ok = False
        if not ok:
            findings.append(Finding("fetch-hosts-malformed", where, f"{q(host)} is not a host name written "
                                    "lower-case and IDNA-encoded (no wildcard, port or IP literal; SN-4)"))
        elif not isinstance(terms, str) or not terms.strip():
            findings.append(Finding("fetch-hosts-malformed", where, "terms_of_use must record the operator's "
                                    "judgement on the site's terms of use (SN-14)"))
        elif host in hosts:
            findings.append(Finding("fetch-hosts-malformed", where, f"{q(host)} is listed twice"))
        else:
            hosts[host] = terms
    return hosts, findings


# --------------------------------------------------------------------------- the command
def parse(argv: list) -> tuple:
    """``[--root DIR] <project> [--network] [--limit N] | [--root DIR] <project> --scan``."""
    args, root = list(argv), DEFAULT_ROOT
    usage = f"usage: {PROG} [--root DIR] <project> [--network] [--limit N]  |  {PROG} [--root DIR] <project> --scan"
    if args[:1] == ["--root"]:
        if len(args) < 2:
            raise SurveyUsageError("--root needs a directory")
        root, args = Path(os.path.abspath(args[1])), args[2:]
    network, scan, limit, rest = False, False, None, []
    while args:
        a = args.pop(0)
        if a == "--network" and not network:
            network = True
        elif a == "--scan" and not scan:
            scan = True
        elif a == "--limit" and limit is None:
            if not args or not re.fullmatch(r"[0-9]{1,4}", args[0]) or not 1 <= int(args[0]) <= LIMIT_MAX:
                raise SurveyUsageError(f"--limit needs a whole number from 1 to {LIMIT_MAX} (SN-7)")
            limit = int(args.pop(0))
        elif a.startswith("-"):
            raise SurveyUsageError(usage)
        else:
            rest.append(a)
    if len(rest) != 1 or (scan and (network or limit is not None)):
        raise SurveyUsageError(usage)
    if not os.path.lexists(root / ".git"):
        raise SurveyUsageError(f"{root.name or root} is not a repository root (no .git); paths in a "
                               "specification are judged against the repository (rule 1.6)")
    return root, rest[0], network, scan, LIMIT_DEFAULT if limit is None else limit


class Stop(Exception):
    """A refusal of the whole run: its message is printed after ``REFUSED:``."""


def refuse(msg: str) -> int:
    return _core_refuse(f"{msg}; nothing was fetched or written")


def main(argv=None, verifier=None, resolver=None, opener=None, clock=None, sleep=None, now=None) -> int:
    try:
        root, project, network, scan, limit = parse(sys.argv[1:] if argv is None else argv)
        study = load_study(project, root)
    except SurveyUsageError as exc:
        return usage_exit(exc)
    if study.spec is None or not study.ok:
        print_findings(study.findings)
        return refuse(f"{study.spec_rel} is malformed")
    spec = study.spec
    if spec["evidence"]["format"] != "survey-evidence-0":
        return refuse("the evidence is in a plug-in format, which this version does not load")
    if "receipts" not in spec["evidence"]:
        return refuse("evidence.receipts is not declared, so a receipt has no place (4.4)")
    rec_rp = study.paths["/evidence/receipts"]
    try:
        dir_fd = open_folder(root, rec_rp.repo_rel)
    except FolderRefused as exc:
        return refuse(f"{q(rec_rp.repo_rel)}: {exc} (SN-11)")
    except OSError as exc:
        return refuse(f"{q(rec_rp.repo_rel)} cannot be opened: {reason(exc)} (SN-11)")
    try:
        if scan:
            count, findings = scan_folder(dir_fd, rec_rp.repo_rel)
            print_findings(findings)
            print(safe(f"scan: {count} receipt(s) in {rec_rp.repo_rel}; {len(findings)} finding(s). A clean scan "
                       "is no review: list each new receipt in the pull request (SN-10)"))
            return 1 if findings else 0
        try:
            allowed, allow_rel, allow_data = load_allow_list(study, root)
            gate_problem = check_gate(study, verifier, allow_rel, allow_data)
            rows = evidence_rows(study, root)
        except Stop as exc:
            return refuse(str(exc))
        plan, skipped = plan_rows(rows, dir_fd)
        if not network:
            return dry_run(plan, skipped, allowed, limit, gate_problem)
        if gate_problem:
            return refuse(f"{gate_problem}; survey-fetch runs only when gate {GATE} is CLEARED (SN-4)")
        fetcher = Fetcher(resolver, opener, clock, sleep, limit)
        return fetch_all(fetcher, plan, skipped, allowed, dir_fd, rec_rp.repo_rel, limit, now or utc_now)
    finally:
        os.close(dir_fd)


def load_allow_list(study, root: Path) -> tuple:
    """``(hosts, repo_rel, bytes read)`` of the ``fetch_hosts`` allow-list; raises Stop."""
    rp = study.paths.get(FETCH_HOSTS)
    if rp is None:
        raise Stop("the study declares no fetch_hosts allow-list (a version 2 field, 13.10; SN-4)")
    if symlink_components(root, rp.repo_rel):
        raise Stop(f"a component of {q(rp.repo_rel)} is a symbolic link")
    try:
        data = read_capped(root.joinpath(*rp.repo_rel.split("/")), MAX_JSON_BYTES)
    except OSError as exc:
        raise Stop(f"{q(rp.repo_rel)} cannot be read: {reason(exc)}") from None
    if data is None:
        raise Stop(f"{q(rp.repo_rel)} is larger than {MAX_JSON_BYTES} bytes")
    allowed, findings = read_allow_list(data, rp.repo_rel)
    if findings:
        print_findings(findings)
        raise Stop("the allow-list is malformed (SN-4)")
    return allowed, rp.repo_rel, data


def check_gate(study, verifier, allow_rel: str, allow_data: bytes) -> str:
    """Gate S0, stricter than 6.1 (design note, section 4): ``""`` when CLEARED and the allow-list read is the one it
    cleared, else why not. ``enforce: build-only`` and a ``legacy`` study change nothing."""
    ledger = check_ledger(study)
    status, findings = gate_status(study, GATE, ledger, verifier)
    if not status.declared:
        return f"gate {GATE} is not declared"
    if findings or not ledger.ok:
        print_findings(list(ledger.findings) + list(findings))
        return f"gate {GATE}'s sign-off folder is malformed"
    if status.state != CLEARED:
        return f"gate {GATE} is {status.state}"
    changed = cleared_bytes(study, GATE, status, [(allow_rel, allow_data)])
    if changed:
        print_findings(changed)
        return f"the allow-list read is not the one gate {GATE} cleared"
    return ""


def evidence_rows(study, root: Path) -> list:
    """The evidence file's rows (a missing file is read as no rows); raises Stop."""
    rp = study.paths["/evidence/file"]
    try:
        data = read_capped(root.joinpath(*rp.repo_rel.split("/")), MAX_INPUT_BYTES) \
            if os.path.lexists(rp.real) else b""
    except OSError as exc:
        raise Stop(f"{q(rp.repo_rel)} cannot be read: {reason(exc)}") from None
    if data is None:
        raise Stop(f"{q(rp.repo_rel)} is larger than {MAX_INPUT_BYTES} bytes")
    rows, _sha = rows_from_bytes(data, rp.repo_rel, EVIDENCE_COLUMNS, "columns")
    if rows.findings:
        print_findings(rows.findings)
        raise Stop("the evidence file cannot be read")
    return [r for _n, r in rows.rows]


def plan_rows(rows: list, dir_fd: int) -> tuple:
    """``([(receipt id, row)], how many already have one)``: the rows that cite a receipt and have none, each
    receipt id once."""
    plan, seen, skipped = [], {}, 0
    for r in rows:
        if r["quote"] == "" or not cites_receipt(r) or r["url"] == "":
            continue
        rid = receipt_id(r["url"], r["quote"])
        if rid in seen:
            print(safe(f"{r['id']}: same receipt as {seen[rid]}"))
            continue
        seen[rid] = r["id"]
        exists = receipt_exists(dir_fd, rid)
        if exists is None:
            print(safe(f"{r['id']}: whether its receipt exists cannot be told; not fetched"))
            continue
        if exists:
            skipped += 1
            print(safe(f"{r['id']}: has a receipt; never overwritten (SN-11)"))
            continue
        plan.append((rid, r))
    return plan, skipped


def dry_run(plan: list, skipped: int, allowed: dict, limit: int, gate_problem: str) -> int:
    for _rid, r in plan:
        try:
            t = check_url(r["url"])
            what = f"would fetch {shown(r['url'])}" if t.host in allowed else \
                f"would refuse: {safe(t.host)[:MAX_SHOWN]} is not on the allow-list"
        except UrlRefused as exc:
            what = f"would refuse the url ({exc})"
        print(safe(f"{r['id']}: {what}"))
    print(safe(f"dry run: {len(plan)} row(s) need a receipt, {skipped} have one; up to {limit} would be fetched; "
               f"gate {GATE}: {gate_problem or CLEARED}. Nothing was fetched or written; add --network to fetch"))
    return 0


def fetch_all(fetcher: Fetcher, plan: list, skipped: int, allowed: dict, dir_fd: int, rec_rel: str, limit: int,
              now) -> int:
    """The fetch loop: one receipt per planned row the limit reaches, then the scan (SN-10)."""
    tally = {w: 0 for w in REASONS}
    written, failed, not_reached = [], [], 0
    for rid, r in plan:
        try:
            t = check_url(r["url"])
        except UrlRefused as exc:
            print(safe(f"{r['id']}: url refused ({exc}); no receipt written"))
            continue
        if t.host not in allowed:
            print(safe(f"{r['id']}: host-refused: {safe(t.host)[:MAX_SHOWN]} is not on the allow-list; no receipt "
                       "written"))
            continue
        try:
            fetcher.address(t.host)  # resolved once per run, before anything is sent to the host (SN-3)
        except Refused:
            verdict = "address-refused"  # recorded as the receipt's reason
        else:
            verdict = fetcher.robots(t.host)
        if verdict is None or not fetcher.take():
            not_reached += 1
            continue
        try:
            doc = fetch_one(fetcher, r, verdict, now)
        except Exception:  # noqa: BLE001 - never exception text (SN-12); the scan below still runs
            failed.append(Finding("fetch-error", r["id"], "the fetch failed inside the tool; no receipt written"))
            continue
        leftovers = []
        try:
            ok = write_receipt(dir_fd, rid, receipt_bytes(doc), leftovers)
        except (OSError, ValueError) as exc:
            failed.append(Finding("fetch-write", f"{rec_rel}/{rid}.json", f"not written: {reason(exc)}"))
            continue
        finally:
            for name in leftovers:
                print(safe(f"{r['id']}: the temporary file {rec_rel}/{name} could not be removed; it is not a "
                           "receipt and nothing reads it; delete it (S-4)"))
        if not ok:
            print(safe(f"{r['id']}: a receipt appeared meanwhile; not overwritten (SN-11)"))
            continue
        tally[doc["reason"]] += 1
        written.append((f"{rec_rel}/{rid}.json", doc))
        print(safe(f"{r['id']}: {doc['reason']} ({doc['status']}) {shown(r['url'])} -> {rec_rel}/{rid}.json"))
    scan = [scan_finding(rel, hit) for rel, doc in written for hit in scan_receipt(doc)]
    print_findings(failed + scan)
    counts = ", ".join(f"{w} {n}" for w, n in tally.items() if n) or "none"
    print(safe(f"fetch: {len(written)} receipt(s) written ({counts}); {not_reached} row(s) not reached under "
               f"--limit {limit}; {skipped} already had one. List each new receipt in the pull request (SN-10)"))
    return 1 if failed or scan else 0


def fetch_one(fetcher: Fetcher, row: dict, verdict, now) -> dict:
    """One row's fetch, as its receipt."""
    url = row["url"]
    if verdict in ("address-refused", "robots-refused"):
        return build_receipt(row, now(), 0, strip_url(url), NOT_TEXT, why=verdict)
    try:
        allowed = verdict is True or verdict.can_fetch(ROBOTS_AGENT, url)
    except ValueError:
        allowed = False
    if not allowed:
        return build_receipt(row, now(), 0, strip_url(url), NOT_TEXT, why="robots-refused")
    try:
        page = fetcher.page(url)
    except Refused as exc:
        return build_receipt(row, now(), exc.status, exc.final_url or strip_url(url), NOT_TEXT, why=exc.why)
    if page.content_type == NOT_TEXT:
        return build_receipt(row, now(), page.status, page.final_url, NOT_TEXT, why="not-text")
    try:
        found, context = look_for(row["quote"], page)
    except Exception:  # noqa: BLE001 - a parser error's text may hold page text: one word only (SN-12)
        return build_receipt(row, now(), page.status, page.final_url, page.content_type, body=page.body,
                             why="parse-error")
    return build_receipt(row, now(), page.status, page.final_url, page.content_type, body=page.body, found=found,
                         context=context, why="ok" if found else "not-found")


def look_for(quote: str, page: Page) -> tuple:
    """``(found, context)``: the page decoded, its HTML text extracted, and the quotation looked for under rule 1.10's
    fold in each stretch between :data:`SEPARATOR` marks, so never across removed hidden text."""
    text = decode(page.body, page.header)
    if page.content_type == "text/html":
        text = html_text(text)
    needle = fold(quote)
    if not needle:
        return False, None
    for stretch in text.split(SEPARATOR):
        if needle in fold(stretch):
            return True, context_for(quote, stretch)
    return False, None


if __name__ == "__main__":
    sys.exit(main())

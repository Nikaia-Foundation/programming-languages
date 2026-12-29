"""Shared by the monthly scripts. Only the Python standard library, so that nothing has to be installed."""
import collections, datetime, json, pathlib, re, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = pathlib.Path(__file__).resolve().parent
DATA = ROOT / "data"
REPORT = HERE / "report"  # not committed; becomes the text of the issue
TODAY = datetime.date.today()
GITHUB = re.compile(r"https?://(?:www\.|raw\.)?github(?:usercontent)?\.com/([\w.-]+/[\w.-]+)", re.I)


def languages():
    return json.loads((DATA / "languages.json").read_text("utf8"))


def evidence():
    out = {}
    for f in sorted((DATA / "evidence").glob("*.json")):
        out.update(json.loads(f.read_text("utf8")))
    return out


def dumps(x):
    return json.dumps(x, ensure_ascii=False)


def save(langs, ev):
    (DATA / "languages.json").write_text("[\n" + ",\n".join(map(dumps, langs)) + "\n]\n", "utf8")
    files = collections.defaultdict(dict)
    for k, v in ev.items():
        files[k[0]][k] = v
    for c, d in files.items():
        save_lines(DATA / "evidence" / f"{c}.json", d)


def load(name):
    return json.loads((HERE / name).read_text("utf8"))


def save_lines(path, d):
    """an object with one line per key, so that a change shows as one changed line"""
    path.write_text("{\n" + ",\n".join(json.dumps(k) + ": " + dumps(v) for k, v in d.items()) + "\n}\n", "utf8")


def report(name, text):
    REPORT.mkdir(exist_ok=True)
    (REPORT / f"{name}.md").write_text(text.rstrip() + "\n", "utf8")
    print(text)


def plain(s, n=120):
    """text from elsewhere, safe to put into an issue: no links, mentions, markup or line breaks"""
    s = re.sub(r"https?://\S+", "", str(s or ""))
    s = re.sub(r"[^\w .,;:'()+/=%&?!-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def key(name):
    """names compared without case, signs and words such as "language" """
    return re.sub(r"(programming|language|-?lang$|[^a-z0-9+#])", "", name.lower())


def fetch(url, limit=3_000_000, headers=None, timeout=40):
    """(status, type, text or bytes); status 0 means no answer"""
    q = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; language-directory-check)", **(headers or {})})
    try:
        with urllib.request.urlopen(q, timeout=timeout) as r:
            return r.status, r.headers.get("content-type") or "", r.read(limit)
    except urllib.error.HTTPError as e:
        return e.code, "", b""
    except Exception as e:  # no such host, reset, timeout, bad certificate
        return 0, type(getattr(e, "reason", e)).__name__, b""

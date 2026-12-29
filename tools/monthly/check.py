"""Checks that links still work and that the quoted sentences still stand on their pages.

    python3 tools/monthly/check.py [id ...]

Without ids it takes the sixth of the entries whose turn it is this month, so that every entry is
checked twice a year. It changes nothing: a page may be down for a day, and a sentence may have moved."""
import collections, concurrent.futures, html, re, shutil, subprocess, sys, threading, time, urllib.parse, zlib
from html.parser import HTMLParser
import lib

LINGUIST = "https://github.com/github-linguist/linguist/blob/main/lib/linguist/languages.yml"
DEAD = "address does not exist"


class Text(HTMLParser):
    HIDDEN = {"script", "style", "svg", "noscript"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        self.hidden += tag in self.HIDDEN
        a = dict(attrs)
        if tag == "meta" and a.get("content"):
            self.out.append(f"\n{a.get('name')}: {a['content']}\n")

    def handle_endtag(self, tag):
        if tag in self.HIDDEN:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.out.append(data)


def norm(s, links=False):
    """compares letters, digits and signs, not spaces, quotation marks, dashes, markup or case;
    links in Markdown lose their address, or keep it if links is set"""
    s = re.sub(r"\[\s*\d+\s*\]|\[edit\]", "", html.unescape(s))
    if not links:
        for _ in "ab":  # an image may stand inside a link
            s = re.sub(r"!?\[([^\[\]]*)\]\([^()]*\)", r"\1", s)
    s = re.sub("[‐‑−–—]", "-", s)
    return re.sub(r"[\s|*_`#<>()\[\]\\“”„\"‘’´'\u200b\ufeff]+", "", s).lower()


def read(url):
    """(texts to look in, None) or (None, what went wrong)"""
    base = url.split("#")[0]
    if base == LINGUIST:
        base = "https://raw.githubusercontent.com/github-linguist/linguist/main/lib/linguist/languages.yml"
    base = re.sub(r"^https://github\.com/([\w.-]+/[\w.-]+)/blob/", r"https://raw.githubusercontent.com/\1/", base)
    parts = urllib.parse.urlsplit(base)
    base = urllib.parse.urlunsplit(parts._replace(path=urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=~"), query=urllib.parse.quote(parts.query, safe="=&%/?:@!$'()*+,;~")))
    for wait in (0, 10):
        time.sleep(wait)
        code, kind, body = lib.fetch(base, 20_000_000)
        if code not in (0, 429, 502, 503):
            break
    if code in (404, 410):
        return None, f"status {code}"
    if code == 0 and kind == "gaierror":
        return None, DEAD
    if code != 200:
        return None, "no answer"
    if body[:5] == b"%PDF-":
        if not shutil.which("pdftotext"):
            return None, "no answer"
        text = subprocess.run(["pdftotext", "-layout", "-", "-"], input=body, capture_output=True).stdout.decode("utf8", "replace")
        return [re.sub(r"(\w)-\n\s*(\w)", r"\1\2", text), text], None
    text = body.decode("utf8", "replace")
    if "html" in kind or text.lstrip()[:1] == "<":
        p = Text()
        p.feed(text)
        return ["".join(p.out), text], None
    return [text], None


locks = collections.defaultdict(threading.Lock)


def check(job):
    """one page: (url, what went wrong, quotes that are gone)"""
    url, quotes = job
    host = urllib.parse.urlsplit(url).netloc
    with locks[host]:
        try:
            texts, wrong = read(url)
        except Exception as e:  # odd addresses and broken pages must not end the run
            texts, wrong = None, "no answer"
        time.sleep(1)
    gone = []
    both = [(links, norm(t, links)) for t in texts or [] for links in (False, True)]
    for i, q in quotes if texts else []:
        if not all(any(norm(p, links) in t for links, t in both) for p in re.split(r"\s*(?:\.\.\.|…)\s*", q)):
            gone.append((i, q))
    return url, wrong, gone


def main():
    langs, ev = lib.languages(), lib.evidence()
    ids = set(sys.argv[1:]) or {x["id"] for x in langs if zlib.crc32(x["id"].encode()) % 6 == lib.TODAY.month % 6}
    pages, users = collections.defaultdict(list), collections.defaultdict(set)
    for x in langs:
        if x["id"] in ids:
            pages[x["url"]]
            users[x["url"]].add(x["id"])
            for s in ev[x["id"]]:
                quotes = [(x["id"], q["quote"]) for q in s["quotes"] if q["quote"]]
                if quotes:
                    pages[s["url"]] += quotes
                    users[s["url"]].add(x["id"])
    by_host = collections.defaultdict(list)
    for u, q in pages.items():
        by_host[urllib.parse.urlsplit(u).netloc].append((u, q))
    with concurrent.futures.ThreadPoolExecutor(24) as pool:  # one page at a time from each host
        out = [r for rs in pool.map(lambda jobs: [check(j) for j in jobs], sorted(by_host.values(), key=len, reverse=True)) for r in rs]
    dead = [(u, w) for u, w, _ in out if w and w != "no answer"]
    silent = sum(w == "no answer" for _, w, _ in out)
    gone = [(i, u, q) for u, _, g in out for i, q in g]
    t = [f"## Links and quotes\n\n{len(ids):,} entries with {len(pages):,} pages checked. {silent:,} pages gave no usable answer to a program; that says nothing about them."]
    who = lambda u: ", ".join(f"`{i}`" for i in sorted(users[u])[:3])
    clean = lambda u: re.sub(r"[^!-_a-z~]", "", u)[:200]
    for head, rows in (
        ("Links that no longer work", [f"{who(u)}: `{clean(u)}` ({w})" for u, w in sorted(dead)]),
        ("Quotes that no longer stand on their page", [f"`{i}`: “{lib.plain(re.sub('https?://', '', q))}” on `{clean(u)}`" for i, u, q in sorted(gone)]),
    ):
        if rows:
            t.append(f"### {head} ({len(rows)})\n\n" + "\n".join("- " + r for r in rows[:60]) + (f"\n- … and {len(rows) - 60} more" if len(rows) > 60 else ""))
    lib.report("3-links", "\n\n".join(t))


if __name__ == "__main__":
    main()

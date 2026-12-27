# Programming languages

A searchable directory of programming languages, AI languages and other computer
languages: query, markup, configuration, shader, hardware, proof and esoteric ones.

Live at <https://languages.nikaia-lang.org>. It is a static site without a build step or dependencies.

| File | Content |
| --- | --- |
| `index.html` | the page |
| `assets/app.js` | search, filters, timeline |
| `assets/style.css` | styling, light and dark |
| `data/languages.json` | every entry |
| `data/evidence.json` | the source and the quoted sentence behind every value, by entry id |

## Run it locally

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000>. Opening `index.html` directly does not work, because
browsers do not load the JSON file from `file://`.

## Publishing

Every push to `main` is published to <https://languages.nikaia-lang.org> by Cloudflare
Workers Builds. The settings are in `wrangler.jsonc`; `.assetsignore` lists the files that
are not published.

## Every value has a source

Nothing is listed from memory. For each value, `data/evidence.json` names the page it was read
on, the day it was read and the sentence that supports it. Wikipedia is linked by a fixed
version. A value without a source is left out, so a missing value means "no source found",
not "no".

## Add a language

Add an object to `data/languages.json`, its sources to `data/evidence.json`, and open a pull
request.

```json
{
  "id": "rust",
  "name": "Rust",
  "year": 2012,
  "yearOf": "first release",
  "categories": ["general"],
  "paradigms": ["imperative", "functional", "concurrent"],
  "typing": "static",
  "by": "Graydon Hoare, Mozilla",
  "extensions": [".rs"],
  "url": "https://www.rust-lang.org",
  "official": true,
  "influences": ["C++", "OCaml", "Haskell"],
  "about": "Memory safety without a garbage collector, through ownership and borrowing.",
  "implementation": "rustc",
  "overhead": 2,
  "memory": "ownership",
  "features": { "memorySafe": "yes", "overflowChecked": "partial" },
  "sources": 1
}
```

- `id`: unique, lower case letters, digits and hyphens. `…/#rust` links to the entry.
- `aliases`: other words people search for, such as `golang` or `js`.
- `year` and `yearOf`: the year, and what happened in it: `first release`, `first publication`,
  `announcement`, `first implementation`, `design` or `standard`.
- `categories`: one or more of `general`, `ai`, `data`, `science`, `web`, `markup`, `shell`,
  `config`, `build`, `gpu`, `lowlevel`, `hardware`, `proof`, `blockchain`, `edu`, `creative`,
  `esoteric`. The labels are in `assets/app.js`.
- `paradigms`: any of `imperative`, `functional`, `object-oriented`, `logic`, `concurrent`,
  `array`, `declarative`, `stack-based`, `probabilistic`, `dataflow`.
- `typing`: `static`, `dynamic`, `gradual`, or `none` for untyped or not stated.
- `influences`: names exactly as in the list, so that they become links.
- `url` and `official`: the official site. If there is none, the best page about the language
  and `"official": false`.
- `distinct`: optional note that tells the language apart from others with the same name.
- `implementation`: the compiler or runtime that `overhead`, `memory` and `features` describe.
- `overhead`: 1 (zero, as in C) to 7 (very high, as in Python). The classes are explained on
  the page and in `assets/app.js`.
- `memory`: `manual`, `ownership`, `reference counting`,
  `reference counting with cycle collection`, `garbage collection` or `none`.
- `features`: a guarantee is `"yes"` if the language or its default tool enforces it, and
  `"partial"` if it covers only part of the language or has to be switched on. The ids are in
  `assets/app.js`.
- `sources`: the number of sources in `data/evidence.json`.

```json
"rust": [
  {
    "url": "https://doc.rust-lang.org/…",
    "title": "The Rust Programming Language",
    "read": "2026-12-27",
    "quotes": [{ "for": ["memorySafe"], "quote": "the exact sentence", "note": "optional" }]
  }
]
```

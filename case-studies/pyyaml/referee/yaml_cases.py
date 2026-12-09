"""Referee cases for PyYAML. yaml_cases.py <seed> <n> prints one hash per case; SHOW=<i> prints case i in full.

Covers: safe_dump/dump with every formatting option, load with three loaders, the token, event and node
streams with their marks, emit and serialize, malformed input (exception type and full message), and every
kind of input (str, bytes in three encodings, text and byte streams, documents larger than the read buffer).
"""
import datetime, hashlib, io, os, random, sys

import yaml

seed, n = int(sys.argv[1]), int(sys.argv[2])
show = int(os.environ.get("SHOW", -1))
AIM = os.environ.get("AIM")  # AIM=1: text dense in what the scanner's batched paths handle; load/scan/parse/compose only
r = random.Random(seed)
ALPHA = list("ab1 :#,?[]{}-\n") + ["  ", ": ", " #", "\t", "\x85", "\u2028", "\u2029", "\ufeff", "::", ":,", "'", '"', "é", "\r\n", "\r", "- ", "? ",
                                   "&a ", "*a", "!t ", "|", ">", "%", "@", "`", "\\", "\xa0", "\x7f", "\U0001F600", "---", "...", "#\ufeff", " \ufeff ", ":\t", ": #"]


class PeekLoader(yaml.SafeLoader):  # pass-through overrides: results must not depend on which methods a subclass replaces
    def peek(self, index=0):
        return super().peek(index)


class ForwardLoader(yaml.SafeLoader):
    def forward(self, length=1):
        return super().forward(length)


class UpdateLoader(yaml.SafeLoader):
    def update(self, length):
        return super().update(length)


def aimed_text():
    if r.random() < 0.45:
        t = "".join(r.choice(ALPHA) for _ in range(r.randint(1, 60)))
    else:
        lines = []
        for _ in range(r.randint(1, 8)):
            indent = " " * r.choice([0, 0, 2, 4, 1])
            key = "".join(r.choice("ab:?-x é") for _ in range(r.randint(1, 6)))
            val = "".join(r.choice(ALPHA) for _ in range(r.randint(0, 12)))
            form = r.random()
            if form < 0.4:
                lines.append(f"{indent}{key}: {val}")
            elif form < 0.6:
                lines.append(f"{indent}- {val}")
            elif form < 0.8:
                lines.append(f"{indent}[{val}, {key}:{val}, {{a:b, c: d}}]")
            else:
                lines.append(f"{indent}{val}   # comment \ufeff with a BOM" + r.choice(["", " ", "\t"]))
        t = r.choice(["\n", "\n", "\r\n", "\n\n", "\x85", "\u2028"]).join(lines) + r.choice(["", "\n", " ", "\n\n", "\x00"])
    return t * r.randint(80, 300) if r.random() < 0.06 else t

SCALARS = ["a", "hello world", "", "123", "1.5", "true", "null", "~", "yes", "No", "0x1F", "0o17", "1_000", "1e3", ".inf", "-.INF", ".nan",
           "2026-12-08", "2001-12-14t21:59:43.10-05:00", "é", "中文", "a: b", "- x", "#not comment", "with # hash", "'quoted'", '"dq"',
           "multi\nline", "two\n\nparas\n", "trailing ", " leading", "tab\there", "x" * 90, "word " * 30, "@at", "`tick", "%pct", "&anc", "*ali",
           "!tag", "|pipe", ">gt", "{brace", "[brack", "key:", ":colon", "?q", "-", "- ", "a,b", "\u2028", "\x07bell", "\U0001F600", "=", "<<",
           "190:20:30", "0b101", "+12", "1e", ".5", "5.", "012", "-0", "on", "OFF", "y", "N", "\\back", "a\\nb", "\xa0nbsp", "\ufeffbom", "---", "...",
           "a\rb", "end\n", "\n", "  ", "'", '"', "a'b\"c", "http://x.y/z?q=1#f", "C:\\dir", "0.1", "1e-3", "1E+5", "0.", "-.5", "+.inf", "NaN", "Null", "TRUE"]
FRAGMENTS = [
    "a: 1\nb: [1, 2, {c: d}]\n", "- x\n- y:\n    z: 1\n-\n  - nested\n", "key: |\n  literal\n   more\n\n  end\n", "key: >-\n  folded\n  text\n\n  para\n",
    "k: |+\n  keep\n\n", "k: |2\n    indented\n", "anchors:\n  a: &a {x: 1, y: [1, 2]}\n  b: *a\n  c:\n    <<: *a\n    z: 3\n", "? complex key\n: value\n? [a, b]\n: c\n",
    "'single ''quoted'' text': \"double \\\"q\\\" \\t \\u00e9 \\x41 \\\n  continued\"\n", "plain scalar\n  continues here\nother: x\n", "# comment\na: 1 # trailing\n\n\n# more\nb: 2\n",
    "---\na: 1\n...\n---\nb: 2\n", "%YAML 1.1\n%TAG !e! tag:example.com,2000:\n---\n!e!thing {a: 1}\n", "!!str 123\n", "!!set {a, b}\n", "!!omap [a: 1, b: 2]\n", "!!binary |\n  aGVsbG8=\n",
    "!custom {a: 1}\n", "[a, b, c]\n", "{a: 1, b: 2}\n", "[1, [2, [3, [4]]]]\n", "{a: [1, 2], b: {c: {d: e}}}\n", "empty: \nnull_: ~\nlist: []\nmap: {}\n",
    "ints: [1, -2, 0x1F, 0o17, 0b11, 1_000, +5, 190:20:30]\nfloats: [1.5, 1e3, .inf, -.inf, .nan, 1.5e-3, 6.8523015e+5, 190:20:30.15]\n",
    "bools: [yes, No, TRUE, false, on, Off, y, n]\ndates: [2026-12-08, 2001-12-14t21:59:43.10-05:00, 2001-12-14 21:59:43.10 -5, 2001-12-15 2:59:43.10]\n",
    "a:\n  b:\n    c:\n      d:\n        e: deep\n", "- - - - x\n", "a: 'it''s'\nb: \"line\\nbreak\"\n", "tab:\t'value'\n", "url: http://example.com:8080/path?x=1\ntime: 12:30:45\n",
    "- {a: 1,\n   b: 2}\n- [x,\n   y]\n", "long: " + "word " * 40 + "\n", "unicode: é中文\U0001F600\n", "- !!python/tuple [1, 2]\n", "a: !!float 1\nb: !!int '2'\nc: !!bool yes\nd: !!null ''\n",
    "merge:\n  - &x {a: 1}\n  - &y {b: 2}\n  - <<: [*x, *y]\n    c: 3\n", "key with spaces: value with: colon\n", "- |\n  block in seq\n- >\n  folded in seq\n", "\"quoted key\": 1\n'single': 2\n? |\n  block key\n: 3\n",
]
MUTATE = list(":-#[]{},&*!|>'\"%@` \t\n?\\\x00é\u2028\ufeff\r.~<=+0aZ") + ["  ", "\n\n", ": ", "- ", "---\n", "...\n", "!!", "<<: ", "\t\t", " #", "\\x", "\\u12", "&a ", "*a "]


def data(d=0):
    k = r.random()
    if d < 4 and k < 0.22:
        return {scalar_key(): data(d + 1) for _ in range(r.randint(0, 5))}
    if d < 4 and k < 0.4:
        return [data(d + 1) for _ in range(r.randint(0, 5))]
    if k < 0.62:
        return r.choice(SCALARS) if r.random() < 0.7 else "".join(r.choice("abc XYZ:-#\n'\"é,[]{}") for _ in range(r.randint(0, 40)))
    if k < 0.72:
        return r.choice([0, 1, -1, 255, 10**20, -(10**12), r.randint(-99999, 99999)])
    if k < 0.82:
        return r.choice([0.0, -0.0, 1.5, 1e300, 1e-7, float("inf"), float("-inf"), float("nan"), 3.0, 1e16, 0.1, r.random() * 1e6, 123456789.123])
    if k < 0.88:
        return r.choice([True, False, None])
    if k < 0.92:
        return r.choice([datetime.date(2026, 12, 8), datetime.datetime(2026, 12, 8, 1, 2, 3), datetime.datetime(2001, 12, 14, 21, 59, 43, 100000), b"bytes\x00\xff", b""])
    if k < 0.96:
        return r.choice([(1, 2), {1, 2, 3}, set(), (), 2 + 3j, range(3), frozenset("ab"), bytearray(b"x")])
    return r.choice(SCALARS)


def scalar_key():
    return r.choice(SCALARS + [1, 2.5, True, None, (1, 2), datetime.date(2026, 1, 1)]) if r.random() < 0.3 else "k" + str(r.randint(0, 30))


def opts():
    o = {}
    for name, choices in [("default_flow_style", [None, True, False]), ("indent", [1, 2, 3, 4, 7, 9, 10]), ("width", [0, 1, 20, 40, 1000]), ("allow_unicode", [True, False]),
                          ("sort_keys", [True, False]), ("explicit_start", [True, False]), ("explicit_end", [True, False]), ("canonical", [True, False]),
                          ("default_style", ['"', "'", "|", ">", ""]), ("line_break", ["\n", "\r\n", "\r"]), ("version", [(1, 1), (1, 2)]),
                          ("tags", [{"!e!": "tag:example.com,2000:"}]), ("encoding", ["utf-8", "utf-16", "utf-16-le"])]:
        if r.random() < 0.22:
            o[name] = r.choice(choices)
    return o


def mark(m):
    return None if m is None else (m.index, m.line, m.column)


def tok(t):
    return (type(t).__name__, sorted((k, repr(v)) for k, v in vars(t).items() if not k.endswith("_mark")), mark(t.start_mark), mark(t.end_mark))


def node(x, seen=None):
    seen = {} if seen is None else seen
    if id(x) in seen:
        return ("alias", seen[id(x)])
    seen[id(x)] = len(seen)
    v = x.value
    if isinstance(x, yaml.SequenceNode):
        v = [node(i, seen) for i in v]
    elif isinstance(x, yaml.MappingNode):
        v = [(node(a, seen), node(b, seen)) for a, b in v]
    return (type(x).__name__, x.tag, v, mark(x.start_mark), mark(x.end_mark), getattr(x, "style", None), getattr(x, "flow_style", None))


def attempt(f):
    out = []
    try:
        res = f()
        if hasattr(res, "__next__"):
            for item in res:
                out.append(item)
        else:
            out.append(res)
    except RecursionError:
        out.append("RecursionError")
    except Exception as e:  # the type and the whole message are part of the behavior
        out.append((type(e).__name__, str(e)))
    return out


def some_text():
    if AIM:
        return aimed_text()
    k = r.random()
    if k < 0.3:
        t = attempt(lambda: yaml.safe_dump(data(), **{k: v for k, v in opts().items() if k != "encoding"}))[0]
        t = t if isinstance(t, str) else r.choice(FRAGMENTS)
    elif k < 0.85:
        t = r.choice(["", "---\n", "---\n", "\n"]).join(r.choice(FRAGMENTS) for _ in range(r.randint(1, 4)))
    else:
        t = ("".join(r.choice(FRAGMENTS[:12]) for _ in range(3)) + "---\n") * r.randint(20, 60)  # crosses the 4096-char read buffer
    if r.random() < 0.5:
        for _ in range(r.randint(1, 4)):
            i = r.randint(0, len(t))
            op = r.random()
            if op < 0.4:
                t = t[:i] + r.choice(MUTATE) + t[i:]
            elif op < 0.7:
                t = t[:i] + t[i + r.randint(1, 3):]
            elif op < 0.85:
                lines = t.split("\n")
                j = r.randrange(len(lines))
                lines[j] = " " * r.randint(1, 5) + lines[j] if r.random() < 0.5 else lines[j].lstrip()
                t = "\n".join(lines)
            else:
                t = t[:i] + t[max(0, i - r.randint(1, 30)):i] + t[i:]
    return t


def as_input(t):
    k = r.random()
    try:
        if k < 0.6:
            return t
        if k < 0.7:
            return t.encode("utf-8")
        if k < 0.76:
            return t.encode("utf-16")
        if k < 0.8:
            return b"\xef\xbb\xbf" + t.encode("utf-8")
        if k < 0.9:
            return io.StringIO(t)
        return io.BytesIO(t.encode("utf-8"))
    except UnicodeEncodeError:
        return t


def case():
    k = 0.26 + r.random() * 0.64 if AIM else r.random()
    if k < 0.2:
        obj, o = data(), opts()
        dump = r.choice([yaml.safe_dump, yaml.safe_dump, yaml.dump])
        text = attempt(lambda: dump(obj, **o))
        back = attempt(lambda: yaml.load(text[0], Loader=yaml.FullLoader)) if isinstance(text[0], (str, bytes)) else None
        return ("dump", dump.__name__, obj, o, text, back)
    if k < 0.26:
        objs, o = [data() for _ in range(r.randint(0, 4))], opts()
        return ("dump_all", objs, o, attempt(lambda: yaml.safe_dump_all(objs, **o)))
    t = some_text()
    if k < 0.55:
        L = r.choice([yaml.SafeLoader, yaml.SafeLoader, yaml.FullLoader, yaml.BaseLoader] + ([PeekLoader, ForwardLoader, UpdateLoader] if AIM else []))
        return ("load", L.__name__, t, attempt(lambda: yaml.load_all(as_input(t), Loader=L)))
    if k < 0.68:
        return ("scan", t, [tok(x) if hasattr(x, "start_mark") else x for x in attempt(lambda: yaml.scan(as_input(t)))])
    if k < 0.8:
        return ("parse", t, [tok(x) if hasattr(x, "start_mark") else x for x in attempt(lambda: yaml.parse(as_input(t)))])
    if k < 0.9:
        return ("compose", t, [node(x) if isinstance(x, yaml.Node) else x for x in attempt(lambda: yaml.compose_all(as_input(t)))])
    o = {k: v for k, v in opts().items() if k in ("canonical", "indent", "width", "allow_unicode", "line_break")}
    if k < 0.95:
        return ("emit", t, o, attempt(lambda: yaml.emit(yaml.parse(t), **o)))
    return ("serialize", t, o, attempt(lambda: yaml.serialize_all(yaml.compose_all(t), **o)))


for i in range(n):
    c = case()
    if i == show:
        print(repr(c))
    print(hashlib.sha1(repr(c).encode("utf-8", "backslashreplace")).hexdigest()[:16])

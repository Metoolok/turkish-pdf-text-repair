#!/usr/bin/env python3
"""Extract text from Turkish PDFs and repair the damage extraction causes.

Usage:
  python turkish_pdf.py notes.pdf --out notes.md
  python turkish_pdf.py notes.pdf --search "ışık"
  python turkish_pdf.py notes.txt --out clean.md      (.txt and .md work too)

Only pypdf is needed, and only for PDF input. The script makes no network
calls, and writes nothing except the file given with --out.
"""
import argparse
import re
import sys
import unicodedata
from collections import Counter, defaultdict

LETTERS = "a-zA-ZçğıöşüÇĞİÖŞÜâîûÂÎÛ"
WORD = re.compile(f"[{LETTERS}]+")
SPECIAL = set("ğışĞİŞ")  # the six letters missing from Latin-1

# 1. Turkish (cp1254) bytes that were read as Western European (cp1252).
LEGACY = str.maketrans("ýþðÝÞÐ", "ışğİŞĞ")

# 2. UTF-8 bytes that were read as cp1252: "ÅŸ" is really "ş".
DOUBLE = {c.encode("utf-8").decode("cp1252"): c for c in "çğıöşüÇĞİÖŞÜâîû"}

# 3. LaTeX PDFs often store the accent and the letter separately: "¸s", "˘g".
ACCENTS = {
    "¸": dict(zip("scSC", "şçŞÇ")),
    "˘": dict(zip("gG", "ğĞ")),
    "¨": dict(zip("ouOU", "öüÖÜ")),
    "˙": {"I": "İ"},
}

SYMBOLS = {"\uf0b7": "•", "\uf0a7": "•", "ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff",
           "\u00ad": "", "\u00a0": " "}

# Word starts that are safe to rebuild even if the document never spells the
# word correctly. Kept long enough not to collide with "variable + word".
ROOTS = ("işle", "işar", "işçi", "eşit", "eşya", "aşağı", "aşama", "aşırı",
         "ışık", "hızl", "sıfır", "sınır", "sınıf", "sınav", "sıcak", "kısım",
         "kısm", "kırmız", "şekil", "şekl", "bağla", "bağlı", "dağıl", "değer",
         "değiş", "değil", "doğru", "doğal", "eğitim", "eğri", "ağırl", "öğren",
         "öğret", "sağla", "çıkar", "başla", "karşı", "çalış", "yanlış",
         "aşınd", "ağaç", "diğer", "yığın")

# Real words. "bir şey" must not become "birşey", even if the document has
# that common misspelling somewhere else.
STANDALONE = {"şey", "şeyi", "şeyin", "şeye", "şeyler", "şu", "şunu", "şimdi",
              "şekil", "şekilde", "şeklinde", "şart", "ışık", "ışın", "ısı",
              "şık", "şıkkı"}


def fold(text):
    """Lowercase the Turkish way: I -> ı and İ -> i (str.lower gets both wrong)."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def loose(text):
    """Drop Turkish marks so a query typed as "isik" still finds "ışık"."""
    return fold(text).translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))


def read_pages(path):
    if not path.lower().endswith(".pdf"):
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read().split("\f")
    try:
        from pypdf import PdfReader
    except ImportError:
        sys.exit("pypdf is missing. Install it with: pip install pypdf")
    reader = PdfReader(path)
    if reader.is_encrypted and not reader.decrypt(""):
        sys.exit("This PDF is password protected. Ask the user for an unlocked copy.")
    return [page.extract_text() or "" for page in reader.pages]


def fix_accents(text, report):
    for accent, table in ACCENTS.items():
        if accent not in text:
            continue
        letters = "".join(table)
        total = text.count(accent)
        # Some PDFs put the accent before its letter, others after it. Use the
        # order that leaves fewer accents without a letter.
        before = total - len(re.findall(f"{accent} ?[{letters}]", text))
        after = total - len(re.findall(f"[{letters}]{accent}", text))
        if before <= after:
            pattern = f"{accent} ?([{letters}])"
        else:
            pattern = f"([{letters}]){accent}"
        text, count = re.subn(pattern, lambda m: table[m.group(1)], text)
        report["separated accents"] += count
    return text


def fix_characters(pages, report):
    text = "\f".join(pages)

    for bad, good in DOUBLE.items():
        report["double-encoded letters"] += text.count(bad)
        text = text.replace(bad, good)

    # þ, ð and ý are real letters in other languages, so convert them only
    # when they clearly stand in for the Turkish ones.
    legacy = sum(text.count(c) for c in "ýþðÝÞÐ")
    real = sum(text.count(c) for c in SPECIAL)
    if legacy >= 5 and legacy > real:
        text = text.translate(LEGACY)
        report["wrong code page letters"] += legacy

    text = fix_accents(text, report)
    composed = unicodedata.normalize("NFC", text).replace("i\u0307", "i")
    report["split Unicode letters"] += len(text) - len(composed)
    text = composed

    for bad, good in SYMBOLS.items():
        report["bullets, ligatures, hidden characters"] += text.count(bad)
        text = text.replace(bad, good)
    return text.split("\f")


def vocabulary(pages):
    """Count each word, and remember which word came before it."""
    counts, previous = Counter(), defaultdict(Counter)
    for page in pages:
        for line in page.splitlines():
            last = ""
            for match in WORD.finditer(line):
                word = fold(match.group())
                counts[word] += 1
                previous[word][last] += 1
                last = word
    return counts, previous


def join_split_words(pages, report):
    """Rejoin "i şlem" -> "işlem", using the document itself as the dictionary."""
    counts, previous = vocabulary(pages)
    joined_log, review = Counter(), Counter()
    pair = re.compile(f"(?<![{LETTERS}'’])([{LETTERS}]+) ([{LETTERS}]+)(?![{LETTERS}])")

    def stands_alone(word, left):
        """True if `word` is used by itself somewhere else in the document."""
        if word in STANDALONE:
            return True
        return any(prev != left and len(prev) != 1 for prev in previous[word])

    def decide(left, right):
        l, r = fold(left), fold(right)
        whole = l + r
        touches = left[-1] in SPECIAL or right[0] in SPECIAL
        # A capital in the middle means two words, unless all is uppercase.
        if right[0].isupper() and not (left.isupper() and right.isupper()):
            return "keep"
        if r in ("ı", "ş", "ğ"):          # never a Turkish word by itself
            return "join" if counts[whole] else "review"
        if r[0] == "ğ":                   # no Turkish word starts with ğ
            return "join"
        if stands_alone(r, l):
            return "keep"
        if touches and (counts[whole] or
                        (len(l) <= 2 and whole.startswith(ROOTS))):
            return "join"
        if len(l) == 1 and counts[whole] >= 3:
            return "join"
        return "review" if touches and len(l) == 1 else "keep"

    def repair(line):
        position = 0
        while True:
            match = pair.search(line, position)
            if not match:
                return line
            left, right = match.groups()
            verdict = decide(left, right)
            if verdict == "join":
                line = line[:match.start()] + left + right + line[match.end():]
                joined_log[f"{left} {right} -> {left}{right}"] += 1
                position = match.start()   # "s ay ısı" may need a second pass
            else:
                if verdict == "review":
                    review[f"{left} {right}"] += 1
                position = match.start(2)

    fixed = ["\n".join(repair(line) for line in page.split("\n")) for page in pages]
    report["split words"] += sum(joined_log.values())
    return fixed, joined_log, review


def join_hyphens(pages, report):
    """Rejoin words cut at a line end, when the whole word appears elsewhere."""
    counts, _ = vocabulary(pages)

    def repair(match):
        if counts[fold(match.group(1) + match.group(2))]:
            report["line-end hyphens"] += 1
            return match.group(1) + match.group(2) + "\n"
        return match.group()

    pattern = re.compile(f"([{LETTERS}]+)-[ \t]*\n[ \t]*([{LETTERS}]+)[ \t]?")
    return [pattern.sub(repair, page) for page in pages]


def tidy(page):
    page = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in page.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", page).strip()


def search(pages, query, limit):
    exact = re.compile(re.escape(fold(query)))
    # Without Turkish marks "isik" would also hit "değişik", so match word starts.
    marks_off = re.compile(r"\b" + re.escape(loose(query)))
    for name, normal, wanted in (("exact", fold, exact),
                                 ("ignoring Turkish marks", loose, marks_off)):
        hits = [(number, line.strip())
                for number, page in enumerate(pages, 1)
                for line in page.splitlines() if wanted.search(normal(line))]
        if hits:
            print(f'{len(hits)} matching lines for "{query}" ({name})')
            for number, line in hits[:limit]:
                print(f"  p.{number}: {line}")
            if len(hits) > limit:
                print(f"  ... {len(hits) - limit} more (raise --limit)")
            return
    print(f'No match for "{query}".')


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Windows consoles
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file")
    parser.add_argument("--out", help="write the repaired text here (Markdown)")
    parser.add_argument("--search", help="find text, with Turkish-aware matching")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    report = Counter()
    pages = read_pages(args.file)
    empty = [n for n, page in enumerate(pages, 1) if len(page.strip()) < 20]
    pages = fix_characters(pages, report)
    pages, joined, review = join_split_words(pages, report)
    pages = join_hyphens(pages, report)
    pages = [tidy(page) for page in pages]

    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            for number, page in enumerate(pages, 1):
                handle.write(f"<!-- page {number} -->\n\n{page}\n\n")

    if args.search:
        search(pages, args.search, args.limit)
        return

    print(f"Pages: {len(pages)}")
    if empty:
        print(f"Pages with almost no text (scanned? need OCR): {empty}")
    print("Repairs:")
    for name, count in report.items():
        if count:
            print(f"  {name}: {count}")
    if not sum(report.values()):
        print("  none needed")
    symbols = sum(1 for page in pages for c in page if "\ue000" <= c <= "\uf8ff")
    if symbols:
        print(f"Unreadable symbols left: {symbols} (usually formulas; view those pages)")
    if joined:
        print("Joined words:")
        for text, count in joined.most_common(args.limit):
            print(f"  {text}  x{count}")
    if review:
        print("REVIEW (left unchanged, decide from context):")
        for text, count in review.most_common(args.limit):
            print(f"  {text}  x{count}")


if __name__ == "__main__":
    main()

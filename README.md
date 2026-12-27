It is also on [Agensi](https://www.agensi.io/skills/turkish-pdf-text-repair), free to use.

# Turkish PDF Text Repair

An agent skill and a small Python script that repair the damaged text you get when you copy or extract text from Turkish PDFs.

Türkçe PDF'lerden çıkarılan metindeki bozuk harfleri ve bölünmüş kelimeleri onarır. Yapay zekâ ajanlarıyla ya da tek başına kullanılabilir.

## What it repairs

| Problem | Example | Result |
| --- | --- | --- |
| Split word | `i şlem` | `işlem` |
| Wrong code page | `Iþýk` | `Işık` |
| UTF-8 read as Latin | `Ä±ÅŸÄ±k` | `ışık` |
| Detached accent | `¸sekil` | `şekil` |
| Letter and mark stored separately | `s` + U+0327 | `ş` |

It also searches with the Turkish rules for `I`/`ı` and `İ`/`i`, so `ışık` finds `IŞIK`.

## Use it with an agent

Copy this folder into your agent's skills folder. For Claude Code:

```bash
git clone https://github.com/Metoolok/turkish-pdf-text-repair.git ~/.claude/skills/turkish-pdf-text-repair
```

Then ask, for example: *"Bu PDF'i özetle, metin bozuksa önce onar."*

It is also on [Agensi](https://www.agensi.io/creators/metin-mert-turan).

## Use only the script

You need Python 3, plus `pypdf` for PDF input.

```bash
pip install pypdf
python scripts/turkish_pdf.py input.pdf --out repaired.md
python scripts/turkish_pdf.py input.pdf --search "ışık"
```

Example report:

```text
Pages: 1
Repairs:
  split words: 1
Joined words:
  i şlem -> işlem  x1
```

## How it decides

The script has no dictionary file. It joins a split word when the whole word appears elsewhere in the same document, or when it starts with one of a few safe roots. Doubtful cases are listed for review and left unchanged.

## Limits

- No OCR. Scanned pages are reported, not read.
- Formulas are not repaired.
- Some split words remain, mostly in short documents. Parts that are also real words, such as `ısı` in `say ısı`, are left alone.

## License

[MIT](LICENSE)

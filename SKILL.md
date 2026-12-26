---
name: turkish-pdf-text-repair
description: Extract, repair and search text from Turkish PDFs. Use when a PDF, or text copied from one, contains Turkish and looks damaged (split words such as "i şlem" or "say ısı", wrong letters such as "þ", "ý", "ð" or "ÅŸ", detached accents such as "¸s"), when searching a Turkish document misses words containing İ, I, ı, ş or ğ, or before summarizing, translating or indexing a Turkish PDF.
summary: Fixes broken ı, ş, ğ and İ in text extracted from Turkish PDFs, rejoins split words, and searches with Turkish-aware matching. Runs locally.
version: 1.0.0
tags: [turkish, pdf, text-extraction, ocr, nlp]
keywords: [turkish pdf, türkçe pdf, mojibake, encoding, rag]
use_cases:
  - Clean a Turkish PDF before summarizing or translating it
  - Prepare Turkish documents for search or RAG
  - Find a word in a Turkish PDF and get its page numbers
---

# Turkish PDF text repair

Text pulled out of Turkish PDFs often looks fine at a glance but has broken words in it. A summary, translation or search built on that text inherits the errors. Repair the text first, then do what the user asked.

## Steps

1. Run the script on the file. It accepts `.pdf`, `.txt` and `.md`.

   ```bash
   python scripts/turkish_pdf.py input.pdf --out repaired.md
   ```

   PDF input needs `pypdf`. If it is missing, ask the user before running `pip install pypdf`.

2. Read the report it prints.
   - **Repairs / Joined words**: what was changed. Skim the joined words and undo any that is wrong in context.
   - **REVIEW**: possible split words the script left alone. Look at each one in `repaired.md`. In maths, `b şeklinde` can mean "in the form b", so join only when the sentence needs it.
   - **Pages with almost no text**: these pages are probably scans. The script does not do OCR. Tell the user which pages are affected and use an OCR tool if one is available.
   - **Unreadable symbols left**: usually formulas. Look at those pages as images. Never guess a formula from the extracted text.

3. Read through `repaired.md` before using it. The script only joins a split word when it has evidence, so some splits can remain, mostly in short documents. Fix the obvious ones and leave the doubtful ones.

4. Do the user's task with the repaired text. Page numbers are kept as `<!-- page N -->`, so cite pages when you quote or summarize.

## Searching

```bash
python scripts/turkish_pdf.py input.pdf --search "ışık"
```

This prints page numbers with the matching lines. Do not use a plain case-insensitive search on Turkish text: in Turkish the lowercase of `I` is `ı` and the lowercase of `İ` is `i`, so `IŞIK` and `ışık` do not match in most tools. If there is no exact match, the script tries again without Turkish marks, so `isik` still finds `ışık`.

## Rules

- Never edit the original file. Write to a new one.
- Repair letters and spacing only. Do not correct the author's spelling or grammar unless asked.
- Tell the user, in one or two sentences, what was repaired and what is still uncertain.

## What gets repaired

| Problem | Example | Result |
| --- | --- | --- |
| Split word | `i şleminin`, `say ısının` | `işleminin`, `sayısının` |
| Wrong code page | `Iþýk` | `Işık` |
| UTF-8 read as Latin | `Ä±ÅŸÄ±k` | `ışık` |
| Detached LaTeX accent | `¸sekil`, `da˘g` | `şekil`, `dağ` |
| Letter and mark stored separately | `s` + U+0327 | `ş` |
| Line-end hyphen | `geliş-` / `tirme` | `geliştirme`, if the document has the whole word elsewhere |

`þ`, `ð` and `ý` are changed only when the document clearly uses them in place of Turkish letters, so Icelandic names stay as they are.

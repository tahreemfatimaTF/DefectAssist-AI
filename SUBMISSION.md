# AI Leaderboard submission: DefectAssist AI

**Author:** Tahreem Fatima

**Summary:** DefectAssist AI turns rough QA notes into structured defect reports on the tester's own computer. Where the notes leave something out, it asks a question instead of guessing.

## Problem

Bug notes are often incomplete. A general AI assistant can make them look finished by filling the gaps with guesses, which misleads whoever investigates the bug.

## Solution

Gemma 3 4B drafts the report. Python code then compares each fact with the original notes, removes what does not match, and lists what is missing. The tester sees the draft, the open questions, any removed text and a completeness checklist, and can export the report as Markdown or JSON.

## How AI is used

- **In the product:** `gemma3:4b`, running locally through Ollama, extracts facts and suggests severity and priority.
- **In development:** built with Claude Code. Commits carry AI co-author attribution.

## Measured results

- **Real AI run:** 21 of 23 field checks passed across four synthetic scenarios, with one `gemma3:4b` run each on CPU. Model time was about 20 to 29 seconds per report.
- **Tuning:** three scenarios were used to improve the tool, rising from 8/17 to 15/17. The fourth was not, and passed 6 of 6.
- **Known failures:** with very vague notes, the model listed a fragment as a step and the app's name as the environment.
- **Priority:** the model suggested P1 for all four scenarios, so its priority suggestions need particular care.
- **Automated tests:** 22 passed locally. GitHub Actions runs the same tests on Ubuntu and Windows; see the [latest runs](https://github.com/tahreemfatimaTF/DefectAssist-AI/actions/workflows/ci.yml).

No time savings were measured, so none are claimed.

## Privacy

All test data is invented. Notes are processed on the same computer. A scan covers publishable files and Git metadata.

## Limitations

The checks compare words rather than meaning, the evaluation is very small, and the tool can miss invented details. **Severity and priority are AI suggestions that a person must review before use**, along with the rest of the report.

## Try it

```
ollama pull gemma3:4b
python -m defectassist serve
```

Then open http://127.0.0.1:8765 and choose a synthetic example. See [README.md](README.md) for details.

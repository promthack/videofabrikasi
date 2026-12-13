# Contributing to Video Fabrikasi

Video Fabrikasi turns one topic prompt into a finished Turkish narrated video.
Contributions that keep it simple, fast and dependency-light are welcome.

## Ground rules

- **Keep it runnable.** The app must work end-to-end with just
  `pip install -r requirements.txt` + ffmpeg. No heavy frameworks.
- **Generation must never stall.** `plan.py` always falls back to the local
  template when the NIM API is unreachable — preserve that guarantee.
- **Turkish output is the product.** UI strings and narration stay in Turkish.

## Tests

`plan.py`'s pure functions (clipping, JSON repair, quality checks, fallback
plan) are covered by unit tests that need no API key and no Pillow:

```bash
python -m unittest discover -s tests -v
```

Please add tests for any change to plan parsing/normalisation logic.

## Workflow

1. Fork, branch, keep commits small and focused.
2. Run the test suite before opening a PR.
3. Describe what changed and why; link related issues.

## Reporting bugs

Use the bug report template — include OS, Python version, whether
`NVIDIA_API_KEY` was set, and the topic you used.

# Contributing

Thanks for helping improve NorthVision Traffic! Contributions of all
sizes are welcome — bug reports, docs, examples, and code.

## Quick setup

```bash
git clone https://github.com/abusamet/northvision-traffic.git
cd northvision-traffic
PYTHONPATH=src python3 -m northvision_traffic demo   # sanity check
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Python 3.11+; the core is standard-library only, so there is nothing
else to install. See [QUICKSTART.md](QUICKSTART.md) for Windows notes.

## Ground rules

1. Fork the repo and create a branch from `main`.
2. Keep the core stdlib-only; optional integrations (YOLO, OCR, alert
   senders) stay behind adapters with actionable errors when absent.
3. Add or update tests for every behaviour change. No network calls and
   no real personal data, camera credentials, or plate numbers in
   tests, examples, or docs — fictional data only.
4. Enforcement-related changes must preserve the human approval gate:
   drafts stay `pending_review` until an officer approves, and no code
   path may fine or issue automatically.
5. Alerts stay dry-run by default; secrets stay in environment
   variables; stream URLs stay masked in display/export paths.
6. Update README/CHANGELOG when behaviour or commands change, and make
   sure every documented command actually runs.

## Pull requests

Open a PR describing the change, the tests you ran, and any privacy or
safety impact. Small, focused PRs merge fastest. CI (Python
3.11–3.13: tests + demo) must be green.

## Reporting bugs / requesting features

Use the issue templates — they ask for the details maintainers need
(Python version, OS, detector used, reproduction steps). For security
issues, follow [SECURITY.md](SECURITY.md) instead of a public issue.

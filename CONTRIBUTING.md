# Contributing

Thanks for helping improve NorthVision Traffic.

1. Fork the repo and create a branch from `main`.
2. Keep the core stdlib-only; optional integrations stay behind adapters.
3. Add or update tests for every behaviour change. No network calls and no
   real personal data, camera credentials, or plate numbers in tests.
4. Run the suite: `PYTHONPATH=src python -m unittest discover -s tests -v`
5. Enforcement-related changes must preserve the human approval gate:
   drafts stay `pending_review` until an officer approves, and no code path
   may fine or issue automatically.
6. Open a pull request describing the change, tests run, and any privacy or
   safety impact.

# Disclosure

Last updated: Phase 2

## AI models used by the product

None yet. Intent detection is rule-based (`api/app/services/intents.py`).

| Model | Version | Purpose | Data sent to it |
|---|---|---|---|
| (none) | | | |

## Data

| Data | Source |
|---|---|
| Sample task packs (`packs/*.json`) | Written by the team |
| Test inputs (`api/tests`) | Written for this project |

No training data is collected or scraped. No model is trained.

## What the system does not do

- It gives no safety, medical, engineering, legal or financial conclusions.
- It has no real authentication. The worker and reviewer role is self-declared.

## Language model (Phase 2)
- Model: openai/gpt-oss-20b (open weights, Apache 2.0), through the Groq free tier.
- Purpose: rewording checklist instructions and labelling messages the rules cannot match.
- Data sent: the pack instruction or the worker's chat message. We train no model.
- Off without an API key. It never writes a value or decides pass or fail.
# Disclosure

Last updated: Phase 4

## AI models used by the product

| Model | Runs on | Purpose | Data sent to it | Licence |
|---|---|---|---|---|
| openai/gpt-oss-20b | Groq (hosted) | Reword step instructions; label messages the rules cannot match | Pack instruction or worker's message | Apache 2.0 |
| Whisper large-v3 | Groq (hosted), when `STT_PROVIDER=groq` | Speech to text | Voice recording and task terms from the pack | See model card |
| Whisper small (faster-whisper) | Our own machine | Offline and fallback speech to text | Nothing leaves the machine | MIT |
| qwen/qwen3.8-27b | Groq (hosted), when `VISION_PROVIDER=groq` | Short factual description of a photo | Resized photo, with location metadata removed | See model card |
| Tesseract (`eng` and `hin` data) | Our own machine | Read printed English and Hindi text in photos and documents | Nothing leaves the machine | Apache 2.0 |s

All hosted models are used on the Groq free tier. Model names can be changed through environment settings.

## What the models may not do

- No model decides pass or fail. Quality checks, number parsing and workflow rules are plain Python.
- A spoken value is saved only after the worker says yes.
- A photo description never creates or changes a field value. Sentences containing judgment words are removed from it.
- If a model is off or fails, the worker can type instead.

## Data

| Data | Source |
|---|---|
| Sample task packs (`packs/`) | Written by the team |
| Automated test inputs (`api/tests`) | Generated or written for this project |
| Test voice recordings | Recorded by the team and volunteers, with their consent |
| Test photos | Taken by the team |

We collect and scrape no training data, and we train no model. Recordings and photos are not committed to the repository.

## Privacy

- Location and device metadata are removed from photos before they are stored.
- Faces and house numbers are **not** blurred automatically. Avoid capturing them.
- With hosted models switched on, messages, recordings and photos leave the worker's device and our server.

## What the system does not do

- It gives no safety, medical, engineering, legal or financial conclusions.
- It has no real authentication. The worker and reviewer role is self-declared.
# Failure log

Wrong or missed results from the speech and copilot pipeline.

| Date | Condition | Input (said) | Expected | Actual | Cause | Impact | Fixed? |
|---|---|---|---|---|---|---|---|
| 2026-12-25 | (add) | pressure paanch bar hai | Transcript ends "bar hai"; value 5 bar | "Pressure 5 bar hair" | Groq whisper-large-v3 misheard "hai" | Transcript wrong; number and unit correct | No |
# Extraction evaluation (2026-12-26, 2 runs)

## Full pipeline

| Field type | Precision | Recall | Invented values |
|---|---|---|---|
| text | 67% | 67% | 0 |
| number | 100% | 100% | 0 |

## LLM only

| Field type | Precision | Recall | Invented values |
|---|---|---|---|
| text | 67% | 67% | 0 |
| number | 50% | 50% | 1 |

## Wrong or missed (copy into failure_log.md with the cause)

- Full pipeline: example_1: condition wrong value 'the cover has some rust'
- Full pipeline: example_1: condition missed 'some rust'
- LLM only: example_1: condition wrong value 'the cover has some rust'
- LLM only: example_1: condition missed 'some rust'
- LLM only: example_2: voltage wrong value '212'
- LLM only: example_2: voltage missed '210'

# Task Pack Format

A Task Pack defines a field activity that a worker needs to complete. It contains instructions, input fields, validation rules, calculations, escalation conditions, reference assets and terminology.

## Sample Task Packs

- `sample_service_visit.json` – Basic equipment service visit.
- `sample_equipment_check.json` – Equipment condition inspection.

## JSON Structure

Each Task Pack follows version 1 of the format.

| Property | Description |
|---|---|
| `pack_id` | Unique identifier for the task pack |
| `version` | Task pack version (must be greater than 0) |
| `title` | Display name |
| `steps` | Ordered instructions for the worker |
| `fields` | Information the worker must enter |
| `validation_rules` | Rules used to validate entered values |
| `calculations` | Derived values or calculations |
| `escalation_triggers` | Conditions that require escalation |
| `supplied_assets` | Reference documents, photos or audio |
| `terminology` | Translations of technical terms |

## Steps

Each step contains:

- `id`: Unique step identifier.
- `instruction`: Instruction displayed to the worker.
- `required_evidence_types`: Evidence expected, such as photo, number or text.

## Fields

Each field contains:

- `id`: Unique field identifier.
- `label`: Display label.
- `type`: Input type, such as text or number.
- `required`: Whether the field is mandatory.
- `unit`: Optional measurement unit.

## Supplied Assets

Assets provide reference material to workers.

Supported types:

- `document`
- `photo`
- `audio`

Each asset contains an ID, type and file path. An optional `step_id` associates it with a particular task step. If provided, the step ID must exist in the task pack.

## Terminology

Terminology supports multilingual field instructions.

Each entry contains:

- `term`: Technical term identifier.
- `translations`: Language-code-to-translation mapping.
- `unit`: Optional measurement unit.

Example:

```json
{
  "term": "voltage",
  "translations": {
    "en": "Voltage",
    "hi": "वोल्टेज",
    "hinglish": "Bijli ka voltage"
  },
  "unit": "V"
}
```

## Validation and Loading

Task packs are validated using Pydantic before registration.

The loader checks:

- Required properties and data types.
- Valid task pack version.
- Supported supplied asset types.
- Valid asset-to-step references.

Malformed JSON and invalid task pack definitions produce readable errors.

## Adding a New Task Pack

1. Create a new `.json` file inside the `packs/` directory.
2
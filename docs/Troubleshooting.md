# Development troubleshooting

## SQLite database locked
Stop duplicate backend processes, check nothing else holds the database, then restart.

## Task pack loading fails
Check JSON syntax, required fields, field types and step references (including supplied assets).

## Task session returns 404
Check that the worker exists and is active, and that the task pack ID and version exist and are active.

## API returns 422
Compare field names and types with the schema in Swagger (`/docs`).

## Tests fail with database errors
Use an isolated SQLite database, import all models before creating tables and clear dependency overrides after tests.

## Tests fail with "No such file or directory: 'ffmpeg'"
Install ffmpeg (`sudo apt install ffmpeg`). CI needs the same install step.

## Audio upload returns 415
Read the response message: either the audio type is not accepted or ffmpeg could not decode the file.

## "Another next dev server is already running"
Stop the old process using the PID shown in the message, then start again.
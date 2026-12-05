Add `initial_files` parameter to `CliRunner.isolated_filesystem` to pre-populate files and directories before yielding.
Work in /app. Preserve existing behavior and tests.

Requirements:
- Support UTF-8 text and binary file contents.
- Automatically create nested directories.
- Reject absolute paths and parent-directory traversal with ValueError.
- Reject unsupported content types with TypeError.
- Clean up temporary directories when initialization fails.
- Preserve existing working-directory restoration and cleanup behavior.

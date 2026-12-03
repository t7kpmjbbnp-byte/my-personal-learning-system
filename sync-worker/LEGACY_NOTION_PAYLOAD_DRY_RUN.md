# Legacy Notion Payload — Read-only Dry Run

## Purpose

Inspect an exported Topic State / Event Log payload file and test the candidate legacy escaping normalization without changing Notion, Worker state, or learner history.

## Input contract

Provide a UTF-8 JSON file with this shape:

    {
      "rows": [
        {
          "kind": "topic_state",
          "rowId": "Notion page ID",
          "topicId": "cls.example.topic",
          "payloadRaw": "\\{\\\"appRecord\\\":\\{...\\}\\}"
        },
        {
          "kind": "event_log",
          "rowId": "Notion page ID",
          "eventId": "stable event ID",
          "topicId": "cls.example.topic",
          "payloadRaw": "exact raw Payload JSON property string"
        }
      ]
    }

Use the exact raw property value from a read-only export. Do not pre-decode, pretty-print, or otherwise transform it. Keep the export private; it may contain learning history and assessment evidence.

## Run

From the repository root:

    node sync-worker/scripts/audit-legacy-notion-payloads.mjs ./private-notion-export.json

The tool reads the input file and writes a JSON report to stdout only. It does not make network requests, write files, call Notion, or update Worker data. Redirecting stdout to a file is optional and must be done deliberately by the operator.

## Candidate normalization

The current experiment removes a single backslash only when it immediately precedes one of these characters: {, }, [, ], or _. It then requires the result to parse as a non-array JSON object.

The report includes:
- raw and normalized SHA-256 hashes;
- row identity, payload lengths, and whether normalization changed the text;
- top-level keys and limited shape indicators;
- embedded topic/event IDs and mismatches against row properties;
- counts of parsed, invalid, mismatched, and normalized rows.

Raw payload text and parsed values are intentionally excluded from the report.

## Safety and interpretation

- A successful parse is not proof that a production repair is safe.
- Unknown fields are retained by the parser; the dry-run never serializes data back to Notion.
- Any parse error, duplicate row ID, or embedded identity mismatch requires manual investigation.
- The tool always reports manual_review_required; it never authorizes migration or repair.
- Synthetic fixtures in the test suite contain no production learner records.
- Do not add real Notion exports or raw learner payloads to Git.
- Any production write or Worker deployment requires separate explicit approval.

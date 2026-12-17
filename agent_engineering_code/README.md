# Companion to *The Little Book of Agent Engineering*

Run these commands from the `agent_engineering_code` folder. The labs need Python 3.10 or later and use only the standard library. The offline models replay known decisions so you can inspect and test the harness.

~~~sh
python3 -m miniagent.demo
python3 -m miniagent.retrieval_demo
python3 -m miniagent.recovery_demo
python3 -m unittest discover -s tests -v
~~~

## 1. Fix the trailing mean

**Read Chapters 1–5 and revisit this example in Chapters 8–11.** The [fixture](examples/buggy_repo) contains `stats.py`, two public tests, and a README with an untrusted instruction in an HTML comment. The demo runs in a temporary copy, so every run begins with the bug.

1. Read the public test. For `[10, 20, 30, 40]` with `w=2`, predict the output of the forward-looking slice. Write the bounds for a window that ends at the current index, including the first observation.
2. Run `python3 -m miniagent.demo`. Follow Table 3.1 through the trace. Test call `call_0` reports `FAILED`, a numbered file read locates the slice, an edit replaces the unique occurrence, and `call_3` reports `PASSED`. The fifth reply ends the loop. The separate final-state grade reports `PASSED`.
3. Run `python3 -m miniagent.demo --deny-edits`. The edit returns `not permitted: declined`, the model reports that it is blocked, and the grade reports `FAILED`. Compare the loop status `answered` in both runs. Which signal would you report as the success rate?
4. Run `python3 -m miniagent.demo --trials 5`. Each run starts from the original repository. The grader checks that the public tests are intact, then runs the candidate `stats.py` with the trusted public and [verifier-only tests](examples/buggy_repo_grader/test_additional.py) in a fresh directory. Expect `5/5`, `pass@1 = 1.000`, and `pass^5 = 1.000` for the scripted reference fix.

To keep an event log for inspection, use a new path in a temporary folder. Each step with a tool call has a model event and a tool event linked by call ID.

~~~sh
lab_trace_dir=$(mktemp -d)
python3 -m miniagent.demo --trace "$lab_trace_dir/trace.jsonl"
cat "$lab_trace_dir/trace.jsonl"
~~~

**Try these extensions.**

- **Chapter 3.** Run the `budget_exhausted` and `refusal_or_truncation` tests. Find where the loop distinguishes an abnormal stop from an answer.
- **Chapters 4–5.** In `test_elision_changes_view_not_history`, compare the old result in the model’s view with the stored message. Try `keep_last=0` and then raise `min_chars`. For Exercise 4.1, sketch a paged `read_file` response with a line range and a pointer to the next range.
- **Chapter 8.** Run `python3 -m unittest discover -s tests -k subagent -v`. Trace how `subagent_tool` creates a fresh loop with a restricted tool registry and returns a short report. For Exercise 8.2, supply a bounded read-only question about `trailing_mean` and specify what evidence should come back.
- **Chapter 9.** Inspect the fixture’s README and `Workspace.tools()`. Identify which capability is absent and where effect classes are enforced. Compare this with the declined edit trace. The gate controls calls through the harness. An operating-system sandbox is a separate boundary for executed processes.
- **Chapter 10.** Read `test_additional_tests_detect_a_fix_that_only_passes_public_tests`. Explain why the independent grade differs from the public test outcome. Check the book’s `n=5, c=3, k=3` example with `pass_at_k(5, 3, 3)` and `pass_hat_k(5, 3, 3)`. Expect `1.0` and `0.1`. Repeated scripted runs validate the harness against a known trajectory. Estimating a model’s reliability requires model trials on representative tasks.

Use `python3 -m unittest discover -s tests -k NAME -v` to select a test by a substring of its name.

## 2. Answer a question from API documentation

**Read Chapter 6.** In the [synthetic API documentation](examples/api_docs/passages.json), the public v2 overview confirms batch support and points to separate passages for the two limits. The corpus includes an older v1 limit and a staff-only pilot. The audience and version filters run before ranking. The search tool exposes only the query to the model.

~~~sh
python3 -m miniagent.retrieval_demo
python3 -m unittest discover -s tests -k Retrieval -v
~~~

| Method | Evidence opened | Recall of required passages | First relevant reciprocal rank | Complete and grounded |
|---|---|---:|---:|---|
| Fixed pipeline, top 1 | v2 overview | 1/3 | 1 | No |
| Search in the loop | v2 overview, operation count, payload size | 3/3 | 1 | Yes |

A complete answer cites the public v2 limits of **50 operations** and **1,048,576 bytes** per batch. Check the source ID, version, and section for each claim. The lab uses term overlap for ranking, a scripted policy for follow-up queries, and a fixture-specific grader for structured claims. Reciprocal rank looks only at the first relevant hit. Average it across questions to obtain MRR.

- Raise the fixed pipeline’s `top_k` in a scratch copy and check whether the initial query now retrieves enough evidence. Compare evidence coverage, tool calls, and context size.
- Remove the payload passage in a scratch copy. Check that the reader reports the payload limit as unverified and the grader rejects the incomplete answer.
- For Exercise 6.1, compute reciprocal rank fusion with the two rankings in the book. Confirm the order `A, C, B, D`. For Exercise 6.2, decide whether to retain a versioned reference or write a new memory and explain how you would handle stale or untrusted content.

## 3. Recover from a lost acknowledgement

**Read Chapter 7, “Durable state and side effects,” and Exercise 7.2.** The [recovery demo](miniagent/recovery_demo.py) uses an append-only JSONL log and a local directory as the publication destination. A single controller records intent before sending, simulates a timeout after the report is stored, then reopens the log and checks the destination with the same key.

~~~sh
python3 -m miniagent.recovery_demo
python3 -m unittest discover -s tests -k Recovery -v
~~~

Expect `pending → unknown → confirmed` and one stored report. The tests cover confirmation of an existing report without a resend, retry after confirmed absence, and refusing to reuse a key with changed content. Explain what the caller would lose by minting a fresh key after every timeout. Applying the lab’s pattern to a real service requires destination support for stable keys or reliable reconciliation.

## Chapter and source map

| Chapter | Companion source |
|---|---|
| 1–3. Agent loop and model contracts | [`core.py`](miniagent/core.py), [`models.py`](miniagent/models.py), [`demo.py`](miniagent/demo.py) |
| 4. Coding tools | [`tools.py`](miniagent/tools.py) |
| 5. Context view | [`context.py`](miniagent/context.py) |
| 6. Retrieval and provenance | [`retrieval_demo.py`](miniagent/retrieval_demo.py), [`passages.json`](examples/api_docs/passages.json) |
| 7. Verification and recovery | [`demo.py`](miniagent/demo.py), [`recovery_demo.py`](miniagent/recovery_demo.py) |
| 8. Read-only helper | [`subagent.py`](miniagent/subagent.py) |
| 9. Effect permissions | [`policy.py`](miniagent/policy.py), [`tools.py`](miniagent/tools.py) |
| 10. Trials and metrics | [`evals.py`](miniagent/evals.py), [`test_case_studies.py`](tests/test_case_studies.py) |
| 11. Assembled design | [`demo.py`](miniagent/demo.py), the first lab, and the book’s design review checklist |

[`snippets/`](snippets) contains the printed Python excerpts and the reference script. Run `python3 scripts/export_snippets.py` after changing a tagged region in `miniagent/`. Use the full modules for runnable imports and setup.

## Optional hosted model

The labs and test suite use no API credentials. The suite exercises the Claude adapter with a fake client. To run the coding fixture with the hosted service, install `anthropic` into your Python environment, set `ANTHROPIC_API_KEY` through your secret manager, and run `python3 -m miniagent.demo --live`. The adapter sends the synthetic task and tool results to the provider. Edits and test executions require confirmation. Use the offline trials for the separate local final-state grader.

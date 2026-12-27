# Grounded or not?

ID8NXT Generative AI Engineer take-home. This Python checker compares each claim in a support answer with a short English policy. It reports what the supplied text establishes. It cannot verify whether the policy itself is true.

## Quickstart

Run these commands from the project directory with Python 3.10+ (tested on 3.13.15). No dependencies to install, credentials or model downloads.

| Action | Command |
| --- | --- |
| Check the mixed example | `python cli.py --example mixed` |
| Run all tests | `python -m unittest discover -s tests -v` |
| Start the optional local demo | `python demo.py` |

### Example output

```sh
python cli.py --reference "Refunds take 5 days." --answer "Refunds take 9 days."
```

```json
[
  {
    "claim": "Refunds take 9 days",
    "verdict": "CONTRADICTED",
    "evidence": "Refunds take 5 days",
    "reason": "The policy specifies 5 days, while the claim says 9 days."
  }
]
```

In Python, use the same function as the CLI and demo.

```python
from checker import check_answer

for row in check_answer("Pickup is free.", "Pickup is not free."):
    print(row["claim"], row["verdict"], row["evidence"], row["reason"])
```

An empty answer returns `[]`. With an empty policy, each claim is unsupported. Empty evidence means the checker found no relevant passage.

## Examples and tests

| Command | Synthetic scenario | Expected verdicts in order |
| --- | --- | --- |
| `python cli.py --example supported` | Return window and refund timing, reworded | SUPPORTED × 2 |
| `python cli.py --example unsupported` | Missing tent deposit condition and invented lantern | UNSUPPORTED × 2 |
| `python cli.py --example mixed` | Shipping, receipt requirement, refund timing and store hours | SUPPORTED, UNSUPPORTED, CONTRADICTED, OFF_TOPIC |

The tests load the JSON inputs from `examples/`, assert expected labels and compare actual CLI output with the Python results. Other tests probe scope, entity order, negation, amounts, conflicting evidence, empty inputs and HTML rendering. These are regression tests. They do not estimate accuracy on real customer conversations.

## Local demo and walkthrough

Open [the local checker](http://127.0.0.1:8765/). The server listens only on loopback. Press Ctrl+C in the terminal running it to stop. This is a development demo for short inputs, limited to 4,000 characters per field. The form sends text to the local Python process and renders escaped HTML without client-side scoring.

1. Start with **Mixed**. Each verdict appears once. Read the receipt rule beside “Returns are allowed.” Dropping the receipt condition makes that promise too broad.
2. Change 9 to 5 in the answer and click **Check answer**. The refund claim becomes supported. The supported count rises to two.
3. Change “5 business days” to “5 hours” and check again. The unit changed, so the rule abstains with UNSUPPORTED.

## How it works

1. `split_claims` separates sentences, lines, semicolons and some coordinated clauses. It keeps conditional sentences together to preserve restrictions. The checker skips policy questions ending in a question mark.
2. `normalize` folds case, collapses whitespace, expands selected contractions and handles two explicit paraphrases. In this support context, “products can be returned” assumes the customer is the actor, and “refunds are processed in” maps to “refunds take.”
3. `judge` compares each claim with every policy clause. Shared content words select a related excerpt, with the first winning a tie. Only a complete normalized match can yield **SUPPORTED**. Word order, entities, numbers and qualifiers remain significant.
4. **CONTRADICTED** requires a recognized opposite polarity or a different exact duration or dollar price for the same subject, predicate and unit. The numeric patterns cover “takes” and “costs.” A changed upper bound such as “within 3 days” versus “within 5 days” gets **UNSUPPORTED** because the windows can overlap. If the policy both supports and contradicts a claim, the checker shows both excerpts and returns **UNSUPPORTED**.
5. Other related or ambiguous claims get **UNSUPPORTED**. **OFF_TOPIC** means no shared content words and no recognized support-domain term in a substantive claim. It is a vocabulary heuristic. A related excerpt may explain why support is missing.

## Why rules?

Short, structured policies often turn on a single number or word. Reproducible rules make those decisions easy to inspect, run offline and test. A false approval could promise a customer a benefit they cannot receive. Flagging an uncertain claim for review costs time, but avoids making that promise automatically.

Embeddings can retrieve paraphrases, though opposite claims can be close in vector space. Natural language inference (NLI) models can recognize more entailment and contradiction patterns, but require model weights and evaluation on the target language. An LLM judge can use broader context, with extra inference cost and sensitivity to prompts and model changes. For this small baseline, the trade-off is fewer recognized paraphrases in exchange for traceable decisions.

## Limitations

- The splitter can misread abbreviations, lists, questions, shared subjects or conditions spanning sentences. Use short declarative clauses. A separate exception may be missed even when a sentence matches exactly.
- Unseen synonyms may be flagged as unrelated. Common shared words may make unrelated text look relevant. The checker cannot resolve pronouns, combine multiple passages, convert units or infer complex negation.
- The contradiction rules cover narrow patterns. Conditional conflicts can be missed. The checker evaluates stated claims only. It cannot determine which absent facts a customer needed without a question or required-fact list.

## What I’d change with more time

Add an optional local NLI check for unmatched claims against retrieved passages. Evaluate it on held-out, human-labelled examples, tracking false approvals separately for units and missing conditions before accepting any additional matches.

## Codex disclosure

Codex helped design and implement the checker, CLI, demo, examples, tests and documentation. It ran the tests, verified the browser form and refined duration, negation and question handling after regression tests exposed gaps.

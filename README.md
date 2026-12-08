# MCQ-Practice: Bangladesh Bank AD (ICT) Preliminary

A question bank and ready-made tests for the **Bangladesh Bank Assistant Director (ICT)** preliminary exam, built on the official content split (Notice 95/2026):

| Section | Marks | In this bank |
|---|---|---|
| ICT | 70 | 356 questions in 11 syllabus topics |
| General Knowledge | 10 | 42 questions |
| IQ & Mathematics | 20 | 86 questions |

Every question is worth 1 mark and has 0.25 negative marking. Each one is tagged **basic**, **medium** or **critical**. Critical questions are harder, but each still has a solution you can work out in under a minute.

## What's here

```
bank/        plain-text question bank: the source you edit
tools/build.py   turns bank/ into app tests and checks every question
tests/       generated JSON tests + manifest.json for the MCQExam app
```

`tests/` contains:
- **4 full model tests** (`model-01` to `model-04`) in the real pattern: 70 ICT + 10 GK + 20 IQ/Math, 100 marks, 60 min. No question repeats across them, and each ICT block covers all 11 topics.
- **13 topic tests**: the whole bank, one topic at a time, for drilling.
- **Critical-only Mix**: just the hardest questions, all topics mixed.

## Adding or fixing questions

Edit a file in `bank/`. Each question looks like this:

```
m | Which layer of the OSI model does routing?
- Data Link
+ Network
- Transport
- Session
> Routers forward packets by IP address (Layer 3).
```

- The first character is the level: `b` basic, `m` medium, `c` critical.
- `+` marks the one correct option and `-` marks the others. The app shuffles options, so their order doesn't matter.
- `>` is the explanation shown in review.
- Leave a blank line between questions.

Then run:

```bash
python3 tools/build.py
```

It refuses to build if a question has no answer, two answers, duplicate options or a duplicate question. It raises the version of any test that changed (and `packVersion`), so the app's **Update** button picks up the change.

## Connecting the MCQExam app

In the app's `app.js`, set:

```js
manifestUrl: 'https://raw.githubusercontent.com/Nourin-Nusrat/MCQ-Practice/main/tests/manifest.json',
```

or paste that link in the app under **Update > Change**. No rebuild is needed.

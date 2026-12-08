#!/usr/bin/env python3
"""Build MCQ-Exam test packs from the plain-text question bank.

    python3 tools/build.py

Reads bank/*.txt, checks every question, and writes tests/*.json plus
tests/manifest.json in the format the MCQExam Android app expects.
A test's "version" (and the manifest's packVersion) is raised automatically
whenever its questions change, so the app's Update button picks it up.
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "bank"
OUT = ROOT / "tests"

# Real BB AD (ICT) preliminary: ICT 70, GK 10, IQ & Math 20 = 100 marks, -0.25 per wrong.
MODEL_SPLIT = {"ICT": 70, "GK": 10, "IQ": 20}
MODEL_MINUTES = 60
NEGATIVE = 0.25
SEED = 2026
LEVEL_NAMES = {"b": "basic", "m": "medium", "c": "critical"}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def parse_file(path):
    text = path.read_text(encoding="utf-8")
    topic, section, errors, questions = None, None, [], []
    blocks = re.split(r"\n\s*\n", text.strip())
    for bi, block in enumerate(blocks):
        lines = [l.rstrip() for l in block.splitlines() if l.strip()]
        if lines and lines[0].startswith("# "):
            topic = lines.pop(0)[2:].strip()
        if lines and lines[0].startswith("@section"):
            section = lines.pop(0).split(None, 1)[1].strip()
        if not lines:
            continue
        where = f"{path.name} block {bi + 1}"
        head = lines[0]
        m = re.match(r"^([bmc])\s*\|\s*(.+)$", head)
        if not m:
            errors.append(f"{where}: first line must be 'b|m|c | question'. Got: {head[:60]}")
            continue
        level, qtext = m.group(1), m.group(2).strip()
        opts, answer, explain = [], None, ""
        for l in lines[1:]:
            if l.startswith("+ "):
                if answer is not None:
                    errors.append(f"{where}: more than one correct (+) option")
                answer = len(opts)
                opts.append(l[2:].strip())
            elif l.startswith("- "):
                opts.append(l[2:].strip())
            elif l.startswith("> "):
                explain = (explain + " " + l[2:].strip()).strip()
            else:
                errors.append(f"{where}: unrecognised line: {l[:60]}")
        if answer is None:
            errors.append(f"{where}: no correct (+) option")
        if not 2 <= len(opts) <= 8:
            errors.append(f"{where}: needs 2-8 options, has {len(opts)}")
        if len(set(o.lower() for o in opts)) != len(opts):
            errors.append(f"{where}: duplicate options")
        questions.append({"level": level, "q": qtext, "options": opts,
                          "answer": answer, "explain": explain})
    if not topic or section not in MODEL_SPLIT:
        errors.append(f"{path.name}: needs '# Topic' and '@section ICT|GK|IQ' at the top")
    return topic, section, questions, errors


def load_bank():
    topics, errors, seen = [], [], {}
    for path in sorted(BANK.glob("*.txt")):
        topic, section, qs, errs = parse_file(path)
        errors += errs
        prefix = slug(path.stem.split("-", 1)[-1])
        for i, q in enumerate(qs, 1):
            q["id"] = f"{prefix}-{i:03d}"
            q["topic"] = topic
            key = q["q"].lower()
            if key in seen:
                errors.append(f"{path.name}: duplicate question also in {seen[key]}: {q['q'][:60]}")
            seen[key] = path.name
        topics.append({"file": path.stem, "topic": topic, "section": section, "questions": qs})
    return topics, errors


def to_app(q):
    return {"id": q["id"], "topic": q["topic"], "level": LEVEL_NAMES[q["level"]],
            "q": q["q"], "options": q["options"], "answer": q["answer"], "explain": q["explain"]}


def round_robin(groups, rng):
    """Shuffle each group, then interleave them so every slice mixes all topics."""
    pools = [rng.sample(g, len(g)) for g in groups if g]
    out = []
    while any(pools):
        for p in pools:
            if p:
                out.append(p.pop())
    return out


def build_tests(topics):
    rng = random.Random(SEED)
    tests = []
    # 1. One practice test per topic (the whole bank, topic by topic).
    for t in topics:
        tests.append({"id": "topic-" + slug(t["file"].split("-", 1)[-1]),
                      "title": f"[{t['section']}] {t['topic']} ({len(t['questions'])} Q)",
                      "durationMin": len(t["questions"]), "negativeMark": NEGATIVE,
                      "questions": [to_app(q) for q in t["questions"]]})
    # 2. Full model tests in the real exam's pattern.
    by_section = {s: round_robin([t["questions"] for t in topics if t["section"] == s], rng)
                  for s in MODEL_SPLIT}
    n_models = min(len(by_section[s]) // k for s, k in MODEL_SPLIT.items())
    for i in range(n_models):
        qs = []
        for s, k in MODEL_SPLIT.items():
            qs += by_section[s][i * k:(i + 1) * k]
        tests.append({"id": f"model-{i + 1:02d}",
                      "title": f"AD ICT Model Test {i + 1:02d} (100 marks)",
                      "durationMin": MODEL_MINUTES, "negativeMark": NEGATIVE,
                      "questions": [to_app(q) for q in qs]})
    # 3. Only the hardest questions, all topics mixed.
    crit = [q for t in topics for q in t["questions"] if q["level"] == "c"]
    crit = rng.sample(crit, len(crit))
    tests.append({"id": "critical-mix", "title": f"Critical-only Mix ({len(crit)} Q)",
                  "durationMin": len(crit), "negativeMark": NEGATIVE,
                  "questions": [to_app(q) for q in crit]})
    return tests, n_models


def main():
    topics, errors = load_bank()
    if errors:
        print("Fix these problems in bank/ first:\n  " + "\n  ".join(errors))
        sys.exit(1)
    tests, n_models = build_tests(topics)

    OUT.mkdir(exist_ok=True)
    man_path = OUT / "manifest.json"
    old_man = json.loads(man_path.read_text()) if man_path.exists() else {"packVersion": 0, "tests": []}
    old_versions = {e["id"]: e.get("version", 1) for e in old_man.get("tests", [])}

    entries, changed = [], False
    for t in tests:
        path = OUT / f"{t['id']}.json"
        old = json.loads(path.read_text()) if path.exists() else None
        same = old is not None and old.get("questions") == t["questions"] \
            and old.get("title") == t["title"] and old.get("durationMin") == t["durationMin"]
        version = old_versions.get(t["id"], 1) if same else old_versions.get(t["id"], 0) + 1
        changed |= not same
        pack = {"id": t["id"], "title": t["title"], "version": version,
                "durationMin": t["durationMin"], "negativeMark": t["negativeMark"],
                "questions": t["questions"]}
        path.write_text(json.dumps(pack, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        entries.append({"id": t["id"], "version": version, "file": path.name, "title": t["title"]})

    removed = set(old_versions) - {e["id"] for e in entries}
    for rid in removed:
        (OUT / f"{rid}.json").unlink(missing_ok=True)
    changed |= bool(removed)
    pack_version = old_man.get("packVersion", 0) + (1 if changed else 0)
    man_path.write_text(json.dumps({"packVersion": max(pack_version, 1), "tests": entries},
                                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    total = sum(len(t["questions"]) for t in topics)
    print(f"Question bank: {total} questions in {len(topics)} topics")
    for t in topics:
        lv = {k: sum(q["level"] == k for q in t["questions"]) for k in "bmc"}
        print(f"  [{t['section']:3}] {t['topic']:<45} {len(t['questions']):3}  "
              f"(basic {lv['b']}, medium {lv['m']}, critical {lv['c']})")
    print(f"Built {len(tests)} tests ({n_models} full model tests). packVersion = {max(pack_version, 1)}"
          + ("" if changed else " (no changes)"))


if __name__ == "__main__":
    main()

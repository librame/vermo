# vermo

> **verify + model** — a controlled programming language designed for the loop where a large model writes the code and a deterministic checker decides whether it is acceptable.

`model proposes, checker disposes.`

**Status: pre-implementation.** The language specification, wordlist and measurement groundwork are done; there is no compiler, no parser and no release yet. Nothing here is usable as a programming language today.

---

## Why this exists

Systems languages put memory safety on the developer's discipline (C/C++) or pay for a garbage collector (C#/Java/Go). Neither shape was designed for a world where most code is written by a model that is non-deterministic, has no idea what it produced last turn, and can only be corrected by feedback.

vermo takes a different bet: **the compiler is not a tool the model uses, it is the model's opponent in a closed loop.** Type checking, borrow checking, formatting rules and semantic constraints all run as a deterministic adjudicator; the model generates, the adjudicator rejects with machine-readable diagnostics, the model repairs, and a sandboxed test oracle terminates the loop.

Four principles are non-negotiable, and they define what this project will never become:

1. Adjudication (types, borrows, formatting, semantic legality) is never delegated to a model. Models generate, explain and repair.
2. On-device small models do not execute general-purpose logic. They only interpret the restricted profile (`vrom`).
3. Compile-time memory verification is never claimed to be complete. Everything outside the safe subset is syntactically marked as a primitive region.
4. There is exactly one true name per concept. Expansion to human-readable form is a display concern only.

## Design decisions that measurement forced

This repo documents a number of assumptions that experiments killed. They are recorded because they are the interesting part.

**Tokeniser verification (M01).** Candidate keywords and core operations were scored against three real vocabularies — Qwen2.5-Coder (151,665 entries), DeepSeek-V3 (128,815) and Llama-3 (128,256), with DeepSeek-Coder (100,018) kept as a reference column since it turned out to be a distinct fourth vocabulary. Of 274 graded candidates: 223 are single-token in all three, 25 in two, 26 in fewer.

**The abbreviation hypothesis was wrong (M02).** 140 long-name → short-name pairs were measured. **74 pairs saved nothing at all**, because common English words are already single tokens in every mainstream code vocabulary: `function`, `return`, `string`, `boolean`, `length`, `append`, `contains`, `index`, `iterator` — all one token. Shortening them buys zero.

The only real savings come from **not gluing two words into one identifier**:

```
next    1 token        nxt   2 tokens (n|xt)      <- invented shortening is worse
os      1 token        operating_system 3/4/3
lock    1 token        acquire_lock      3/3/3
into    1 token        to_string         2/2/2
```

So the "abbreviation table" is in fact three things: a controlled vocabulary, a naming discipline, and 51 genuinely useful fold-downs.

**Formatting beats lexicon.** Published measurements put whitespace/indentation removal at ~24.5% input-token reduction with under 4.2% average Pass@1 loss, versus ~15.1% for semantic shorthand which additionally requires pretraining to hold quality. vermo therefore makes layout carry **no** grammar at all, so indentation tokens can go to zero. See references.

**Immutability has no usable keyword.** `mut` is one token; `immut` (im|mut) and `immutable` are not. The language therefore defaults to immutable and requires an explicit `mut`, because the vocabulary offers no clean word for the opposite polarity.

## Core design (summary)

- **Memory**: no GC. Arena allocation with scope-based bulk release, explicit escape (crossing a scope needs an explicit move into a pool). Ownership plus borrow checking rejects dangling references, double free, iterator invalidation and out-of-bounds at compile time; marker traits block data races.
- **Concurrency**: tasks are pinned into fixed slots in an internal slab and handed back as handles, never as futures. Seven composable shapes cover the common cases; dynamic task counts use a handle container plus a remaining-count, so branch counts never become part of the compiled code shape.
- **Shape**: one file is one program. Project configuration lives in a file-header directive block, not in a separate manifest. Extension: `.vmo`.
- **Naming**: all-lowercase; official symbols are bare names; user and third-party symbols require a declared module alias. Reserved identifiers are more than one underscore. The official first-level namespace set is locked at 21 words, all verified single-token across all three vocabularies:

  ```
  core  vec  str  buf  iter  res  task  time  fmt  test
  io    mem  net  os   fs    math rand  log   db   sync  edge
  ```
- **Adjudicator**: `vermo check` emits machine-readable, root-cause-ranked, position-precise diagnostics designed to be fed straight back into a model.
- **On-device profile (`vrom`)**: statically enumerable template + slot + condition programs, interpreted by a small model on MCU-class hardware. Third-party extensions are host-only and never downlink.

## Current state

| Stage | Contents | Status |
| --- | --- | --- |
| M01 | Vocabulary intersection tooling, candidate matrix | done |
| M02 | Controlled wordlist, alias rules, naming discipline | done, awaiting final sign-off |
| M03 | Reversible minimiser (format stripping only) | not started |
| M04 | Decision-gate experiment: controlled vocabulary + stripped format vs free naming + full formatting | not started |
| M05 | Compact grammar card | not started |
| L1+ | Grammar, ownership engine, adjudicator, kernel, `vrom` | specified, not started |

M04 is the gate for the whole project. If the compressed form cannot beat plain C# or Python on a compile-or-test-pass basis, the correct outcome is to abandon the new language and keep only the adjudicator layer — that result would be a finding, not a failure.

## Repository layout

```
docs/specs/m01-token-verify/   vocabulary matrix tooling + results
docs/specs/m02-wordlist/       controlled wordlist v0
docs/notes/                    feature list, naming rationale
```

Bulk tokenizer files under `docs/specs/m01-token-verify/tokenizers/` are git-ignored; they are downloaded artefacts, not sources.

## References

The design decisions above cite published work, all recorded in `docs/`: arXiv 2512.08266 (Token Sugar), arXiv 2601.02563 (code tokenisation across vocabularies), arXiv 2410.03981 (LLM limits on low-resource and DSL languages), arXiv 2503.17181 (model language preference), arXiv 2604.06755 (test-in-the-loop generation, 62–65% energy reduction), arXiv 2604.17659 (semantic density effect), an ACM 2026 formatting-cost study (as relayed by the D language blog), plus Microsoft Learn on .NET file-based apps and vendor/press material on on-device small language models. Secondary-source figures are labelled as such in the specs; they are not treated as load-bearing data.

## License

Dual-licensed under, at your option, **Apache License 2.0** or **MIT** (the Rust arrangement).

- Apache-2.0 is the primary choice because this project will grow a compiler and toolchain, and it carries an explicit patent grant plus patent-retaliation termination that MIT does not.
- The language specification and reference documentation are offered under **CC BY 4.0** so that textbooks, editor plugins and tutorials can reuse them freely without dragging code licensing along.
- **The name `vermo` is not granted by these licenses.** Code reuse is welcome; shipping a different, incompatible implementation under this name is not. See `TRADEMARK.md`.

## Status of this document

Everything above is a design record, not an implementation report. Syntax samples, directive prefixes and the escape-hatch markers are still being settled; when a compiler exists, this section will be replaced by a real quickstart.

---

内容由 AI 生成

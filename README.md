# Design History Preview

Designers can see which revisions could be cleaned up while preserving every pinned version. In the synthetic history, `D3` is pinned and depends on `D2` and `D1`. The report keeps all three. Two revisions in a separate sketch branch are cleanup candidates. The command leaves the input history intact.

[Run and verify the demo](#run-and-verify-the-demo)

## Run and verify the demo

Use CPython 3.12.x and a POSIX shell. The demo and tests were verified with CPython 3.12.3 on Linux. Start in the `design-history-preview` source directory.

```bash
work_dir=$(mktemp -d)
mkdir "$work_dir/install" "$work_dir/run"
python3.12 -m zipapp src -p '/usr/bin/env python3.12' -o "$work_dir/install/design-history-preview"
cp examples/history.json examples/expected.tsv "$work_dir/run/"
(
  set -e
  cd "$work_dir/run"
  cp history.json history.before
  ../install/design-history-preview history.json > preview.tsv
  cat preview.tsv
  diff -u expected.tsv preview.tsv
  ../install/design-history-preview history.json > repeated.tsv
  cmp preview.tsv repeated.tsv
  cmp history.before history.json
)
```

Expect `D3` with reason `pinned`, `D1` and `D2` with reason `dependency of a pinned revision`, and both `Sketch` revisions as `candidate`. The [example input](examples/history.json) represents revisions with an ID, a list of parent IDs, and a Boolean `pinned` flag. The [expected report](examples/expected.tsv) gives the complete output.

Run the full test suite from the source directory:

```bash
python3.12 -m unittest discover -s tests -v
```

## Protect every ancestor of a pinned revision

Keeping only revisions explicitly pinned would lose the base needed to reconstruct `D3`. The [preview](src/__main__.py) validates the whole graph and walks its parent links from each pin before classifying candidates. It visits shared ancestors once and rejects histories with missing parents or cycles. The [CLI tests](tests/test_preview.py) exercise a shared base, an unrelated revision, and invalid graphs with no candidate output.

"""Preview design revisions that can be removed while preserving pinned versions."""

import argparse
from graphlib import CycleError, TopologicalSorter
import json
from pathlib import Path
import re


IDENTIFIER = re.compile(r"[A-Za-z0-9._-]{1,80}")


def valid_id(value):
    """Recognize a revision identifier suitable for both JSON and the text report."""
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def load_history(path):
    """Load and validate a complete revision graph before any report rows are emitted."""
    values = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(values, list):
        raise ValueError("history must be a JSON list")
    graph = {}
    pinned = set()
    for value in values:
        if not isinstance(value, dict) or set(value) != {"id", "parents", "pinned"}:
            raise ValueError("every revision requires id, parents and pinned")
        revision, parents, keep = value["id"], value["parents"], value["pinned"]
        if not valid_id(revision) or revision in graph:
            raise ValueError(f"invalid or repeated revision ID: {revision!r}")
        if (type(keep) is not bool or not isinstance(parents, list)
                or not all(valid_id(item) for item in parents) or len(set(parents)) != len(parents)):
            raise ValueError(f"invalid parents or pinned flag for {revision}")
        graph[revision] = parents
        if keep:
            pinned.add(revision)

    for revision, parents in graph.items():
        for parent in parents:
            if parent not in graph:
                raise ValueError(f"{revision} has unknown parent {parent}")
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as error:
        raise ValueError("history contains a dependency cycle") from error
    return graph, pinned


def required_revisions(graph, pinned):
    """Find every revision needed by at least one pinned version without recursion."""
    visited = set(pinned)
    pending = list(pinned)
    while pending:
        for parent in graph[pending.pop()]:
            if parent not in visited:
                visited.add(parent)
                pending.append(parent)
    return visited


def report_rows(graph, pinned):
    """List pinned, required and cleanup-candidate revisions in stable order."""
    required = required_revisions(graph, pinned)
    for revision in sorted(graph):
        if revision in pinned:
            yield revision, "keep", "pinned"
        elif revision in required:
            yield revision, "keep", "dependency of a pinned revision"
        else:
            yield revision, "candidate", "no pinned revision depends on it"


def main():
    """Print a read-only cleanup preview for the supplied history file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path, help="JSON history file")
    args = parser.parse_args()
    try:
        graph, pinned = load_history(args.history)
    except (OSError, ValueError) as error:
        parser.exit(1, f"design-history-preview: {error}\n")
    print("revision\taction\treason")
    for row in report_rows(graph, pinned):
        print(*row, sep="\t")


if __name__ == "__main__":
    main()

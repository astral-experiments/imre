"""Count major ty findings in a stream of GitLab diagnostics."""

import json
import sys


with open(sys.argv[1], encoding="utf-8") as stream:
    print(
        sum(
            1
            for row in (json.loads(line) for line in stream)
            if row["severity"] == "major"
        )
    )

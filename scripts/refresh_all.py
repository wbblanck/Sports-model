"""One manual "Refresh all" pass (docs/refresh_all.md); started by .github/workflows/refresh-all.yml.

  python scripts/refresh_all.py main [--plan] [--force] [--recap]    stage 1: lines, picks, grading, Pinnacle, outliers,
                                                                     weather trackers, dashboard file
  python scripts/refresh_all.py engine [--plan] [--force] [--hours 6]  stage 2: injuries, Novig books, DraftKings again, engine preview
  python scripts/refresh_all.py agreement [--plan] [--force]         stage 3: Agreement ledger (after stages 1 and 2)
"""
import sys

from nflbet.execution.refresh import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

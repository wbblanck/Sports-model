"""The public dashboard (GitHub Pages). Presentation only: it reads what the trackers saved and changes no record, rule or grade.

page.py assembles the document, tabs.py builds one pane per tracker, parts.py holds the shared pieces (evidence row, probability strip, pick row,
pick details, price ladder, ranges). assets/ holds the stylesheet, the script and the embedded fonts. Everything is inlined at build time, so
the page makes no network call. docs/dashboard_redesign_inventory.md maps every element of the old page to its place here.
"""

"""Build the GitHub Pages dashboard with live venue prices (display only), and the previous one as classic.html: python scripts/pages_build.py site/"""
import sys
from pathlib import Path

from nflbet.site import page

if __name__ == "__main__":
    page.build_site(Path(sys.argv[1] if len(sys.argv) > 1 else "site"), fetch="--no-fetch" not in sys.argv)

"""Dev script: import the Player's Chess.com games into data/games/<id>/game.pgn.

Usage: uv run python -m scripts.import_games [ARCHIVE_DIR]   (default: data/<player>)

ARCHIVE_DIR holds Chess.com monthly archives (`{"games": [...]}` or a plain list). Only standard
chess at 10 and 15 minutes is imported; a game folder that exists is left alone.
"""

import json
import re
import sys
from pathlib import Path

from hindsight.explain.config import DEFAULT_PATH, Config

TIME_CONTROLS = {"600", "600+5", "900+10"}
GAMES = Path("data/games")
LINK = re.compile(r'^\[Link "[^"]*"\]$', re.MULTILINE)


def with_link(pgn: str, url: str) -> str:
    """The PGN with its Link header set to the archive's game URL."""
    # Newer Chess.com exports put a UUID in Link; the folder and the page use the URL's number.
    link = f'[Link "{url}"]'
    if LINK.search(pgn):
        return LINK.sub(lambda _: link, pgn, count=1)
    return pgn.replace("\n\n", f"\n{link}\n\n", 1)


def main(archives: Path | None) -> int:
    config = Config.load(None, DEFAULT_PATH)
    if config.player is None:
        print(f"no player: set it in {DEFAULT_PATH}")
        return 2
    archives = archives or Path("data") / config.player
    files = sorted(archives.glob("*.json"))
    if not files:
        print(f"no archives in {archives}")
        return 2

    added = kept = fixed = skipped = 0
    for file in files:
        data = json.loads(file.read_text(encoding="utf-8"))
        for game in data["games"] if isinstance(data, dict) else data:
            if (
                game.get("rules") != "chess"
                or game.get("time_control") not in TIME_CONTROLS
            ):
                skipped += 1
                continue
            pgn = GAMES / game["url"].rstrip("/").rsplit("/", 1)[-1] / "game.pgn"
            if pgn.exists():
                text = pgn.read_text(encoding="utf-8")
                if (repaired := with_link(text, game["url"])) != text:
                    pgn.write_text(repaired, encoding="utf-8")
                    fixed += 1
                else:
                    kept += 1
                continue
            pgn.parent.mkdir(parents=True, exist_ok=True)
            pgn.write_text(with_link(game["pgn"], game["url"]) + "\n", encoding="utf-8")
            added += 1
    print(
        f"added {added}, fixed Link {fixed}, already there {kept},"
        f" skipped {skipped} (other time controls)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))

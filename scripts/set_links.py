import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ev_gap.export import replace_block


def tableau_embed_url(url: str) -> str:
    match = re.search(r"public\.tableau\.com/(?:app/profile/[^/]+/viz|views|shared)/([\w%-]+)/([\w%-]+)", url)
    if not match:
        raise ValueError(
            "That link does not look like a Tableau Public dashboard. Expected "
            "https://public.tableau.com/app/profile/<you>/viz/<workbook>/<dashboard>"
        )
    return f"https://public.tableau.com/views/{match.group(1)}/{match.group(2)}"


def edit(path: Path, change) -> None:
    path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Updated {path.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--github-user")
    parser.add_argument("--repo", default="ev-charging-gap-finder")
    parser.add_argument("--name", help="your name, for the license")
    parser.add_argument("--tableau-url")
    args = parser.parse_args()
    if not (args.github_user or args.name or args.tableau_url):
        parser.error("give at least one of --github-user, --name or --tableau-url")

    if args.github_user:
        base = f"https://github.com/{args.github_user}/{args.repo}/actions/workflows/ci.yml"
        edit(
            ROOT / "README.md",
            lambda t: replace_block(t, "badge", f"[![CI]({base}/badge.svg)]({base})"),
        )
    if args.name:
        edit(
            ROOT / "LICENSE",
            lambda t: re.sub(r"(Copyright \(c\) \d{4}) .*", lambda m: f"{m[1]} {args.name}", t),
        )
    if args.tableau_url:
        try:
            embed = tableau_embed_url(args.tableau_url)
        except ValueError as error:
            sys.exit(str(error))
        page = args.tableau_url.split("?")[0]
        lines = [f"**[Open the interactive dashboard on Tableau Public]({page})**"]
        if (ROOT / "assets" / "dashboard.png").exists():
            lines += ["", f"[![Dashboard screenshot](assets/dashboard.png)]({page})"]
        else:
            print("Note: assets/dashboard.png not found. Add the screenshot, then run this again.")
        edit(ROOT / "README.md", lambda t: replace_block(t, "dashboard", "\n".join(lines)))
        viz = f'<tableau-viz src="{embed}" width="100%" height="850" toolbar="bottom"></tableau-viz>'
        edit(ROOT / "docs" / "index.html", lambda t: replace_block(t, "viz", viz))


if __name__ == "__main__":
    main()

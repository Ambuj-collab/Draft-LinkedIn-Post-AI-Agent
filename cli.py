"""CLI: python cli.py draft "topic" | auth | publish drafts/<file>.md"""
import argparse
import re
from datetime import datetime
from pathlib import Path

DRAFTS = Path(__file__).parent / "drafts"


def cmd_draft(a):
    from agent import draft_post
    print(f"Researching and drafting: {a.topic} ...\n")
    d = draft_post(a.topic, a.tone, a.audience, a.notes)
    DRAFTS.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", a.topic.lower()).strip("-")[:40]
    path = DRAFTS / f"{datetime.now():%Y%m%d-%H%M}-{slug}.md"
    path.write_text(d["post"] + "\n\n---SOURCES---\n" + "\n".join(d["sources"]) + "\n")
    print(d["post"], "\n\nSources:", *d["sources"], sep="\n")
    print(f"\nSaved: {path}\nEdit it freely, then: python cli.py publish {path}")


def cmd_publish(a):
    from linkedin import publish
    text = Path(a.file).read_text().split("---SOURCES---")[0].strip()
    print(text, f"\n\n({len(text)} chars)")
    if input("\nPublish this to LinkedIn publicly? [y/N] ").strip().lower() != "y":
        return print("Cancelled.")
    print("Published:", publish(text))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(required=True)
    d = sub.add_parser("draft")
    d.add_argument("topic")
    d.add_argument("--tone", default="practical and conversational")
    d.add_argument("--audience", default="professionals on LinkedIn interested in this topic")
    d.add_argument("--notes", default="", help="your own angle/experience to weave in")
    d.set_defaults(fn=cmd_draft)
    sub.add_parser("auth").set_defaults(fn=lambda a: __import__("linkedin").authenticate())
    pu = sub.add_parser("publish")
    pu.add_argument("file")
    pu.set_defaults(fn=cmd_publish)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()

import argparse
import base64

from validate import RAW, ROOT, compact, load_profiles, sections


def render(profiles):
    outputs = {}
    for filename in ("one-time.md", "autoupdate.md"):
        path = ROOT / "routing" / filename
        source, matches = sections(path)
        for (name, profile), match in reversed(list(zip(profiles.items(), matches))):
            if filename == "one-time.md":
                link = "incy://routing/onadd/" + base64.b64encode(compact(profile)).decode("ascii")
            else:
                link = f"incy://autorouting/onadd/{RAW}{name}.json"
            source = (source[:match.start(1)] + profile["Name"] + source[match.end(1):match.start(2)]
                      + link + source[match.end(2):])
        if path.read_text(encoding="utf-8") != source:
            outputs[path] = source
    return outputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="report stale links without writing files")
    args = parser.parse_args()
    changes = render(load_profiles())
    if args.check and changes:
        raise SystemExit("Outdated links: " + ", ".join(path.name for path in changes))
    for path, content in changes.items():
        path.write_bytes(content.encode("utf-8"))
    print("Links updated" if changes else "Links OK")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as error:
        raise SystemExit(str(error))

"""AniCal's picker for ani-cli (set as ANI_CLI_MENU).

ani-cli runs it as `anical-pick PROMPT` (found on PATH) with choices on stdin, one per line,
as "N Title", and reads the chosen line from stdout (an empty answer cancels).

- ANICAL_PICK_TITLES is a JSON list of names, strongest first. The first name
  that matches any choice decides: one match is printed; two or more mean the
  name is ambiguous, so the user is asked rather than trusting a weaker name.
  Matching ignores case and punctuation, since sources mix ' and ’.
- Otherwise the choices are written to $ANICAL_PICK_DIR/choices.json and the
  picker waits for AniCal to write answer.json ({"index": "N"} or {"index": null}).
- ani-cli's post-playback menu (only reached with non-mpv players) is answered
  with "quit" so the process ends.

Standalone on purpose: runs as `python3 -I` with no AniCal imports.
"""

import json
import os
import sys
import time
import unicodedata

WAIT_S = 300
POLL_S = 0.2


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def wanted_titles():
    try:
        titles = json.loads(os.environ.get("ANICAL_PICK_TITLES") or "[]")
    except ValueError:
        return []
    return [t for t in titles if isinstance(t, str)] if isinstance(titles, list) else []


def match(choices, titles):
    """The one choice the strongest matching name points to, or None."""
    for title in titles:
        wanted = normalize(title)
        if not wanted:
            continue
        matches = [c for c in choices if normalize(c["title"]) == wanted]
        if matches:
            return matches[0] if len(matches) == 1 else None
    return None


def write_atomic(path, data):
    partial = path + ".part"
    with open(partial, "w", encoding="utf-8") as file:
        json.dump(data, file)
    os.replace(partial, path)


def main():
    # ani-cli talks UTF-8 with "\n" endings; a Windows console program would
    # otherwise read the locale code page and answer with "\r\n".
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    prompt = sys.argv[-1] if len(sys.argv) > 1 else ""
    lines = [line.rstrip("\n") for line in sys.stdin if line.strip()]
    if prompt.startswith("Playing episode"):
        print("quit")
        return 0
    choices = []
    for line in lines:
        index, _, title = line.partition(" ")
        choices.append({"index": index, "title": title.strip(), "line": line})

    chosen = match(choices, wanted_titles())
    if chosen is not None:
        print(chosen["line"])
        return 0

    directory = os.environ.get("ANICAL_PICK_DIR")
    if not directory or not choices:
        return 1
    answer_path = os.path.join(directory, "answer.json")
    write_atomic(
        os.path.join(directory, "choices.json"),
        {"prompt": prompt, "choices": [{"index": c["index"], "title": c["title"]} for c in choices]},
    )
    deadline = time.monotonic() + WAIT_S
    while time.monotonic() < deadline:
        if os.path.exists(answer_path):
            with open(answer_path, encoding="utf-8") as file:
                index = json.load(file).get("index")
            chosen = next((c for c in choices if c["index"] == index), None)
            if chosen is None:
                return 1
            print(chosen["line"])
            return 0
        time.sleep(POLL_S)
    return 1


if __name__ == "__main__":
    sys.exit(main())

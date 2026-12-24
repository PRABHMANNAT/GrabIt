"""Run the Windows folder dialog on its own UI thread, outside the API worker."""

import sys
from pathlib import Path
from tkinter import Tk, filedialog


def choose(initial: Path):
    root = Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
        start = next(
            (p for p in (initial, *initial.parents) if p.is_dir()), Path.home()
        )
        return filedialog.askdirectory(
            parent=root,
            title="Choose download location",
            initialdir=str(start),
            mustexist=True,
        )
    finally:
        root.destroy()


if __name__ == "__main__":
    selected = choose(Path(sys.argv[1]))
    if selected:
        sys.stdout.buffer.write(str(Path(selected)).encode("utf-8"))

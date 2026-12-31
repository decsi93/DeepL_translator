"""Create the folders that the translator needs. Run this once."""

from pathlib import Path
from subprocess import CalledProcessError, TimeoutExpired, run

DIRECTORIES = ["Raw", "Done", ".In_progress"]
ATTRIB = r"C:\Windows\System32\attrib.exe"
TIMEOUT = 30  # seconds


def check_prep(name: str) -> None:
    """Create the folder if it isn't there. Hide it if its name starts with a dot."""
    folder = Path(name)
    if not folder.exists():
        folder.mkdir()
        if name.startswith("."):
            set_hidden_attribute(folder)


def set_hidden_attribute(folder: Path) -> None:
    """Hide the folder in Windows. Say so if that fails: the translator works without it."""
    try:
        run([ATTRIB, "+h", str(folder)], check=True, capture_output=True, text=True, timeout=TIMEOUT)

    except CalledProcessError as e:
        print(f"Error occurred: {e}")
        print("Output:", e.stdout)
        print("Error:", e.stderr)

    except (OSError, TimeoutExpired) as e:
        print(f"Error occurred: {e}")


if __name__ == "__main__":
    for directory in DIRECTORIES:
        check_prep(directory)


""""
SW: 2.0.32
IP: 172.28.21.119
"""

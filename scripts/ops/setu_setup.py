"""Interactive local handoff for one Setu sandbox product. No credential verification or FIU traffic."""
from __future__ import annotations

import shutil
import subprocess
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIELDS = {
    "SETU_CLIENT_ID": "Client ID",
    "SETU_CLIENT_SECRET": "Client secret",
    "SETU_PRODUCT_INSTANCE_ID": "Product instance ID",
}
BASE = "https://fiu-sandbox.setu.co/v2/"


def save(root: Path, values: dict[str, str]) -> None:
    path = root / ".env"
    git = shutil.which("git")
    if not git or path.is_symlink() or not path.is_file() or subprocess.run(  # noqa: S603
        [git, "check-ignore", "-q", "--", ".env"], cwd=root, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    ).returncode:
        raise ValueError("An existing Git-ignored .env file is required.")
    if values.keys() != FIELDS.keys() or any(
        not value or len(value) > 4096 or not value.isascii() or not value.isprintable()
        or any(char.isspace() for char in value) or value.startswith(("'", '"')) for value in values.values()
    ):
        raise ValueError("Enter all three unquoted sandbox values without spaces or line breaks.")
    if len(set(values.values())) != 3:
        raise ValueError("The three values must be different. Check the fields.")
    settings = {**values, "SETU_BASE_URL": BASE}
    # Append to the existing file to retain its permissions and avoid temporary copies of other secrets.
    with path.open("a+b") as stream:
        stream.seek(0)
        raw = stream.read()
        names = {line.partition("=")[0].strip().removeprefix("export ").strip()
                 for line in raw.decode("utf-8-sig").splitlines() if "=" in line}
        if names.intersection(settings):
            raise ValueError("Setu configuration already exists. No settings were overwritten.")
        newline = "\r\n" if b"\r\n" in raw else "\n"
        block = ["", "# Setu FIU sandbox only", *(f"{key}={value}" for key, value in settings.items()), ""]
        stream.write(newline.join(block).encode("utf-8"))


def main() -> None:
    import tkinter as tk
    from tkinter import messagebox, ttk

    window = tk.Tk()
    window.title("Nirantar | Setu sandbox setup")
    box = ttk.Frame(window, padding=24)
    box.pack(fill="both", expand=True)
    ttk.Label(box, text="Connect your Setu sandbox", font=("Segoe UI", 16, "bold")).pack(anchor="w")
    ttk.Label(box, text="1. Register or sign in on Setu Bridge. Verify your email there.").pack(anchor="w", pady=8)
    ttk.Button(box, text="Open Setu Bridge in your browser",
               command=lambda: webbrowser.open("https://bridge.setu.co/v2")).pack(anchor="w")
    ttk.Label(box, text="2. Choose Account Aggregator → FIU → Test your product.\n"
              "Paste only sandbox API credentials below. Never enter a password or OTP.").pack(anchor="w", pady=12)
    entries = {}
    for name, label in FIELDS.items():
        ttk.Label(box, text=label).pack(anchor="w")
        entry = ttk.Entry(box, width=60, show="*", exportselection=False)
        entry.pack(fill="x", pady=(2, 10))
        entries[name] = entry
    ttk.Label(box, text="Saved locally as plain text in .env. No API calls or live traffic.").pack(anchor="w")
    confirmed = tk.BooleanVar()
    ttk.Checkbutton(box, text="These are sandbox test credentials.", variable=confirmed).pack(anchor="w", pady=8)

    def submit() -> None:
        if not confirmed.get():
            messagebox.showwarning("Sandbox only", "Confirm these are test credentials first.")
            return
        try:
            save(ROOT, {name: field.get() for name, field in entries.items()})
        except (OSError, UnicodeError):
            messagebox.showerror("Cannot save", "Check project file permissions and UTF-8 encoding.")
            return
        except ValueError as exc:
            messagebox.showerror("Check setup", str(exc))
            return
        for field in entries.values():
            field.delete(0, "end")
        messagebox.showinfo("Saved locally", "Sandbox settings saved to .env. Provider verification remains pending.")
        window.destroy()

    ttk.Button(box, text="Save sandbox keys to .env", command=submit).pack(fill="x", pady=6)
    window.mainloop()


if __name__ == "__main__":
    main()

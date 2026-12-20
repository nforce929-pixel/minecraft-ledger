"""
Minecraft Item Ledger
A small desktop program for keeping track of the items you own.

Needs only Python 3.8+ (tkinter ships with the standard installer).
Your list is saved automatically in "minecraft_items.json", which lives in the
same folder as this program, so you can carry both together on a USB stick.
"""

import json
import os
import sys
import uuid
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog


def app_dir():
    # Works both as a plain script and when packaged into an .exe / app.
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DATA_FILE = os.path.join(app_dir(), "minecraft_items.json")
ALL = "All locations"
NONE = "No location"

COMMON_ITEMS = [
    "Oak Log", "Cobblestone", "Stone", "Dirt", "Sand", "Gravel", "Glass",
    "Coal", "Copper Ingot", "Iron Ingot", "Gold Ingot", "Diamond", "Emerald",
    "Netherite Ingot", "Redstone Dust", "Lapis Lazuli", "Obsidian",
    "Ender Pearl", "Blaze Rod", "Gunpowder", "Arrow", "Bone", "String",
    "Bread", "Cooked Beef", "Golden Apple", "Enchanted Golden Apple",
    "Elytra", "Firework Rocket", "Shulker Box", "Totem of Undying",
]


def stack_text(qty):
    if qty < 64:
        return ""
    stacks, rest = divmod(qty, 64)
    text = f"{stacks} stack{'s' if stacks != 1 else ''}"
    return f"{text} + {rest}" if rest else text


def clamp(value):
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


class Ledger:
    """The data and the saving, kept apart from the window."""

    def __init__(self, path):
        self.path = path
        self.items = []
        self.load_warning = None
        self.load()

    def load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                self.items = self.clean(json.load(f))
        except (OSError, ValueError):
            backup = self.path + ".broken"
            try:
                os.replace(self.path, backup)
                self.load_warning = (
                    "The save file could not be read, so it was set aside as:\n"
                    f"{backup}\n\nStarting with an empty list."
                )
            except OSError:
                self.load_warning = "The save file could not be read. Starting with an empty list."
            self.items = []

    @staticmethod
    def clean(data):
        if not isinstance(data, list):
            raise ValueError("not a list")
        out = []
        for entry in data:
            if isinstance(entry, dict) and str(entry.get("name", "")).strip():
                out.append({
                    "id": uuid.uuid4().hex[:10],
                    "name": str(entry["name"]).strip(),
                    "qty": clamp(entry.get("qty", 0)),
                    "loc": str(entry.get("loc", "") or "").strip(),
                })
        return out

    def save(self):
        # Write to a temp file first so a crash can never leave half a save.
        tmp = self.path + ".tmp"
        payload = [{"name": i["name"], "qty": i["qty"], "loc": i["loc"]} for i in self.items]
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    def find(self, item_id):
        return next((i for i in self.items if i["id"] == item_id), None)

    def add(self, name, qty, loc):
        for i in self.items:
            if i["name"].lower() == name.lower() and i["loc"].lower() == loc.lower():
                i["qty"] += qty
                return i
        item = {"id": uuid.uuid4().hex[:10], "name": name, "qty": qty, "loc": loc}
        self.items.append(item)
        return item

    def remove(self, item_id):
        self.items = [i for i in self.items if i["id"] != item_id]

    def locations(self):
        return sorted({i["loc"] for i in self.items if i["loc"]}, key=str.lower)


class App:
    def __init__(self, root):
        self.root = root
        self.ledger = Ledger(DATA_FILE)
        root.title("Minecraft Item Ledger")
        root.geometry("820x560")
        root.minsize(640, 420)

        style = ttk.Style()
        style.configure("Treeview", rowheight=26, font=("TkDefaultFont", 11))
        style.configure("Treeview.Heading", font=("TkDefaultFont", 10, "bold"))

        self.build_add_row()
        self.build_tools_row()
        self.build_table()
        self.build_buttons()

        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, anchor="w").pack(fill="x", padx=12, pady=(0, 8))

        self.refresh_locations()
        self.render()
        if self.ledger.load_warning:
            messagebox.showwarning("Save file problem", self.ledger.load_warning)

    # ---------- layout ----------
    def build_add_row(self):
        frame = ttk.LabelFrame(self.root, text="Add item")
        frame.pack(fill="x", padx=12, pady=(12, 6))
        for col, weight in ((0, 3), (1, 1), (2, 2)):
            frame.columnconfigure(col, weight=weight)

        ttk.Label(frame, text="Item name").grid(row=0, column=0, sticky="w", padx=8, pady=(6, 0))
        ttk.Label(frame, text="Quantity").grid(row=0, column=1, sticky="w", padx=8, pady=(6, 0))
        ttk.Label(frame, text="Stored in").grid(row=0, column=2, sticky="w", padx=8, pady=(6, 0))

        self.name_var = tk.StringVar()
        self.qty_var = tk.StringVar(value="1")
        self.loc_var = tk.StringVar()
        self.name_box = ttk.Combobox(frame, textvariable=self.name_var, values=COMMON_ITEMS)
        self.name_box.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 8))
        ttk.Spinbox(frame, from_=0, to=1000000, textvariable=self.qty_var, width=8).grid(
            row=1, column=1, sticky="ew", padx=8, pady=(0, 8))
        self.loc_box = ttk.Combobox(frame, textvariable=self.loc_var)
        self.loc_box.grid(row=1, column=2, sticky="ew", padx=8, pady=(0, 8))
        ttk.Button(frame, text="Add item", command=self.add_item).grid(row=1, column=3, padx=8, pady=(0, 8))

        for widget in (self.name_box, self.loc_box):
            widget.bind("<Return>", lambda e: self.add_item())

    def build_tools_row(self):
        frame = ttk.Frame(self.root)
        frame.pack(fill="x", padx=12, pady=6)
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, text="Search").grid(row=0, column=0, padx=(0, 6))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.render())
        ttk.Entry(frame, textvariable=self.search_var).grid(row=0, column=1, sticky="ew")
        self.filter_var = tk.StringVar(value=ALL)
        self.filter_box = ttk.Combobox(frame, textvariable=self.filter_var, state="readonly", width=22)
        self.filter_box.grid(row=0, column=2, padx=8)
        self.filter_box.bind("<<ComboboxSelected>>", lambda e: self.render())
        ttk.Button(frame, text="Export backup", command=self.export_backup).grid(row=0, column=3, padx=(0, 4))
        ttk.Button(frame, text="Import backup", command=self.import_backup).grid(row=0, column=4)

    def build_table(self):
        frame = ttk.Frame(self.root)
        frame.pack(fill="both", expand=True, padx=12)
        cols = ("name", "qty", "stacks", "loc")
        self.tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="extended")
        for col, text, width, anchor in (
            ("name", "Item", 260, "w"), ("qty", "Quantity", 90, "e"),
            ("stacks", "Stacks", 120, "w"), ("loc", "Stored in", 200, "w"),
        ):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor=anchor)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.set_quantity())
        self.tree.bind("<Delete>", lambda e: self.remove_selected())
        self.tree.bind("<plus>", lambda e: self.adjust(1))
        self.tree.bind("<minus>", lambda e: self.adjust(-1))

    def build_buttons(self):
        frame = ttk.Frame(self.root)
        frame.pack(fill="x", padx=12, pady=8)
        for text, delta in (("-64", -64), ("-1", -1), ("+1", 1), ("+64", 64)):
            ttk.Button(frame, text=text, width=6, command=lambda d=delta: self.adjust(d)).pack(side="left", padx=(0, 4))
        ttk.Button(frame, text="Set quantity...", command=self.set_quantity).pack(side="left", padx=(12, 4))
        ttk.Button(frame, text="Remove selected", command=self.remove_selected).pack(side="right")

    # ---------- behaviour ----------
    def commit(self):
        try:
            self.ledger.save()
        except OSError as err:
            messagebox.showerror(
                "Could not save",
                f"Your change is on screen but could not be written to:\n{DATA_FILE}\n\n{err}")

    def refresh_locations(self):
        locs = self.ledger.locations()
        self.loc_box["values"] = locs
        current = self.filter_var.get()
        self.filter_box["values"] = [ALL, NONE] + locs
        if current not in [ALL, NONE] + locs:
            self.filter_var.set(ALL)

    def selected_ids(self):
        return list(self.tree.selection())

    def render(self, keep=None):
        keep = set(keep if keep is not None else self.selected_ids())
        query = self.search_var.get().strip().lower()
        flt = self.filter_var.get()
        shown = []
        for item in self.ledger.items:
            if query and query not in item["name"].lower():
                continue
            if flt == NONE and item["loc"]:
                continue
            if flt not in (ALL, NONE) and item["loc"] != flt:
                continue
            shown.append(item)
        shown.sort(key=lambda i: i["name"].lower())

        self.tree.delete(*self.tree.get_children())
        for item in shown:
            self.tree.insert("", "end", iid=item["id"], values=(
                item["name"], f"{item['qty']:,}", stack_text(item["qty"]), item["loc"] or NONE))
        still = [i for i in keep if self.tree.exists(i)]
        if still:
            self.tree.selection_set(still)

        total = sum(i["qty"] for i in shown)
        if self.ledger.items:
            self.status.set(f"{len(shown)} of {len(self.ledger.items)} items shown, {total:,} total count. "
                            f"Saved in {DATA_FILE}")
        else:
            self.status.set(f"Your ledger is empty. Add your first item above. Saves to {DATA_FILE}")

    def add_item(self):
        name = self.name_var.get().strip()
        if not name:
            self.name_box.focus_set()
            return
        try:
            qty = int(self.qty_var.get())
            if qty < 0:
                raise ValueError
        except ValueError:
            messagebox.showinfo("Quantity", "Enter a whole number of 0 or more for the quantity.")
            return
        item = self.ledger.add(name, qty, self.loc_var.get().strip())
        self.commit()
        self.name_var.set("")
        self.qty_var.set("1")
        self.refresh_locations()
        self.render(keep=[item["id"]])
        self.name_box.focus_set()

    def adjust(self, delta):
        ids = self.selected_ids()
        if not ids:
            self.status.set("Select an item first, then use the +/- buttons.")
            return
        for item_id in ids:
            item = self.ledger.find(item_id)
            if item:
                item["qty"] = max(0, item["qty"] + delta)
        self.commit()
        self.render(keep=ids)

    def set_quantity(self):
        ids = self.selected_ids()
        if len(ids) != 1:
            self.status.set("Select one item to set its quantity.")
            return
        item = self.ledger.find(ids[0])
        value = simpledialog.askinteger(
            "Set quantity", f"New quantity for {item['name']}:",
            initialvalue=item["qty"], minvalue=0, maxvalue=10_000_000, parent=self.root)
        if value is not None:
            item["qty"] = value
            self.commit()
            self.render(keep=ids)

    def remove_selected(self):
        ids = self.selected_ids()
        if not ids:
            return
        names = ", ".join(self.ledger.find(i)["name"] for i in ids[:3])
        if len(ids) > 3:
            names += f" and {len(ids) - 3} more"
        if messagebox.askyesno("Remove items", f"Remove {names} from your ledger?"):
            for item_id in ids:
                self.ledger.remove(item_id)
            self.commit()
            self.refresh_locations()
            self.render(keep=[])

    def export_backup(self):
        path = filedialog.asksaveasfilename(
            title="Export backup", defaultextension=".json", initialfile="minecraft_items_backup.json",
            filetypes=[("JSON file", "*.json")])
        if not path:
            return
        try:
            payload = [{"name": i["name"], "qty": i["qty"], "loc": i["loc"]} for i in self.ledger.items]
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
            self.status.set(f"Backup written to {path}")
        except OSError as err:
            messagebox.showerror("Export failed", str(err))

    def import_backup(self):
        path = filedialog.askopenfilename(title="Import backup", filetypes=[("JSON file", "*.json")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                new_items = Ledger.clean(json.load(f))
        except (OSError, ValueError):
            messagebox.showerror("Import failed", "That file is not a valid ledger backup.")
            return
        if not messagebox.askyesno(
                "Import backup",
                f"Replace your current list ({len(self.ledger.items)} items) "
                f"with the {len(new_items)} items in this backup?"):
            return
        self.ledger.items = new_items
        self.commit()
        self.refresh_locations()
        self.render(keep=[])


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()

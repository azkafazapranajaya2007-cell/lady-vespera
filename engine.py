import json
import os
import re
import select
import shutil
import sys
import textwrap
import time
from datetime import datetime
from pathlib import Path

try:
    import termios
    import tty
    HAS_TTY = sys.stdin.isatty() and sys.stdout.isatty()
except ImportError:
    HAS_TTY = False

STORY_PATH = Path("story/story.json")
SAVES_DIR = Path("saves")
PROGRESS_PATH = Path("progress.json")
LOG_EXPORT = Path("log_cerita.txt")
FAST_MODE = "--fast" in sys.argv
MAX_SLOTS = 3

# ANSI warna elegan
RESET = "\033[0m"
DIM = "\033[2m"
BOLD = "\033[1m"
CRIMSON = "\033[38;5;167m"
AMBER = "\033[38;5;180m"
CYAN = "\033[38;5;109m"
SAGE = "\033[38;5;108m"

def get_width():
    cols = shutil.get_terminal_size((100, 28)).columns
    return max(56, min(cols - 6, 104))

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

def normalize_text(text: str) -> str:
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()

def wrap_lines(text, width, indent=""):
    return textwrap.fill(normalize_text(text), width=width, initial_indent=indent, subsequent_indent=indent)

def type_print(text, width, delay=0.013):
    wrapped = wrap_lines(text, width)
    if FAST_MODE or not HAS_TTY or delay <= 0:
        print(wrapped)
        return

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    skipped = False
    try:
        tty.setcbreak(fd)
        for idx, ch in enumerate(wrapped):
            ready, _, _ = select.select([sys.stdin], [], [], 0)
            if ready:
                skipped = True
                sys.stdout.write(wrapped[idx:])
                sys.stdout.flush()
                break

            sys.stdout.write(ch)
            sys.stdout.flush()

            if ch in ".!?":
                wait = delay * 5
            elif ch == ",":
                wait = delay * 2.5
            elif ch == "\n":
                wait = delay * 1.5
            else:
                wait = delay

            ready, _, _ = select.select([sys.stdin], [], [], wait)
            if ready:
                skipped = True
                sys.stdout.write(wrapped[idx + 1:])
                sys.stdout.flush()
                break
        print()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        if skipped:
            termios.tcflush(fd, termios.TCIFLUSH)

def atomic_write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)

def load_progress():
    if not PROGRESS_PATH.exists():
        return {"unlocked_endings": []}
    try:
        d = json.loads(PROGRESS_PATH.read_text(encoding="utf-8"))
        if isinstance(d.get("unlocked_endings"), list):
            return d
    except Exception:
        pass
    return {"unlocked_endings": []}

def unlock_ending(ending_name):
    prog = load_progress()
    if ending_name not in prog["unlocked_endings"]:
        prog["unlocked_endings"].append(ending_name)
        atomic_write_json(PROGRESS_PATH, prog)
        return True
    return False

def split_endings(data: dict):
    main_ends = [n["ending"] for n in data["nodes"] if n.get("ending") and not n.get("secret")]
    secret_nodes = [n for n in data["nodes"] if n.get("ending") and n.get("secret")]
    return main_ends, secret_nodes

def format_ending_ratio(unlocked_set: set, main_ends: list, secret_nodes: list) -> str:
    main_done = sum(1 for e in main_ends if e in unlocked_set)
    secret_done = sum(1 for n in secret_nodes if n["ending"] in unlocked_set)
    if secret_done > 0:
        return f"{main_done + secret_done}/{len(main_ends)}"
    return f"{main_done}/{len(main_ends)}"

def slot_path(slot: int) -> Path:
    return SAVES_DIR / f"slot_{slot}.json"

def get_slot_summary(slot: int, nodes: dict):
    p = slot_path(slot)
    if not p.exists():
        return f"{DIM}[Kosong]{RESET}"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        node = nodes.get(d.get("node_id"), {})
        ch = node.get("chapter", d.get("node_id", "?"))
        ts = d.get("saved_at", "-")
        return f"{SAGE}{ch}{RESET} {DIM}({ts}){RESET}"
    except Exception:
        return f"{CRIMSON}[Data rusak]{RESET}"

def save_slot_menu(state: dict, nodes: dict, width: int):
    print(f"\n{DIM}{'-' * width}{RESET}")
    print(f"{BOLD}SIMPAN KE SLOT{RESET}")
    for s in range(1, MAX_SLOTS + 1):
        print(f"  {CYAN}{s}.{RESET} Slot {s}: {get_slot_summary(s, nodes)}")
    pick = input(f"\n{AMBER}Pilih slot (1-{MAX_SLOTS}, Enter=batal): {RESET}").strip()
    if pick in {"1", "2", "3"}:
        slot = int(pick)
        payload = dict(state)
        payload["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        atomic_write_json(slot_path(slot), payload)
        print(f"{SAGE}>> Tersimpan di Slot {slot}.{RESET}")
    else:
        print(f"{DIM}Batal menyimpan.{RESET}")

def load_slot_menu(nodes: dict, width: int):
    print(f"\n{DIM}{'-' * width}{RESET}")
    print(f"{BOLD}MUAT DARI SLOT{RESET}")
    for s in range(1, MAX_SLOTS + 1):
        print(f"  {CYAN}{s}.{RESET} Slot {s}: {get_slot_summary(s, nodes)}")
    pick = input(f"\n{AMBER}Pilih slot (1-{MAX_SLOTS}, Enter=batal): {RESET}").strip()
    if pick not in {"1", "2", "3"}:
        return None
    p = slot_path(int(pick))
    if not p.exists():
        print(f"{AMBER}>> Slot {pick} masih kosong.{RESET}")
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("node_id") in nodes:
            print(f"{SAGE}>> Slot {pick} berhasil dimuat.{RESET}")
            return d
    except Exception:
        pass
    print(f"{CRIMSON}>> Gagal membaca Slot {pick}.{RESET}")
    return None

def show_gallery(main_ends: list, secret_nodes: list, width: int):
    clear_screen()
    prog = load_progress()
    unlocked = set(prog.get("unlocked_endings", []))
    ratio = format_ending_ratio(unlocked, main_ends, secret_nodes)
    print(f"{BOLD}{'=' * width}{RESET}")
    print(f"{BOLD}GALERI ENDING ({ratio} TERBUKA){RESET}".center(width + 8))
    print(f"{BOLD}{'=' * width}{RESET}\n")
    for idx, e in enumerate(main_ends, 1):
        if e in unlocked:
            print(f"  {SAGE}[✓]{RESET} {idx}. {e}")
        else:
            print(f"  {DIM}[ ] {idx}. ??? (Belum terbuka){RESET}")

    unlocked_secrets = [n["ending"] for n in secret_nodes if n["ending"] in unlocked]
    if unlocked_secrets:
        print(f"\n{DIM}{'-' * width}{RESET}")
        for idx, e in enumerate(unlocked_secrets, len(main_ends) + 1):
            print(f"  {CRIMSON}[!]{RESET} {CRIMSON}{idx}. {e}{RESET}")

    print(f"\n{DIM}{'-' * width}{RESET}")
    input(f"{DIM}Tekan Enter untuk kembali ke menu...{RESET}")

def export_log(title, history):
    lines = [f"=== {title} ===", ""]
    for h in history:
        if h["type"] == "scene":
            lines.append(f"[{h['chapter']}] {h['speaker']}")
            lines.append(normalize_text(h["text"]))
            lines.append("")
        elif h["type"] == "choice":
            lines.append(f"  > Pilihan: {h['label']}")
            lines.append("")
    LOG_EXPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n{SAGE}>> Transkrip lengkap disimpan ke {LOG_EXPORT.name}{RESET}")

def show_log(history, width):
    print(f"\n{DIM}{'-' * width}{RESET}")
    print(f"{BOLD}RIWAYAT PERJALANAN{RESET}")
    print(f"{DIM}{'-' * width}{RESET}")
    for h in history:
        if h["type"] == "scene":
            print(f"{AMBER}[{h['chapter']}]{RESET} {CRIMSON}{BOLD}{h['speaker']}{RESET}")
            print(wrap_lines(h["text"], width))
            print()
        elif h["type"] == "choice":
            print(f"{CYAN}{wrap_lines('» ' + h['label'], width, indent='  ')}{RESET}\n")
    print(f"{DIM}{'-' * width}{RESET}")

def play_session(data: dict, nodes: dict, initial_state: dict):
    global FAST_MODE
    title = data.get("title", "TEXT GAME")
    main_ends, secret_nodes = split_endings(data)
    state = initial_state
    clear_screen()
    w = get_width()
    print(f"{DIM}nomor=pilih | f=fast | s=save | l=load | i=info | b=riwayat | e=export | m=menu | q=keluar{RESET}")
    print(f"{DIM}Tip: tekan Space / Enter / tombol apa pun saat teks berjalan untuk langsung skip.{RESET}")

    while state["node_id"] in nodes:
        w = get_width()
        node = nodes[state["node_id"]]
        chapter = node.get("chapter", "")
        speaker = node.get("speaker", "")
        text = node.get("text", "")

        print(f"\n{AMBER}[{chapter}]{RESET} {CRIMSON}{BOLD}{speaker}{RESET}")
        print(f"{DIM}{'-' * w}{RESET}")
        type_print(text, w)

        if not state["history"] or state["history"][-1].get("id") != node["id"]:
            state["history"].append({
                "type": "scene",
                "id": node["id"],
                "chapter": chapter,
                "speaker": speaker,
                "text": text
            })

        if node.get("ending"):
            ending_name = node["ending"]
            is_new = unlock_ending(ending_name)
            prog = load_progress()
            unlocked_set = set(prog.get("unlocked_endings", []))
            ratio = format_ending_ratio(unlocked_set, main_ends, secret_nodes)

            print(f"\n{BOLD}{'=' * w}{RESET}")
            badge = f" {AMBER}(BARU!){RESET}" if is_new else ""
            print(f"{CRIMSON}{BOLD}TAMAT — {ending_name}{RESET}{badge}")
            print(f"{DIM}Progres Ending : {ratio}{RESET}")
            print(f"{DIM}Stats          : {state['stats']}{RESET}")
            print(f"{DIM}Flags          : {state['flags']}{RESET}")
            print(f"{DIM}Items          : {state['items']}{RESET}")
            print(f"{BOLD}{'=' * w}{RESET}")

            ans = input(f"\n{DIM}Simpan transkrip ke {LOG_EXPORT.name}? (y/n): {RESET}").strip().lower()
            if ans == "y":
                export_log(title, state["history"])
            print(f"\n  {CYAN}1.{RESET} Main Lagi (dari awal)")
            print(f"  {CYAN}2.{RESET} Muat Save (Slot 1–3)")
            print(f"  {CYAN}Enter.{RESET} Kembali ke Menu Utama")
            nxt = input(f"\n{AMBER}> {RESET}").strip()
            if nxt == "1":
                return "restart"
            if nxt == "2":
                return "load"
            return "menu"

        flags_set = set(state["flags"])
        items_set = set(state["items"])
        visible = [
            c for c in node.get("choices", [])
            if (not c.get("requiresFlag") or c["requiresFlag"] in flags_set)
            and (not c.get("requiresItem") or c["requiresItem"] in items_set)
        ]

        # Secret Meta Ending gate: hanya muncul diam-diam di startNode jika SEMUA ending utama sudah terbuka
        prog_now = set(load_progress().get("unlocked_endings", []))
        all_main_done = len(main_ends) > 0 and all(e in prog_now for e in main_ends)
        if node["id"] == data["startNode"] and all_main_done and secret_nodes:
            secret_target = secret_nodes[0]["id"]
            visible.append({
                "label": f'"Aku sudah melihat semuanya, Vespera. Ini yang ke-{len(main_ends) + 1}."',
                "next": secret_target,
                "secretChoice": True
            })

        if not visible:
            input(f"\n{DIM}(Akhir node) Tekan Enter untuk ke Menu Utama...{RESET}")
            return "menu"

        print()
        for idx, c in enumerate(visible, 1):
            color = CRIMSON if c.get("secretChoice") else CYAN
            print(f"{color}{idx}.{RESET} " + textwrap.fill(c["label"], width=w - 3, subsequent_indent="   "))

        while True:
            pick = input(f"\n{AMBER}> {RESET}").strip().lower()
            if pick == "q":
                return "quit"
            if pick == "m":
                return "menu"
            if pick == "f":
                FAST_MODE = not FAST_MODE
                status = "ON (tanpa animasi ketik)" if FAST_MODE else "OFF (animasi ketik aktif)"
                print(f"{SAGE}>> Mode cepat: {status}{RESET}")
                continue
            if pick == "s":
                save_slot_menu(state, nodes, w)
                continue
            if pick == "l":
                loaded = load_slot_menu(nodes, w)
                if loaded:
                    state = loaded
                    break
                continue
            if pick == "i":
                print(f"\n{DIM}Stats : {state['stats']}{RESET}")
                print(f"{DIM}Flags : {state['flags']}{RESET}")
                print(f"{DIM}Items : {state['items']}{RESET}")
                continue
            if pick == "b":
                show_log(state["history"], w)
                continue
            if pick == "e":
                export_log(title, state["history"])
                continue
            if not pick.isdigit() or not (1 <= int(pick) <= len(visible)):
                print(f"{DIM}Input tidak valid. Ketik 1-{len(visible)} atau f/s/l/i/b/e/m/q.{RESET}")
                continue

            chosen = visible[int(pick) - 1]
            state["history"].append({"type": "choice", "label": chosen["label"]})
            for k, v in chosen.get("deltaStats", {}).items():
                state["stats"][k] = state["stats"].get(k, 0) + v
            if chosen.get("setFlag") and chosen["setFlag"] not in state["flags"]:
                state["flags"].append(chosen["setFlag"])
            if chosen.get("unsetFlag") and chosen["unsetFlag"] in state["flags"]:
                state["flags"].remove(chosen["unsetFlag"])
            if chosen.get("addItem") and chosen["addItem"] not in state["items"]:
                state["items"].append(chosen["addItem"])
            if chosen.get("removeItem") and chosen["removeItem"] in state["items"]:
                state["items"].remove(chosen["removeItem"])
            state["node_id"] = chosen["next"]
            break

def main():
    SAVES_DIR.mkdir(exist_ok=True)
    data = json.loads(STORY_PATH.read_text(encoding="utf-8"))
    nodes = {n["id"]: n for n in data["nodes"]}
    title = data.get("title", "TEXT GAME")
    main_ends, secret_nodes = split_endings(data)

    while True:
        w = get_width()
        clear_screen()
        prog = load_progress()
        unlocked_set = set(prog.get("unlocked_endings", []))
        ratio = format_ending_ratio(unlocked_set, main_ends, secret_nodes)

        print(f"{BOLD}{'=' * w}{RESET}")
        print(f"{CRIMSON}{BOLD}{title.upper().center(w)}{RESET}")
        print(f"{DIM}{f'Ending Terbuka: {ratio}'.center(w)}{RESET}")
        print(f"{BOLD}{'=' * w}{RESET}\n")

        print(f"  {CYAN}1.{RESET} Mulai Cerita Baru")
        print(f"  {CYAN}2.{RESET} Muat Save (Slot 1–{MAX_SLOTS})")
        print(f"  {CYAN}3.{RESET} Galeri Ending")
        print(f"  {CYAN}4.{RESET} Keluar")

        pick = input(f"\n{AMBER}> {RESET}").strip()

        def run_with_restart(start_state):
            cur = start_state
            while True:
                res = play_session(data, nodes, cur)
                if res == "restart":
                    cur = {
                        "node_id": data["startNode"],
                        "stats": dict(data.get("initialStats", {})),
                        "flags": [],
                        "items": [],
                        "history": []
                    }
                    continue
                if res == "load":
                    nxt = load_slot_menu(nodes, get_width())
                    if nxt:
                        cur = nxt
                        continue
                return res

        if pick == "1":
            fresh = {
                "node_id": data["startNode"],
                "stats": dict(data.get("initialStats", {})),
                "flags": [],
                "items": [],
                "history": []
            }
            if run_with_restart(fresh) == "quit":
                break
        elif pick == "2":
            loaded = load_slot_menu(nodes, w)
            if loaded:
                if run_with_restart(loaded) == "quit":
                    break
            else:
                input(f"{DIM}Tekan Enter...{RESET}")
        elif pick == "3":
            show_gallery(main_ends, secret_nodes, w)
        elif pick == "4" or pick.lower() == "q":
            print(f"{DIM}Sampai jumpa.{RESET}")
            break

if __name__ == "__main__":
    main()

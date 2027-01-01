# i stole the code from bartender pls don't take this down bartender devs

from pathlib import Path
import shutil
import zipfile
import json
import tempfile
import os

import paths
import log
import sync

OVERLAY_DIR = paths.LUTION_OVERLAY
MODS_DIR = paths.STATE_DIR / "Mods"
MAX_UNCOMPRESSED_SIZE = 512 * 1024 * 1024

MANIFEST_FILE = paths.STATE_DIR / "mods_manifest.json"

def _load_manifest():
    try:
        data = json.loads(MANIFEST_FILE.read_text())
    except FileNotFoundError:
        return []
    except json.JSONDecodeError as e:
        log.error(f"Mods manifest is corrupt ({e}), not touching any mod")
        return []
    return data if isinstance(data, list) else []

def _save_manifest(names):
    MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = MANIFEST_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(names))
    os.replace(tmp, MANIFEST_FILE)

def _safe_under(base, parts):
    dest = Path(base).joinpath(*parts)
    resolved = dest.resolve()
    root = Path(base).resolve()
    if resolved != root and root not in resolved.parents:
        return None
    return dest

def ensure_dirs():
    MODS_DIR.mkdir(parents=True, exist_ok=True)
    OVERLAY_DIR.mkdir(parents=True, exist_ok=True)

def list_mods():
    ensure_dirs()
    return sorted(MODS_DIR.glob("*.zip"), key=lambda p: p.stem.lower())

@sync.locked
def import_mod(source_path):
    ensure_dirs()
    source_path = Path(source_path)
    dest = MODS_DIR / source_path.name
    if dest.exists():
        raise FileExistsError(f"A mod named {dest.name} already exists")
    shutil.copy2(source_path, dest)
    return dest

def _mod_file_list(mod_path):
    files = set()
    try:
        with zipfile.ZipFile(mod_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                name = info.filename.replace("\\", "/")
                parts = [p for p in name.split("/") if p]
                if name.startswith("/") or ".." in parts:
                    continue
                for prefix in tuple(root + "/" for root in CONTENT_ROOTS):
                    if prefix in name:
                        idx = name.index(prefix)
                        files.add(name[idx:])
                        break
    except Exception:
        pass
    return files

def check_mod_conflicts(mod_path):
    mod_path = Path(mod_path)
    mod_files = _mod_file_list(mod_path)
    if not mod_files:
        return []

    conflicts = {}
    for other_name in _load_manifest():
        other = MODS_DIR / other_name
        if not other.exists() or other.stem == mod_path.stem:
            continue
        overlap = mod_files & _mod_file_list(other)
        if overlap:
            conflicts[other.stem] = sorted(overlap)

    flat = []
    for other_stem, files in conflicts.items():
        flat.extend(f"{f}  (also in {other_stem})" for f in files)
    return flat

def scan_all_conflicts():
    mods = list_mods()
    if len(mods) < 2:
        return {}

    mod_files = {}
    for mod in mods:
        mod_files[mod.stem] = _mod_file_list(mod)

    conflicts = {}
    names = list(mod_files.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            overlap = mod_files[names[i]] & mod_files[names[j]]
            if overlap:
                conflicts[(names[i], names[j])] = sorted(overlap)
    return conflicts

@sync.locked
def install_mod(mod_path):
    ensure_dirs()
    mod_path = Path(mod_path)
    if not mod_path.exists():
        return False, f"Mod file not found: {mod_path.name}"

    temp_dir = Path(tempfile.mkdtemp(prefix="lution_mod_"))
    try:
        total_size = 0
        with zipfile.ZipFile(mod_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                total_size += info.file_size
                if total_size > MAX_UNCOMPRESSED_SIZE:
                    return False, "Mod archive is too large"
                parts = [p for p in info.filename.split("/") if p]
                if info.filename.startswith("/") or ".." in parts:
                    return False, (
                        f"Mod archive has an unsafe entry: {info.filename}"
                    )
                target = _safe_under(temp_dir, parts)
                if target is None:
                    return False, (
                        f"Mod archive entry resolves outside its folder: "
                        f"{info.filename}"
                    )
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)

        content_dir = _find_content_dir(temp_dir)
        if content_dir is None:
            return False, (
                "Invalid mod structure.\n"
                "Mod archive must contain a 'content', 'ExtraContent', 'PlatformContent', or 'android' directory."
            )

        copied = []
        for name in CONTENT_ROOTS:
            src = content_dir / name
            if not src.exists():
                continue
            dest = OVERLAY_DIR / name
            for root, _dirs, files in os.walk(src):
                rel = Path(root).relative_to(src)
                target_dir = dest if str(rel) == "." else dest / rel
                target_dir.mkdir(parents=True, exist_ok=True)
                for f in files:
                    shutil.copy2(Path(root) / f, target_dir / f)
            copied.append(name)

        if not copied:
            return False, "No valid content found in mod archive."

        name = mod_path.name
        installed = _load_manifest()
        if name in installed:
            installed.remove(name)
        installed.append(name)
        _save_manifest(installed)

        return True, f"Installed {mod_path.name}"
    except Exception as e:
        return False, f"Failed to install: {e}"
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

def _installed_mod_files():
    files = set()
    for name in _load_manifest():
        mod_path = MODS_DIR / name
        if mod_path.exists():
            files.update(_mod_file_list(mod_path))
    return files


def content_present():
    manifest = _load_manifest()
    if not manifest:
        return True
    if any(not (MODS_DIR / name).exists() for name in manifest):
        return False
    files = _installed_mod_files()
    if not files:
        return False
    return all(_safe_under(OVERLAY_DIR, rel.split("/")) is not None
               and (OVERLAY_DIR / rel).exists() for rel in files)


def _prune_empty_dirs(base):
    for root, dirs, files in os.walk(base, topdown=False):
        if not dirs and not files:
            try:
                Path(root).rmdir()
            except OSError:
                pass


@sync.locked
def remove_mod_content(include_custom=False):
    ensure_dirs()
    removed = []
    mod_files = _installed_mod_files()

    for name in CONTENT_ROOTS:
        top = OVERLAY_DIR / name
        if not top.exists():
            continue
        touched = False
        for rel in list(mod_files):
            parts = rel.split("/")
            if not parts or parts[0] != name:
                continue
            target = _safe_under(OVERLAY_DIR, parts)
            if target is None:
                continue
            try:
                if target.is_file() or target.is_symlink():
                    target.unlink()
                    touched = True
                elif target.exists():
                    shutil.rmtree(target)
                    touched = True
            except OSError as e:
                log.warning(f"Could not remove mod file {target}: {e}")
        if top.exists():
            _prune_empty_dirs(top)
            try:
                if not any(top.iterdir()):
                    top.rmdir()
            except OSError:
                pass
        if touched or not top.exists():
            removed.append(name)

    _save_manifest([])

    if include_custom:
        import cursors
        import emoji
        import fonts

        for label, restore in (("cursors", cursors.restore_cursors),
                               ("emoji", emoji.restore_emoji),
                               ("fonts", fonts.restore_fonts)):
            try:
                if restore():
                    removed.append(label)
            except Exception as e:
                log.warning(f"Could not remove custom {label}: {e}")

    return removed

@sync.locked
def delete_mod(mod_path):
    mod_path = Path(mod_path)
    if mod_path.exists():
        mod_path.unlink()
        manifest = [n for n in _load_manifest() if n != mod_path.name]
        _save_manifest(manifest)
        return True
    return False

@sync.locked
def reapply_mods():
    failed = []
    for name in _load_manifest():
        mod_path = MODS_DIR / name
        if not mod_path.exists():
            log.warning(f"Mod archive is gone, cannot reapply: {name}")
            failed.append(name)
            continue
        ok, msg = install_mod(mod_path)
        if not ok:
            log.error(f"Could not reapply mod {name}: {msg}")
            failed.append(name)
    return failed

CONTENT_ROOTS = ("content", "ExtraContent", "PlatformContent", "android")

def _find_content_dir(base_dir):
    if any((base_dir / n).exists() for n in CONTENT_ROOTS):
        return base_dir
    for item in base_dir.iterdir():
        if item.is_dir() and any((item / n).exists() for n in CONTENT_ROOTS):
            return item
    return None

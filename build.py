"""Build the deliverables: the add-on bundle and the shared source zip.

Checks the bundle as it goes: the manifest is validated against NVDA's own
configspec, entry names are UTF-8, entries are deflated, manifest.ini sits at
the root, and no bytecode is included.
"""

import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.join(HERE, "addon")
DIST = os.path.join(HERE, "dist")
NAME = "currah-uspeech-0.1.0"

sys.path.insert(0, HERE)
from validate_manifest import check  # noqa: E402  (NVDA configspec checker)


def clean_tree(src, dst):
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    shutil.copytree(
        src, dst,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".git*"),
    )


def bundle(folder, target):
    if os.path.exists(target):
        os.remove(target)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(folder):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for f in sorted(files):
                if f.endswith((".pyc", ".pyo")):
                    continue
                full = os.path.join(root, f)
                rel = os.path.relpath(full, folder).replace(os.sep, "/")
                info = zipfile.ZipInfo(rel)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                with open(full, "rb") as fh:
                    z.writestr(info, fh.read())


def verify(path):
    problems = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "manifest.ini" not in names:
            problems.append("manifest.ini is not at the root of the bundle")
        for n in names:
            if n.endswith((".pyc", ".pyo")) or "__pycache__" in n:
                problems.append("bytecode in the bundle: %s" % n)
            n.encode("utf-8").decode("utf-8")
        bad = [i.filename for i in z.infolist()
               if i.compress_type != zipfile.ZIP_DEFLATED and not i.is_dir()]
        if bad:
            problems.append("entries not deflated: %s" % bad[:5])
        raw = z.read("manifest.ini")
        if raw.startswith(b"\xef\xbb\xbf"):
            problems.append("manifest.ini has a UTF-8 BOM")
        raw.decode("utf-8")
    return problems, names


def main():
    os.makedirs(DIST, exist_ok=True)
    folder = os.path.join(HERE, NAME)
    clean_tree(ADDON, folder)

    ok, _manifest = check(os.path.join(folder, "manifest.ini"))
    if not ok:
        print("manifest failed validation; not building")
        return 1

    addon_path = os.path.join(DIST, NAME + ".nvda-addon")
    bundle(folder, addon_path)
    problems, names = verify(addon_path)
    print("bundle:", os.path.basename(addon_path), os.path.getsize(addon_path), "bytes")
    for n in names:
        print("   ", n)
    if problems:
        print("PROBLEMS:")
        for p in problems:
            print("  -", p)
        return 1

    # the source tree is built from an explicit list, never by copying the
    # whole project, because dist/ lives inside it
    src_dir = os.path.join(DIST, "src")
    if os.path.isdir(src_dir):
        shutil.rmtree(src_dir)
    os.makedirs(src_dir)
    for item in ("src", "addon", "tests"):
        shutil.copytree(
            os.path.join(HERE, item), os.path.join(src_dir, item),
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
    for item in ("tools_render.py", "readme.txt", "build.py", "validate_manifest.py"):
        shutil.copy2(os.path.join(HERE, item), os.path.join(src_dir, item))
    source_path = os.path.join(DIST, NAME + "-source.zip")
    bundle(src_dir, source_path)
    print("source:", os.path.basename(source_path), os.path.getsize(source_path), "bytes")
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

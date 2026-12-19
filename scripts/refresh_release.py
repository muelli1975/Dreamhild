"""Replace verified GitHub release assets while retaining the previous downloads for rollback."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def gh(*args, data=None):
    return subprocess.check_output(["gh", *map(str, args)], input=data)


def api(endpoint, method="GET", **fields):
    options = ["api", endpoint, "-X", method]
    return gh(*options, "--input", "-", data=json.dumps(fields).encode()) if fields else gh(*options)


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def replace_assets(release, files, notes, stage):
    tag = release["tag_name"]
    repo = "repos/" + os.environ["GITHUB_REPOSITORY"]
    endpoint = repo + "/releases/assets/"
    assets = {asset["name"]: asset for asset in release["assets"]}
    staged = {}
    moved = {}
    promoted = {}
    suffix = "." + os.environ["GITHUB_RUN_ID"] + "." + os.environ["GITHUB_RUN_ATTEMPT"]
    try:
        for key, file in files.items():
            pending = stage / (key + suffix + ".pending")
            shutil.copyfile(file, pending)
            gh("release", "upload", tag, pending)
            uploaded = json.loads(api(repo + "/releases/tags/" + tag))["assets"]
            item = next(a for a in uploaded if a["name"] == pending.name)
            staged[key] = item["id"]
            pending.unlink()
            if item["state"] != "uploaded" or item["digest"] != "sha256:" + file_hash(file):
                raise ValueError(f"Upload checksum mismatch for {key}")
        for key in files:
            ident = assets[key]["id"]
            api(endpoint + str(ident), "PATCH", name=key + suffix + ".previous")
            moved[key] = ident
            api(endpoint + str(staged[key]), "PATCH", name=key)
            promoted[key] = staged[key]
        api(repo + "/releases/" + str(release["id"]), "PATCH", body=notes)
        for key, file in files.items():
            gh("release", "download", tag, "-p", key, "-D", stage / "verify")
            if file_hash(stage / "verify" / key) != file_hash(file):
                raise ValueError(f"Published download mismatch for {key}")
            (stage / "verify" / key).unlink()
    except BaseException:
        for key, ident in promoted.items():
            api(endpoint + str(ident), "PATCH", name=key + suffix + ".pending")
        for key, ident in moved.items():
            api(endpoint + str(ident), "PATCH", name=key)
        if moved:
            api(repo + "/releases/" + str(release["id"]), "PATCH", body=release["body"])
        for ident in staged.values():
            api(endpoint + str(ident), "DELETE")
        raise
    for ident in moved.values():
        api(endpoint + str(ident), "DELETE")


def refresh_release(folder, notes, version="1.1"):
    if version != "1.1":
        raise ValueError(f"Unsupported release: {version}")
    tag = "v" + version
    repo = "repos/" + os.environ["GITHUB_REPOSITORY"]
    release = json.loads(api(repo + "/releases/tags/" + tag))
    if release["tag_name"] != tag or release["draft"] or release["prerelease"] or release["immutable"]:
        raise ValueError(f"Expected the existing public, mutable {version} release")
    manifest = "SHA256SUMS.txt"
    names = [f"Dreamhild_{version}_" + suffix for suffix in
             ("Windows_x64.zip", "Linux_x64.tar.gz", "macOS_AppleSilicon.zip")]
    files = {name: folder / name for name in [*names, manifest]}
    if {a["name"] for a in release["assets"]} != set(files) or set(folder.iterdir()) != set(files.values()):
        raise ValueError(f"Unexpected {version} release files")
    checksums = {file_hash(files[name]) + "  " + name for name in names}
    if sorted(files[manifest].read_text().splitlines()) != sorted(checksums):
        raise ValueError("The manifest does not match all three packages")
    with TemporaryDirectory() as tmp:
        replace_assets(release, files, notes, Path(tmp))


if __name__ == "__main__":
    refresh_release(Path(sys.argv[1]), Path(sys.argv[2]).read_text(encoding="utf-8"), *sys.argv[3:])

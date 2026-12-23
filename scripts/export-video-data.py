"""Pack verified results and the 3D replay page for making a video on another computer.

Reads finished studies and exported traces only; nothing is re-run or changed.
    uv run --locked --extra neural python scripts/export-video-data.py
"""

import argparse
import getpass
import io
import json
import shutil
import socket
import subprocess
import tarfile
import tempfile
from pathlib import Path

from asrs.simulation.operations import check_motion

ROOT = Path(__file__).resolve().parents[1]
STUDIES = ROOT / "artifacts/operations"
DOCS = ROOT / "experiments/operations"
NAME = "asrs-video-data"
DAY_VALUES = {
    "makespan": "makespan_s",
    "mean_wait": "mean_wait_s",
    "p95_wait": "p95_wait_s",
    "relocations": "relocations",
    "repeats": "same_bin_in_a_row",
}
WHAT = ("phase", "purpose", "bin", "source", "destination")
MOTION = (*WHAT, "start", "due", "from", "to")


def read(path):
    return json.loads((ROOT / path).read_text())


def study(name):
    """The only finished run of a study, or None while it is still running."""
    finished = list((STUDIES / name).glob("*/rows.json"))
    if not finished:
        return None
    (rows,) = finished
    return rows.parent


def per_day(name, values=DAY_VALUES):
    """One list per value; position k is the day with index first_index + k."""
    folder = study(name)
    config = json.loads((folder / "config.json").read_text())["config"]
    days = {}
    for row in json.loads((folder / "rows.json").read_text()):
        days.setdefault(row["arm"], {})[row["case"]] = row
    results = {
        arm: {
            label: [cases[k][value] for k in range(config["episodes"])]
            for value, label in values.items()
        }
        for arm, cases in days.items()
    }
    return {
        "first_index": config["start"],
        "split": config["split"],
        "conditions": config["conditions"],
        "policies": config["policies"],
        "days": results,
    }


def relocation_policies():
    """Exact expected seconds of each trained run; there is no sampling error."""
    runs = {
        "dqn": read("artifacts/dqn/exact-selected.json"),
        "dqn_8x_samples": read("artifacts/dqn/exact-extended.json"),
        "supervised_on_optimal": read("artifacts/dqn/capacity/report.json"),
        "ppo": [
            {"run": f"ppo-{mode}-seed-{seed}", "seed": seed, "exact_seconds": seconds}
            for seed, mode, seconds in read("artifacts/dqn/exact-ppo.json")
        ],
    }
    fields = ("run", "seed", "exact_seconds")
    return {
        "unit": "expected seconds for 100 tasks",
        "fixed": {
            "exact_optimum": 4406.6,
            "nearest": 4415.6,
            "emptiest": 4594.4,
            "random": 4640.9,
        },
        "trained": {
            group: [{key: run[key] for key in fields if key in run} for run in entries]
            for group, entries in runs.items()
        },
    }


def replay_run(path):
    """Everything the 3D page plays, checked from motion again before it is packed."""
    run = json.loads(path.read_text())
    run.pop("arm", None)
    run["custody"] = check_motion(run)
    run["intervals"] = [
        {key: motion[key] for key in MOTION}
        for motion in run["intervals"]
    ]
    return run


def git(*command):
    return subprocess.check_output(["git", *command], cwd=ROOT, text=True).strip()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")


def export(output):
    provenance = {"studies": {}}
    provenance["commit"] = git("rev-parse", "HEAD")
    provenance["uncommitted_changes"] = bool(git("status", "--porcelain"))

    write(output / "stats/relocation_policies.json", relocation_policies())
    write(
        output / "stats/relocation_anatomy.json",
        read("artifacts/operations/relocation_anatomy.json"),
    )
    pending = []
    for folder in sorted(STUDIES.glob("*/")):
        name = folder.name
        if name == "traces":
            continue
        if study(name) is None:
            pending.append(name)
            continue
        values = {"makespan": "makespan_s"} if name.startswith("rule_map") else DAY_VALUES
        write(output / f"stats/{name}.json", per_day(name, values))
        config = json.loads((study(name) / "config.json").read_text())
        provenance["studies"][name] = {
            "run_id": study(name).name,
            "file": str((study(name) / "rows.json").relative_to(ROOT)),
            **config,
        }
    provenance["not_finished_when_exported"] = pending

    listing = []
    for index_path in sorted((STUDIES / "traces").glob("*/index.json")):
        case, index = index_path.parent.name, json.loads(index_path.read_text())
        runs = [Path(day["file"]).stem for day in index.get("days", [])] or sorted(
            path.stem for path in index_path.parent.glob("*.json") if path != index_path
        )
        listing.append({"name": case, "index": index, "runs": runs})
        for run in runs:
            motion = replay_run(index_path.parent / f"{run}.json")
            write(output / f"runs/{case}/{run}.json", motion)
    write(output / "runs/index.json", listing)
    scenario = motion["scenario"]
    write(
        output / "geometry.json",
        {
            "stacks": {
                name: {"xy": stack["xy"], "capacity": stack["capacity"]}
                for name, stack in scenario["stacks"].items()
            },
            "workstation_xy": scenario["ws"],
            "robot_start_xy": scenario["robot_start"],
            "travel_grip_z": 5,
            "motion_ms_per_unit": scenario["timing"],
        },
    )
    write(output / "provenance.json", provenance)

    shutil.copy(DOCS / "VIDEO_DATA.md", output / "README.md")
    (output / "docs").mkdir()
    for name in ("REPORT.md", "PROTOCOL.md", "VIDEO_MATERIALS.md"):
        shutil.copy(DOCS / name, output / "docs" / name)
    subprocess.run(
        ["npx", "vite", "build", "--config", "vite.package.config.ts"]
        + ["--outDir", str(output / "3d"), "--emptyOutDir", "--logLevel", "warn"],
        cwd=ROOT / "web",
        check=True,
    )
    (output / "3d/operations.html").rename(output / "3d/index.html")
    (output / "3d-source").mkdir()
    for name in ("viewer", "operationReplay", "operations", "evidence"):
        shutil.copy(ROOT / f"web/src/{name}.ts", output / "3d-source")
    shutil.copy(ROOT / "web/src/operations.css", output / "3d-source")
    return pending


def refuse_private_text(output):
    """Stop if a file names this computer, its user or a path on it."""
    private = [getpass.getuser(), socket.gethostname(), str(Path.home()), str(ROOT)]
    for path in output.rglob("*"):
        if path.is_file():
            text = path.read_text(errors="replace").lower()
            for word in private:
                if word.lower() in text:
                    raise SystemExit(f"private text in {path.relative_to(output)}")


def pack(output, archive):
    def anonymous(member):
        member.uid = member.gid = 0
        member.uname = member.gname = ""
        member.mode = 0o755 if member.isdir() else 0o644
        return member

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        tar.add(output, arcname=NAME, filter=anonymous)
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_bytes(buffer.getvalue())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    default = ROOT.parent / "generated" / f"{NAME}.tar.gz"
    parser.add_argument("--output", type=Path, default=default)
    archive = parser.parse_args().output.resolve()
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / NAME
        output.mkdir()
        pending = export(output)
        refuse_private_text(output)
        pack(output, archive)
        files = [path for path in output.rglob("*") if path.is_file()]
        for part in sorted(output.iterdir()):
            inside = [part] if part.is_file() else [p for p in part.rglob("*") if p.is_file()]
            print(f"{sum(p.stat().st_size for p in inside) / 1e6:6.2f} MB  {part.name}")
    print(f"{len(files)} files, {archive.stat().st_size / 1e6:.2f} MB packed: {archive}")
    if pending:
        print("Not finished, left out:", ", ".join(pending))

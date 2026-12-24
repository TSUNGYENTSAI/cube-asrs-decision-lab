from asrs.scenarios.controlled import resolve_case
from asrs.experiments.independent import evaluate, read_experiment
from asrs.experiments.persistent import evaluate_matrix, evaluate_persistent, read_study
from asrs.simulation.persistent import (
    make_spec,
    read_result,
    replay,
    run_trajectory,
    save_result,
)
from asrs.simulation.operations import check_motion
from asrs.strategies.relocation import PERSISTENT_POLICIES, POLICIES

"""Local synchronous bridge. All execution shares the headless runner."""

import json
import os
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from asrs.experiments.artifacts import ArtifactError, read_run, save_run
from asrs.simulation.domain import World, fixture
from asrs.simulation.independent import resolve_random, run_trial

app = FastAPI(title="ASRS Experiment Workbench")
execution_lock = threading.Lock()


def artifact_root():
    return os.environ.get("ASRS_ARTIFACT_ROOT", "artifacts")


@contextmanager
def execution():
    if not execution_lock.acquire(blocking=False):
        raise HTTPException(409, "busy: another execution is in progress")
    try:
        yield
    finally:
        execution_lock.release()


class TrialRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fixture: Literal["top-access-grid27-v1"] = "top-access-grid27-v1"
    target: str = Field(default="B00", pattern=r"^B(?:0[0-9]|1[0-9]|2[0-6])$")
    policy: Literal["nearest_stack_v1", "emptiest_stack_v1"] = "nearest_stack_v1"
    seed: int | None = None
    draw_index: int = Field(default=0, ge=0, le=10000)


@app.get("/api/fixture")
def get_fixture():
    config = fixture()
    return {"config": config, "snapshot": World(config).snapshot()}


@app.get("/api/random-target")
def random_target(seed: int = 20261107, draw_index: int = 0):
    if not 0 <= draw_index <= 10000:
        raise HTTPException(422, "invalid draw_index")
    return resolve_random(seed, draw_index)


@app.post("/api/trials")
def trial(request: TrialRequest):
    with execution():
        selection = (
            resolve_random(request.seed, request.draw_index)
            if request.seed is not None
            else None
        )
        if selection and selection["resolved_target"] != request.target:
            raise HTTPException(422, "resolved random target does not match request")
        artifact = run_trial(request.target, request.policy, selection=selection)
        try:
            save_run(artifact, artifact_root())
        except ArtifactError as error:
            raise HTTPException(
                500, {"outcome": "artifact_error", "reason": str(error)}
            ) from error
        return artifact


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    try:
        return read_run(run_id, artifact_root())
    except ArtifactError as error:
        raise HTTPException(404, str(error)) from error


@app.post("/api/evaluations")
def evaluation():
    with execution():
        try:
            return evaluate(artifact_root())
        except ArtifactError as error:
            raise HTTPException(
                500, {"outcome": "artifact_error", "reason": str(error)}
            ) from error


@app.get("/api/evaluations/{experiment_id}")
def get_evaluation(experiment_id: str):
    try:
        return read_experiment(experiment_id, artifact_root())
    except ArtifactError as error:
        raise HTTPException(404, str(error)) from error


# Persistent-task bridge: compact durable records, backend-only deterministic re-simulation.
class PersistentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seed: int = 0
    tasks: int = Field(default=100, ge=1, le=500)
    policy: Literal[
        "nearest_stack_v1", "emptiest_stack_v1", "random_legal_stack_v2"
    ] = "nearest_stack_v1"


@app.post("/api/persistent/trajectories")
def persistent_trajectory(request: PersistentRequest):
    with execution():
        try:
            result = run_trajectory(
                make_spec(
                    request.seed,
                    request.policy,
                    tasks=request.tasks,
                    horizon=100_000_000,
                )
            )
            save_result(result, artifact_root())
            return result
        except ArtifactError as error:
            raise HTTPException(
                500, {"outcome": "artifact_error", "reason": str(error)}
            ) from error


@app.get("/api/persistent/runs/{run_id}")
def persistent_result(run_id: str):
    try:
        return read_result(run_id, artifact_root())
    except ArtifactError as error:
        raise HTTPException(404, str(error)) from error


@app.post("/api/persistent/runs/{run_id}/replay")
def persistent_replay(run_id: str):
    with execution():
        try:
            return replay(read_result(run_id, artifact_root()))
        except ArtifactError as error:
            raise HTTPException(422, str(error)) from error


@app.post("/api/persistent/studies")
def persistent_study():
    with execution():
        try:
            return evaluate_persistent(artifact_root())
        except ArtifactError as error:
            raise HTTPException(
                500, {"outcome": "artifact_error", "reason": str(error)}
            ) from error


@app.get("/api/persistent/studies/{experiment_id}")
def persistent_study_result(experiment_id: str):
    try:
        return read_study(experiment_id, artifact_root())
    except ArtifactError as error:
        raise HTTPException(404, str(error)) from error


class PersistentComparisonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seeds: list[int] = Field(default_factory=lambda: [0], min_length=1, max_length=10)
    tasks: int = Field(default=100, ge=1, le=500)
    case_id: Literal["original", "O50", "Reference", "O86", "Skew", "H500"] = "original"
    include_random: bool = False
    policy_seed: int = Field(default=0, ge=0)


@app.post("/api/persistent/comparisons")
def persistent_comparison(request: PersistentComparisonRequest):
    """Paired trajectories per seed; use the existing evaluator."""

    seeds = request.seeds
    if len(set(seeds)) != len(seeds):
        raise HTTPException(422, "seeds must be unique")
    with execution():
        try:
            policies = PERSISTENT_POLICIES if request.include_random else POLICIES
            inputs = {}
            if request.case_id != "original":
                designs = {
                    s: resolve_case(request.case_id, s, request.tasks) for s in seeds
                }
                inputs = {
                    "scenario": designs[seeds[0]]["scenario"],
                    "workloads": {s: d["workload"] for s, d in designs.items()},
                    "provenance": {s: d["provenance"] for s, d in designs.items()},
                    "plan": {"treatments": list(policies), "case_id": request.case_id},
                }
            return evaluate_persistent(
                artifact_root(),
                seeds=seeds,
                tasks=request.tasks,
                policies=policies,
                policy_seed=request.policy_seed,
                **inputs,
            )
        except ArtifactError as error:
            raise HTTPException(
                500, {"outcome": "artifact_error", "reason": str(error)}
            ) from error


class MatrixRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seeds: list[int] = Field(
        default_factory=lambda: list(range(10)), min_length=1, max_length=10
    )


@app.post("/api/persistent/matrices")
def persistent_matrix(request: MatrixRequest):
    if len(set(request.seeds)) != len(request.seeds):
        raise HTTPException(422, "seeds must be unique")
    with execution():
        try:
            return evaluate_matrix(artifact_root(), seeds=request.seeds)
        except ArtifactError as error:
            raise HTTPException(422, str(error)) from error


@app.get("/api/persistent/fixtures/{case_id}")
def persistent_fixture(case_id: str):
    try:
        config = (
            fixture() if case_id == "original" else resolve_case(case_id, 0)["scenario"]
        )
        return {"config": config, "snapshot": World(config).snapshot()}
    except ArtifactError as error:
        raise HTTPException(422, str(error)) from error


# Operating-day traces are rebuilt from motion here; the viewer only shows the result.
def operation_traces():
    folders = (Path(artifact_root()) / "operations" / "traces").glob("*/index.json")
    traces = {}
    for index_path in sorted(folders):
        index = json.loads(index_path.read_text())
        files = [Path(day["file"]).name for day in index.get("days", [])] or sorted(
            path.name for path in index_path.parent.glob("*.json") if path != index_path
        )
        traces[index_path.parent.name] = {
            "index": index,
            "runs": {Path(file).stem: index_path.parent / file for file in files},
        }
    return traces


@app.get("/api/operations/traces")
def list_operation_traces():
    return [
        {"name": name, "index": trace["index"], "runs": list(trace["runs"])}
        for name, trace in operation_traces().items()
    ]


@app.get("/api/operations/traces/{name}/{run}")
def operation_trace(name: str, run: str):
    path = operation_traces().get(name, {"runs": {}})["runs"].get(run)
    if path is None or not path.is_file():
        raise HTTPException(404, "operation trace not found")
    trace = json.loads(path.read_text())
    try:
        return {**trace, "custody": check_motion(trace)}
    except (KeyError, ValueError) as error:
        raise HTTPException(422, f"trace does not match its result: {error}") from error

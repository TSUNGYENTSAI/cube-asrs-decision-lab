"""Local synchronous bridge. All execution shares the headless runner."""
from contextlib import contextmanager
import os
import threading
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .domain import fixture, World
from .runner import run_trial, resolve_random
from .artifacts import ArtifactError, read_run, save_run

app = FastAPI(title='M1 ASRS local bridge')
execution_lock = threading.Lock()


def artifact_root():
    return os.environ.get('ASRS_ARTIFACT_ROOT', 'artifacts')


@contextmanager
def execution():
    if not execution_lock.acquire(blocking=False):
        raise HTTPException(409, 'busy: another execution is in progress')
    try:
        yield
    finally:
        execution_lock.release()


class TrialRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    fixture: Literal['m1-grid27-v1'] = 'm1-grid27-v1'
    target: str = Field(default='B00', pattern=r'^B(?:0[0-9]|1[0-9]|2[0-6])$')
    policy: Literal['nearest_stack_v1','emptiest_stack_v1'] = 'nearest_stack_v1'
    seed: int | None = None
    draw_index: int = Field(default=0, ge=0, le=10000)


@app.get('/api/fixture')
def get_fixture():
    config=fixture()
    return {'config': config, 'snapshot': World(config).snapshot()}


@app.get('/api/random-target')
def random_target(seed: int = 20261107, draw_index: int = 0):
    if not 0 <= draw_index <= 10000:
        raise HTTPException(422, 'invalid draw_index')
    return resolve_random(seed,draw_index)


@app.post('/api/trials')
def trial(request: TrialRequest):
    with execution():
        selection = resolve_random(request.seed,request.draw_index) if request.seed is not None else None
        if selection and selection['resolved_target'] != request.target:
            raise HTTPException(422,'resolved random target does not match request')
        artifact=run_trial(request.target,request.policy,selection=selection)
        try:
            save_run(artifact,artifact_root())
        except ArtifactError as error:
            raise HTTPException(500, {'outcome':'artifact_error','reason':str(error)}) from error
        return artifact


@app.get('/api/runs/{run_id}')
def get_run(run_id: str):
    try:
        return read_run(run_id,artifact_root())
    except ArtifactError as error:
        raise HTTPException(404,str(error)) from error


@app.post('/api/evaluations')
def evaluation():
    from .evaluation import evaluate
    with execution():
        try:
            return evaluate(artifact_root())
        except ArtifactError as error:
            raise HTTPException(500, {'outcome':'artifact_error','reason':str(error)}) from error


@app.get('/api/evaluations/{experiment_id}')
def get_evaluation(experiment_id:str):
    from .evaluation import read_experiment
    try:
        return read_experiment(experiment_id,artifact_root())
    except ArtifactError as error:
        raise HTTPException(404,str(error)) from error


# S2 bridge: compact durable records, backend-only deterministic re-simulation.
class S2Request(BaseModel):
    model_config = ConfigDict(extra='forbid')
    seed: int = 0
    tasks: int = Field(default=100, ge=1, le=100)
    policy: Literal['nearest_stack_v1', 'emptiest_stack_v1'] = 'nearest_stack_v1'


@app.post('/api/s2/trajectories')
def s2_trajectory(request: S2Request):
    from .s2 import make_spec, run_trajectory, save_result
    with execution():
        try:
            result = run_trajectory(make_spec(request.seed, request.policy, tasks=request.tasks))
            save_result(result, artifact_root())
            return result
        except ArtifactError as error:
            raise HTTPException(500, {'outcome': 'artifact_error', 'reason': str(error)}) from error


@app.get('/api/s2/runs/{run_id}')
def s2_result(run_id: str):
    from .s2 import read_result
    try:
        return read_result(run_id, artifact_root())
    except ArtifactError as error:
        raise HTTPException(404, str(error)) from error


@app.post('/api/s2/runs/{run_id}/replay')
def s2_replay(run_id: str):
    from .s2 import read_result, replay
    with execution():
        try:
            return replay(read_result(run_id, artifact_root()))
        except ArtifactError as error:
            raise HTTPException(422, str(error)) from error


@app.post('/api/s2/studies')
def s2_study():
    from .s2_study import evaluate_s2
    with execution():
        try:
            return evaluate_s2(artifact_root())
        except ArtifactError as error:
            raise HTTPException(500, {'outcome': 'artifact_error', 'reason': str(error)}) from error


@app.get('/api/s2/studies/{experiment_id}')
def s2_study_result(experiment_id: str):
    from .s2_study import read_study
    try:
        return read_study(experiment_id, artifact_root())
    except ArtifactError as error:
        raise HTTPException(404, str(error)) from error


class S2ComparisonRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    seeds: list[int] = Field(default_factory=lambda: [0], min_length=1, max_length=10)
    tasks: int = Field(default=100, ge=1, le=100)


@app.post('/api/s2/comparisons')
def s2_comparison(request: S2ComparisonRequest):
    """Paired trajectories per seed; use the existing evaluator."""
    from .s2_study import evaluate_s2
    seeds = request.seeds
    if len(set(seeds)) != len(seeds):
        raise HTTPException(422, 'seeds must be unique')
    with execution():
        try:
            return evaluate_s2(artifact_root(), seeds=seeds, tasks=request.tasks)
        except ArtifactError as error:
            raise HTTPException(500, {'outcome': 'artifact_error', 'reason': str(error)}) from error

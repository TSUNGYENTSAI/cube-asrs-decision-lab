"""Small immutable artifact store; no mutable replay state."""
import json
import os
from pathlib import Path
import re
import tempfile
from .domain import SCHEMA, digest, canonical
from .runner import normalized_digest


class ArtifactError(ValueError):
    pass


def validate_artifact(a):
    try:
        if a['manifest']['schema'] != SCHEMA:
            raise ArtifactError('unsupported_schema')
        payload = {k:v for k,v in a.items() if k != 'artifact_digest'}
        if digest(payload) != a['artifact_digest'] or normalized_digest(a) != a['evidence_digest']:
            raise ArtifactError('artifact_hash')
        if digest(a['manifest']['fixture']) != a['manifest']['initial_hash']:
            raise ArtifactError('initial_hash')
        previous_t = -1
        previous_revision = None
        for seq, r in enumerate(a['records']):
            if r['seq'] != seq or r['run_id'] != a['manifest']['run_id'] or r['t'] < previous_t or digest(r['snapshot']) != r['snapshot_hash']:
                raise ArtifactError('record_sequence_or_hash')
            if seq and r['pre_revision'] != previous_revision:
                raise ArtifactError('revision_continuity')
            previous_t, previous_revision = r['t'], r['post_revision']
        if not a['records'] or a['records'][-1]['kind'] != 'terminal' or a['summary']['last_trustworthy_seq'] != len(a['records'])-1 or a['records'][-1]['t'] != a['summary']['stop_t']:
            raise ArtifactError('terminal_boundary')
        previous = None
        for i in a['intervals']:
            s = a['records'][i['start_seq']]
            if s['kind'] != 'phase_start' or s['phase_id'] != i['id'] or s['t'] != i['start'] or i['due'] <= i['start'] or s['snapshot']['active']['id'] != i['id']:
                raise ArtifactError('phase_start')
            if previous and (previous['to'] != i['from'] or previous['actual_end'] != i['start']):
                raise ArtifactError('pose_continuity')
            if i['actual_end'] is not None:
                e = a['records'][i['end_seq']]
                if e['kind'] != 'phase_complete' or e['phase_id'] != i['id'] or e['t'] != i['due'] or i['actual_end'] != i['due']:
                    raise ArtifactError('phase_end')
                if e['snapshot']['robot']['xy'] != i['to']['xy'] or e['snapshot']['robot']['grip_z'] != i['to']['grip_z']:
                    raise ArtifactError('phase_pose')
            elif i is not a['intervals'][-1] or a['summary']['outcome'] == 'completed':
                raise ArtifactError('partial_interval')
            previous = i
        if a['summary']['outcome'] == 'completed':
            final = a['records'][-1]['snapshot']
            if final['ws'] != a['manifest']['target'] or final['robot']['cargo'] or final['claims'] or final['locks'] or final['active']:
                raise ArtifactError('invalid_success')
            if sum(a['summary']['duration_ms'].values()) != a['summary']['completion_ms']:
                raise ArtifactError('metric_reconciliation')
        return a
    except (KeyError, TypeError, IndexError) as error:
        raise ArtifactError('malformed_artifact') from error


def publish_json(path, value):
    """Atomic, exclusive publish. Existing IDs can never be replaced."""
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.pending-')
    except OSError as error:
        raise ArtifactError(f'artifact_error: {error}') from error
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(canonical(value))
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    except OSError as error:
        raise ArtifactError(f'artifact_error: {error}') from error
    finally:
        os.unlink(temporary)
    return path


def save_run(a, root='artifacts'):
    validate_artifact(a)
    return publish_json(Path(root) / 'runs' / f"{a['manifest']['run_id']}.json", a)


def read_run(run_id, root='artifacts'):
    if not re.fullmatch(r'[0-9a-f-]{36}', run_id):
        raise ArtifactError('invalid_run_id')
    try:
        return validate_artifact(json.loads((Path(root)/'runs'/f'{run_id}.json').read_text()))
    except (OSError, json.JSONDecodeError) as error:
        raise ArtifactError('unavailable_artifact') from error

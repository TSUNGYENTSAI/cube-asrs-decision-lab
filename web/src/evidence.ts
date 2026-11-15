import { sha256 } from "@noble/hashes/sha2.js";
export type Pose = { xy: number[]; grip_z: number };
export type Interval = {
  id: string;
  phase: string;
  purpose: string;
  bin: string;
  source: string;
  destination: string | null;
  start: number;
  due: number;
  actual_end: number | null;
  start_seq: number;
  end_seq: number | null;
  from: Pose;
  to: Pose;
  attached_bin: string | null;
  loaded: boolean;
};
export type Snapshot = {
  stacks: Record<string, string[]>;
  robot: Pose & { cargo: string | null };
  ws: string | null;
  active: Interval | null;
  claims: Record<string, unknown>;
  locks: Record<string, string>;
  revision: number;
  terminal: string | null;
};
export type RecordEntry = {
  seq: number;
  t: number;
  kind: string;
  snapshot: Snapshot | null;
  snapshot_hash: string;
  pre_revision: number | null;
  post_revision: number | null;
  phase_id?: string;
  proposal?: string;
  bin?: string;
  candidates?: {
    stack: string;
    free: number;
    distance: number;
    rank: number;
  }[];
  validation?: { accepted: boolean; reason: string };
};
export type Config = {
  id: string;
  stacks: Record<
    string,
    { rank: number; xy: number[]; capacity: number; bins: string[] }
  >;
  robot_start: number[];
  ws: number[];
  model: string;
};
export type Artifact = {
  manifest: {
    [key: string]: unknown;
    schema: string;
    run_id: string;
    target: string;
    policy: string;
    original_depth: number;
    fixture: Config;
    initial_hash: string;
    selection: unknown;
  };
  records: RecordEntry[];
  intervals: Interval[];
  summary: {
    outcome: string;
    reason: string;
    stop_t: number;
    completion_ms: number | null;
    blocker_transfers: number;
    duration_ms: Record<string, number>;
    xy_distance: Record<string, number>;
    last_trustworthy_seq: number;
    valid: boolean;
  };
  artifact_digest: string;
  evidence_digest: string;
};

function canonical(v: unknown): string {
  if (Array.isArray(v)) return "[" + v.map(canonical).join(",") + "]";
  if (v !== null && typeof v === "object")
    return (
      "{" +
      Object.entries(v)
        .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
        .map(([k, x]) => JSON.stringify(k) + ":" + canonical(x))
        .join(",") +
      "}"
    );
  return JSON.stringify(v).replace(
    /[\u007f-\uffff]/g,
    (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
  );
}
export async function hash(v: unknown) {
  return Array.from(sha256(new TextEncoder().encode(canonical(v))))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}
export async function validateArtifact(value: unknown): Promise<Artifact> {
  return validateEvidence(value, "asrs-independent-run-v1");
}
export async function validateTransientTrace(
  value: unknown,
): Promise<Artifact> {
  return validateEvidence(value, "asrs-persistent-trace-v1");
}
async function validateEvidence(
  value: unknown,
  schema: string,
): Promise<Artifact> {
  const a = value as Artifact;
  if (a?.manifest?.schema !== schema)
    throw Error("Unsupported artifact schema");
  const { artifact_digest, ...payload } = a;
  if ((await hash(payload)) !== artifact_digest)
    throw Error("Artifact hash mismatch");
  if ((await hash(a.manifest.fixture)) !== a.manifest.initial_hash)
    throw Error("Initial fixture hash mismatch");
  let prev = -1,
    revision: number | null = null;
  for (let n = 0; n < a.records.length; n++) {
    const r = a.records[n];
    if (r.seq !== n || r.t < prev || (n > 0 && r.pre_revision !== revision))
      throw Error("Broken sequence or revision");
    if ((await hash(r.snapshot)) !== r.snapshot_hash)
      throw Error("Snapshot hash mismatch");
    prev = r.t;
    revision = r.post_revision;
  }
  const last = a.records.at(-1);
  if (
    !last ||
    last.kind !== "terminal" ||
    last.seq !== a.summary.last_trustworthy_seq ||
    last.t !== a.summary.stop_t
  )
    throw Error("Missing terminal boundary");
  let previous: Interval | undefined;
  for (const i of a.intervals) {
    const s = a.records[i.start_seq];
    if (
      s?.kind !== "phase_start" ||
      s.phase_id !== i.id ||
      s.t !== i.start ||
      i.due <= i.start ||
      s.snapshot?.active?.id !== i.id
    )
      throw Error("Broken phase start");
    if (
      previous &&
      (canonical(previous.to) !== canonical(i.from) ||
        previous.actual_end !== i.start)
    )
      throw Error("Discontinuous phase pose");
    if (i.actual_end !== null) {
      const e = a.records[i.end_seq!];
      if (
        e?.kind !== "phase_complete" ||
        e.phase_id !== i.id ||
        e.t !== i.due ||
        i.actual_end !== i.due ||
        canonical(e.snapshot?.robot.xy) !== canonical(i.to.xy) ||
        e.snapshot?.robot.grip_z !== i.to.grip_z
      )
        throw Error("Broken phase completion");
    } else if (i !== a.intervals.at(-1) || a.summary.outcome === "completed")
      throw Error("Invalid partial interval");
    previous = i;
  }
  return a;
}
export function stateAt(a: Artifact, t: number, seq?: number) {
  t = Math.max(0, Math.min(t, a.summary.stop_t));
  const r =
    seq === undefined
      ? a.records.findLast((r) => r.t <= t)!
      : a.records[Math.max(0, Math.min(seq, a.records.length - 1))];
  const snapshot = r.snapshot;
  if (!snapshot) throw Error("Artifact has no trustworthy scene snapshot");
  const active = snapshot.active;
  let pose = { xy: [...snapshot.robot.xy], grip_z: snapshot.robot.grip_z };
  if (active) {
    const fraction = Math.max(
      0,
      Math.min(
        1,
        ((seq === undefined ? t : r.t) - active.start) /
          (active.due - active.start),
      ),
    );
    pose = {
      xy: active.from.xy.map((v, k) => v + (active.to.xy[k] - v) * fraction),
      grip_z:
        active.from.grip_z + (active.to.grip_z - active.from.grip_z) * fraction,
    };
  }
  return { record: r, snapshot, pose, t: seq === undefined ? t : r.t };
}

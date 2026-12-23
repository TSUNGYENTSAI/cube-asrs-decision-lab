/** Read a recorded operating day at any time. The backend has already checked its motion. */
import { hash, type Config, type Pose } from "./evidence";
import type { Scene } from "./viewer";

type Motion = {
  phase: string;
  purpose: "blocker" | "target" | "return";
  start: number;
  due: number;
  from: Pose;
  to: Pose;
};
type Row = {
  order: number;
  bin: string;
  start_ms: number;
  delivered_ms: number;
  finished_ms: number;
};
type Custody = {
  t: number;
  stacks: Record<string, string[]>;
  cargo: string | null;
  ws: string | null;
};
export type OperationTrace = {
  schema: string;
  policy_id: string;
  visible: number | null;
  scenario_hash: string;
  orders: { bin: string; release_ms: number }[];
  /** In the order in which they were served. */
  rows: Row[];
  decisions: [string, number][];
  completion_ms: number;
  final_stacks: Record<string, string[]>;
  digest: string;
  scenario: Config;
  intervals: Motion[];
  custody: Custody[];
};
export type Moment = ReturnType<OperationReplay["at"]>;

export class OperationReplay {
  trace: OperationTrace;
  private relocations: number[];

  private constructor(trace: OperationTrace) {
    this.trace = trace;
    this.relocations = trace.intervals
      .filter((m) => m.phase === "Release" && m.purpose === "blocker")
      .map((m) => m.due);
  }

  static async load(trace: OperationTrace) {
    if (trace?.schema !== "asrs-operation-result-v1")
      throw Error("不支援的軌跡格式");
    const recorded = {
      schema: trace.schema,
      policy_id: trace.policy_id,
      visible: trace.visible,
      scenario_hash: trace.scenario_hash,
      orders: trace.orders,
      rows: trace.rows,
      decisions: trace.decisions,
      completion_ms: trace.completion_ms,
      final_stacks: trace.final_stacks,
    };
    if (
      (await hash(recorded)) !== trace.digest ||
      (await hash(trace.scenario)) !== trace.scenario_hash
    )
      throw Error("軌跡內容與紀錄的 digest 不符");
    return new OperationReplay(trace);
  }

  at(t: number) {
    const { intervals, custody, orders, rows, scenario } = this.trace;
    const motion = intervals[countUntil(intervals, (m) => m.start, t) - 1];
    const moving = motion !== undefined && t < motion.due;
    let pose: Pose = motion?.to ?? { xy: scenario.robot_start, grip_z: 5 };
    if (moving) {
      const done = (t - motion.start) / (motion.due - motion.start);
      const between = (a: number, b: number) => a + (b - a) * done;
      pose = {
        xy: motion.from.xy.map((v, k) => between(v, motion.to.xy[k])),
        grip_z: between(motion.from.grip_z, motion.to.grip_z),
      };
    }
    const held = custody[countUntil(custody, (c) => c.t, t) - 1];
    const scene: Scene = {
      stacks: held.stacks,
      ws: held.ws,
      robot: { ...pose, cargo: held.cargo },
    };
    const delivered = countUntil(rows, (r) => r.delivered_ms, t);
    return {
      scene,
      pose,
      motion: moving ? motion : undefined,
      serving: rows.find((r) => r.start_ms <= t && t < r.finished_ms),
      delivered,
      waiting: countUntil(orders, (o) => o.release_ms, t) - delivered,
      relocations: countUntil(this.relocations, (due) => due, t),
      finished: t >= this.trace.completion_ms,
    };
  }
}

/** Number of entries of a time-ordered list that are not later than t. */
function countUntil<T>(entries: T[], time: (entry: T) => number, t: number) {
  let low = 0,
    high = entries.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (time(entries[middle]) <= t) low = middle + 1;
    else high = middle;
  }
  return low;
}

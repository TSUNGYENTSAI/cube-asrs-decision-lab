// Small local drafts; execution receives a detached definition, native results stay on the backend.
export type Definition = {
  schema: "asrs-experiment-definition-v2";
  mode: "independent" | "persistent";
  target: string;
  tasks: number;
  seeds: number[];
  scenario: "top-access-grid27-v1";
  case_id?: string;
  policy_seed?: number;
  treatments: (
    "nearest_stack_v1" | "emptiest_stack_v1" | "random_legal_stack_v2"
  )[];
};
export type SavedDefinition = {
  id: string;
  name: string;
  definition: Definition;
  resultUrl?: string;
};
const key = "asrs-workbench-definitions-v2";
export function readDefinitions(): SavedDefinition[] {
  const value = JSON.parse(localStorage.getItem(key) ?? "[]");
  if (!Array.isArray(value)) throw Error("本機實驗設計格式不正確。");
  return value;
}
export function saveDefinition(
  name: string,
  definition: Definition,
  resultUrl?: string,
): SavedDefinition {
  const saved = {
    id: crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`,
    name: name.trim() || "未命名實驗",
    definition: structuredClone(definition),
    resultUrl,
  };
  localStorage.setItem(key, JSON.stringify([...readDefinitions(), saved]));
  return saved;
}

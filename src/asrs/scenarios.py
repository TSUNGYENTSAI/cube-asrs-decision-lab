"""Versioned synthetic inventory/demand inputs for the fixed 3x3x4 World.

RNG: SHA-256 counter stream over canonical [version, factor, seed, counter],
big-endian 256-bit integers, rejection sampling and Fisher-Yates shuffling.
No Python random implementation or policy participates in resolution.
"""
from hashlib import sha256

from .domain import World, Rejected, canonical, digest, fixture
from .study_design import HOT

GENERATOR = 'asrs-scenario-sha256-counter-fisher-yates-v1'
OCCUPANCIES = {'O50':18, 'Reference':27, 'O86':31}
SPLITS = ('train','validation','test')


def nonnegative_int(value, name):
    if not isinstance(value,int) or isinstance(value,bool) or value < 0:
        raise Rejected(f'invalid_{name}')
    return value


class _Stream:
    def __init__(self, seed, factor):
        self.seed = nonnegative_int(seed, 'seed')
        self.factor, self.counter = factor, 0

    def below(self, n):
        limit = 2**256-(2**256 % n)
        while True:
            raw = canonical([GENERATOR,self.factor,self.seed,self.counter]).encode()
            self.counter += 1
            value = int.from_bytes(sha256(raw).digest(),'big')
            if value < limit:
                return value % n

    def shuffle(self, values):
        for i in range(len(values)-1,0,-1):
            j = self.below(i+1)
            values[i],values[j] = values[j],values[i]


def resolve_scenario(*, inventory_seed, demand_seed, occupancy='Reference', demand='uniform', tasks=100):
    nonnegative_int(inventory_seed,'inventory_seed')
    nonnegative_int(demand_seed,'demand_seed')
    nonnegative_int(tasks,'tasks')
    if not 1 <= tasks <= 1000:
        raise Rejected('invalid_tasks')
    count = OCCUPANCIES.get(occupancy) if isinstance(occupancy,str) else occupancy
    if not isinstance(count,int) or isinstance(count,bool) or not 1 <= count <= 36:
        raise Rejected('invalid_occupancy')
    if demand not in ('uniform','hotspot'):
        raise Rejected('invalid_demand_regime')
    inv = _Stream(inventory_seed,'inventory')
    bins = [f'B{i:02}' for i in range(count)]
    shuffled, slots = list(bins), list(range(36))
    inv.shuffle(shuffled)
    inv.shuffle(slots)
    # Choose capacity slots, then append in shuffled bin order. Thus both stack
    # placement and bottom-to-top depth order vary while capacity stays physical.
    scene = fixture((0,)*9)
    scene['id'] = f'random-fixed-grid-{count}-v1'
    for bin_id,slot in zip(shuffled,slots[:count]):
        scene['stacks'][f'S{slot//4}']['bins'].append(bin_id)
    World(scene)  # Fail explicitly; no retry/filter to hide invalid or hard cases.
    rng = _Stream(demand_seed,'demand')
    hot = [b for b in bins if b in HOT]
    cold = [b for b in bins if b not in HOT]
    requests = []
    for _ in range(tasks):
        if demand == 'uniform' or not cold:
            pool = bins
        else:
            pool = hot if rng.below(5) < 4 else cold
        requests.append(pool[rng.below(len(pool))])
    return {'scenario':scene, 'workload':requests,
            'provenance':{'schema':'asrs-random-scenario-v1', 'generator':GENERATOR,
                'inventory_seed':inventory_seed, 'demand_seed':demand_seed,
                'occupancy_bins':count, 'demand':demand, 'tasks':tasks,
                'inventory_mapping':'shuffle-bins-and-36-slots-append-bottom-to-top-v1',
                'demand_mapping':'uniform-index-v1' if demand == 'uniform' else 'four-of-five-hot-then-uniform-index-v1',
                'hot_bins':hot if demand == 'hotspot' else [],
                'scenario_hash':digest(scene), 'ordered_inventory_hash':digest({s:d['bins'] for s,d in scene['stacks'].items()}),
                'workload_hash':digest(requests)}}


def scenario_partition(split, count, *, start=0, occupancy='Reference', demand='uniform', tasks=100):
    """Disjoint seed namespaces as data, with no training or evaluation objective.

Index i uses pair (3*i+split_rank, 3*i+split_rank). Factor streams remain
independent. Different seeds can coincidentally resolve equal physical inputs;
we neither filter duplicates nor claim unseen geometry generalization.
"""
    if split not in SPLITS:
        raise Rejected('invalid_partition')
    nonnegative_int(count,'partition_count')
    nonnegative_int(start,'partition_start')
    resolved = []
    for i in range(start,start+count):
        seed = 3*i+SPLITS.index(split)
        value = resolve_scenario(inventory_seed=seed,demand_seed=seed,
            occupancy=occupancy,demand=demand,tasks=tasks)
        value['provenance']['partition'] = {'id':'modulo-three-seed-pairs-v1','split':split,'index':i}
        resolved.append(value)
    return resolved

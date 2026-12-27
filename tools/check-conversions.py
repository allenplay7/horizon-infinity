"""Check exact quantity gains in declarative single-material recipe circuits."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction


UNFUELED = {"crafting_shaped", "crafting_shapeless", "stonecutting"}
FUELED = {"smelting", "blasting", "smoking", "campfire_cooking"}


@dataclass(frozen=True, order=True)
class Edge:
    source: str
    target: str
    recipe: str
    package: str
    kind: str
    consumed: int
    produced: int

    @property
    def ratio(self):
        return Fraction(self.produced, self.consumed)


def witnessed_items(item_tags, uncertain):
    """Expand item tags by fixed point, so nested or cyclic tags terminate."""
    blocked = set(uncertain)
    members = {}
    parents = defaultdict(set)
    for name, terms in sorted(item_tags.items()):
        if name in blocked:
            continue
        members[name] = {term for term in terms if not term.startswith("#")}
        for term in terms:
            if term.startswith("#"):
                parents[term[1:]].add(name)
    pending = list(sorted(members))
    while pending:
        tag = pending.pop()
        for parent in sorted(parents[tag]):
            added = members[tag] - members[parent]
            if added:
                members[parent].update(added)
                pending.append(parent)
    return members


def build_edges(recipes, tags):
    for recipe in recipes:
        if recipe.kind not in UNFUELED | FUELED or recipe.components or not recipe.slots:
            continue
        slots = [
            {item for term in slot
             for item in (tags.get(term[1:], ()) if term.startswith("#") else (term,))}
            for slot in recipe.slots
        ]
        for item in set.intersection(*slots):
            yield Edge(item, recipe.output, recipe.id, recipe.package, recipe.kind,
                       len(recipe.slots), recipe.count)


def strongest(edges):
    best = {}
    for edge in sorted(edges, key=lambda edge: (edge.kind in FUELED, edge)):
        key = edge.source, edge.target
        if key not in best or edge.ratio > best[key].ratio:
            best[key] = edge
    return list(best.values())


def components(edges):
    """Yield the strongly connected item sets in a stable order."""
    forward, backward = defaultdict(set), defaultdict(set)
    for edge in edges:
        forward[edge.source].add(edge.target)
        backward[edge.target].add(edge.source)
    seen = set()
    order = []
    for item in sorted(forward.keys() | backward.keys()):
        stack = [(item, False)]
        while stack:
            current, finished = stack.pop()
            if finished:
                order.append(current)
            elif current not in seen:
                seen.add(current)
                stack.append((current, True))
                stack.extend((target, False) for target in sorted(forward[current], reverse=True))
    seen.clear()
    for item in reversed(order):
        if item in seen:
            continue
        group = set()
        stack = [item]
        while stack:
            current = stack.pop()
            if current not in seen:
                seen.add(current)
                group.add(current)
                stack.extend(backward[current])
        if len(group) > 1 or item in forward[item]:
            yield group


def witness(group, edges):
    """Max-product Bellman–Ford with unit initial quantities at every node."""
    quantity = {item: Fraction(1) for item in group}
    previous = {}
    for _ in group:
        updated = None
        for edge, ratio in edges:
            gain = quantity[edge.source] * ratio
            if gain > quantity[edge.target]:
                quantity[edge.target] = gain
                previous[edge.target] = edge
                updated = edge.target
        if updated is None:
            return None
    for _ in group:
        updated = previous[updated].source
    circuit = []
    current = updated
    while True:
        edge = previous[current]
        circuit.append(edge)
        current = edge.source
        if current == updated:
            break
    circuit.reverse()
    # Canonical rotation makes the evidence independent of the relaxations' start.
    first = min(range(len(circuit)), key=circuit.__getitem__)
    return tuple(circuit[first:] + circuit[:first])


def scan(edges):
    outgoing = defaultdict(list)
    for edge in strongest(edges):
        outgoing[edge.source].append((edge, edge.ratio))
    groups = list(components(edge for row in outgoing.values() for edge, _ in row))
    findings = []
    for group in groups:
        internal = [entry for item in sorted(group) for entry in outgoing[item]
                    if entry[0].target in group]
        circuit = witness(group, internal)
        if circuit is not None:
            findings.append(circuit)
    return len(groups), findings


def describe(circuit):
    ratio = Fraction(1)
    steps = []
    for edge in circuit:
        ratio *= edge.ratio
        steps.append({
            "input": edge.source, "output": edge.target, "recipe": edge.recipe,
            "package": edge.package, "kind": edge.kind, "consumed": edge.consumed,
            "produced": edge.produced,
        })
    assert ratio > 1, "recipe witness must have an exact positive product"
    return {"ratio": str(ratio), "fuel_required": any(e.kind in FUELED for e in circuit),
            "steps": steps}


def check(recipes, item_tags, uncertain=()):
    """Accept parsed check-economy recipes and witnessed item-tag members."""
    edges = set(build_edges(recipes, witnessed_items(item_tags, uncertain)))
    unfueled = {edge for edge in edges if edge.kind in UNFUELED}
    groups, all_findings = scan(edges)
    unfueled_groups, unfueled_findings = scan(unfueled)
    return {
        "conversion_edges": len(strongest(edges)),
        "unfueled_edges": len(strongest(unfueled)),
        "cyclic_components": groups,
        "unfueled_cyclic_components": unfueled_groups,
        "positive_gain_circuits": [describe(circuit) for circuit in
                                   sorted(set(all_findings + unfueled_findings))],
        "scope": [
            "Checks exact output-to-input quantity ratios with no circuit length limit.",
            "Each recipe step must accept the same concrete item in every consumed slot.",
            "Only supplied item-tag members are used. Uncertain tags and component-changing outputs are excluded.",
            "Reports one witness per positive strongly connected component in each of the full and unfueled graphs.",
            "Cooking witnesses require a powered or lit station. Fuel cost, mixed inputs, remainders and runtime recipes are outside this model.",
        ],
    }

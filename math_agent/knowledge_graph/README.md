# Offline Knowledge Graph

This directory contains the local capability graph used by mathematical
routing experiments. It is an index layer over existing project registries,
not a replacement for Python implementations or native tool manifests.

## Node types

- `subject`: mathematical major category;
- `subfield`: mathematical subfield;
- `goal_type`: the current mathematical task;
- `skill`: a method or stored Skill document;
- `rule`: a registered rule solver;
- `tool`: an executable native math tool.

## Build

From the repository root:

```powershell
python -m math_agent.knowledge_graph.builder
```

The command writes `graph.json` locally. It reads the taxonomy, rule solver
registry, tool manifests, and Skill documents already present in the project;
it does not access the network.

## Routing

`KnowledgeGraph.dynamic_whitelist()` returns candidate Skills, rules, and tools
for extracted subjects, subfields, goal types, and keywords. The result is only
a candidate whitelist. The existing dispatcher remains responsible for final
registration and execution checks.

After a tool call, `record_tool_result()` can update local success statistics.
Those statistics can later be persisted with `save()` and used to rank future
candidate tools.

---
name: dynamic-discrete-reasoning
description: Short behavioral nudges for controlling discrete-mathematics search; injected only after a controller identifies a concrete reasoning risk.
---

# Dynamic Discrete Reasoning

This skill is not loaded into the base Reasoner prompt. The controller may
select at most one short fragment for the next reasoning round. A fragment is
a behavioral check, not a mathematical method or a candidate answer.

## CASE_EXPLOSION
Nudge: 分支在增加，但未知没有减少；暂停加案例，检查表示能否覆盖整族情况。

## LOCAL_GLOBAL
Nudge: 局部事实可能被扩大成全局结论；标明作用域，检查最小边界、周期和重复行为。

## REPRESENTATION_REGRESSION
Nudge: 推理退回了原始细表示；保留已验证的压缩表示，除非新证据显示它丢失信息。

## STAGNATION
Nudge: 最近步骤没有减少核心未知；暂停同层展开，比较剩余答案空间的实际缩减。

## ROUTE_REOPEN
Nudge: 该路线已放弃或低价值；没有新证据或重开条件时，不要重复开启。

## EVIDENCE_OVERCLAIM
Nudge: 当前证据可能不足以支持一般结论；区分样例、工具证据和已证事实，保留范围。

## PREMATURE_CLOSURE
Nudge: 提交前仍有证明义务；先核对穷尽性、边界、计数口径和原题规模。

## DEADLINE_DRIFT
Nudge: 剩余时间不足以开新路线；只处理直接阻止答案的最高价值缺口。


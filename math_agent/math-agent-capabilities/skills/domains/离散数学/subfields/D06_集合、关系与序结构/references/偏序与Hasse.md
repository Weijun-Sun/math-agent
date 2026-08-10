# 偏序与Hasse

## 1. 这个方法解决什么

处理 partial order、poset、comparable/incomparable、Hasse diagram、cover relation、maximal/minimal、greatest/least、upper/lower bound、least upper bound、greatest lower bound。题目出现集合包含、整除、坐标逐点比较、划分 refinement、极大元极小元时调用。

Partial order 是允许不可比较的 order。Agent 不能把它自动当 total order。

## 2. Partial order 判定协议

证明 `≤` 是 partial order：

```text
Reflexive:
  for every x, x≤x.

Antisymmetric:
  if x≤y and y≤x, prove x=y.

Transitive:
  if x≤y and y≤z, prove x≤z.
```

失败时给反例：

```text
not reflexive: some x not≤x
not antisymmetric: x≠y but x≤y and y≤x
not transitive: x≤y, y≤z, but not x≤z
```

## 3. Hasse diagram 构造

Hasse diagram 是 transitive reduction，不是把所有 comparable pairs 都画出来。

流程：

1. 列出所有元素。
2. 找所有 strict comparisons `x<y`。
3. 找 cover relation：

```text
x≺y iff x<y and there is no z with x<z<y.
```

4. 只画 cover edges。
5. 小元素放下，大元素放上。
6. 不画自环，不画传递边。

如果元素很多，先找 rank function。Cover edge 通常让 rank 增加 1。

## 4. 极值概念精确区分

```text
maximal element:
  no y with x<y

minimal element:
  no y with y<x

greatest element / maximum:
  for all y, y≤x

least element / minimum:
  for all y, x≤y
```

关系：

- greatest 若存在，唯一，且是唯一 maximal。
- maximal 可以有多个，也可以没有 greatest。
- least/minimal 同理。

题库中“找极大元/极小元”的题必须按定义检查，不要只凭图顶端/底端猜。

## 5. Bounds、LUB、GLB

对子集 `S`：

```text
upper bound u:
  for all s∈S, s≤u

lower bound l:
  for all s∈S, l≤s

least upper bound lub/join:
  upper bounds 中最小的那个

greatest lower bound glb/meet:
  lower bounds 中最大的那个
```

计算协议：

1. 先列所有 upper bounds。
2. 在 upper bounds 中找 least。
3. 若没有 least，则 lub 不存在。

不要把“某个 upper bound”当成 lub。

## 6. 典型 poset 模型

### 6.1 Boolean lattice

`(P(S),⊆)`：

```text
least = ∅
greatest = S
rank(A)=|A|
cover: A≺A∪{x}
meet = intersection
join = union
```

### 6.2 Divisibility poset

正整数因子集上 `a≤b iff a|b`：

```text
meet = gcd
join = lcm
rank = total prime exponent, if within fixed divisor lattice
cover = multiply by one prime factor
```

把数写成 prime exponent vector，整除变成坐标逐点 `≤`。

### 6.3 Product poset

```text
(a,b)≤(c,d) iff a≤c and b≤d
```

可比性要求每个坐标都同向。很多二维点集题可转 product poset。

### 6.4 Partition refinement poset

先声明方向：

```text
Π finer than Σ  iff every block of Π lies inside a block of Σ.
```

方向不同会导致 meet/join 名称对调。

## 7. 高难启发

- 若 poset 来自 divisibility，立刻转 prime exponent vectors。
- 若 poset 来自 subsets，立刻转 Boolean lattice 与 rank levels。
- 若 poset 来自 intervals/coordinates，检查 product order。
- 若要证明不存在 greatest，找两个 incomparable maximal candidates，使任何 greatest 必须同时压过二者但不在集合中。
- 若要求最少链覆盖/最大反链，转 Dilworth/Sperner。
- 若有 directed cycle，则不是 partial order；若允许缩点，SCC condensation 是 DAG poset。

## 8. 输出证书

找 maximal elements：

```text
For each candidate x, show no y satisfies x<y.
For any non-candidate z, exhibit y with z<y.
Therefore exactly these elements are maximal.
```

画 Hasse：

```text
List cover pairs only.
Explain why omitted comparable pairs are transitive consequences.
```

求 lub：

```text
Show u is an upper bound.
Show every upper bound v satisfies u≤v.
Therefore u is least upper bound.
```

## 9. 常见错误

- maximal 和 greatest 混淆。
- Hasse 图画了传递边。
- Partial order 被误认为 total order。
- 整除关系放到整数集上时 antisymmetry 忘记符号问题。
- 找 upper bound 后没证明 least。
- 对空子集的 upper/lower bounds 忘记特殊性：空集的 upper bounds 是全体元素；若 poset 有 least，它是 empty set 的 lub。

## 10. Agent Router

```text
prove poset -> reflexive+antisymmetric+transitive
draw Hasse -> cover relation only
maximal/minimal -> local no larger/no smaller
greatest/least -> compare with all elements
lub/glb -> bounds then least/greatest among bounds
subset poset -> Boolean lattice tools
divisibility poset -> exponent vector/gcd/lcm
chain/antichain -> Sperner/Dilworth
```

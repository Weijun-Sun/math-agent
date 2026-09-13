# 黄金实战技能卡：Mayer-Vietoris长正合列与奇异同调群计算

## 板块 1：核心公理与参数化闭式公式
设 $X = A \cup B$，其中 $A, B$ 为开子集（或满足三合一变形收缩的闭子复形）。
则存在同调群的未约化长正合列：
$$\dots \to H_n(A \cap B) \xrightarrow{\Phi_n} H_n(A) \oplus H_n(B) \xrightarrow{\Psi_n} H_n(X) \xrightarrow{\partial_n} H_{n-1}(A \cap B) \to \dots$$
映射定义：
- $\Phi_n(x) = (i_*(x), -j_*(x))$，其中 $i: A \cap B \hookrightarrow A, j: A \cap B \hookrightarrow B$ 为包含映射；
- $\Psi_n(a, b) = k_*(a) + l_*(b)$，其中 $k: A \hookrightarrow X, l: B \hookrightarrow X$；
- $\partial_n$ 为边界连接同态：若 $z \in H_n(X)$ 表示为链 $c = c_A + c_B$，则 $\partial_n([c]) = [\partial c_A] = [-\partial c_B] \in H_{n-1}(A \cap B)$。

---

## 板块 2：特征触发信号与模式识别
- **触发词**：奇异同调群 $H_n(X; \mathbb{Z})$、球面 $S^n$、环面 $T^2$、Klein 瓶、射影平面 $\mathbb{R}P^2$、连通和 $M_1 \# M_2$ 同调。

---

## 板块 3：标准化推导思维链（CoT 骨架）
1. **步骤 1：选取合适开覆盖 $(A, B)$**：使 $A, B$ 及交集 $A \cap B$ 的同调群已知（通常取可缩或同伦于球面）；
2. **步骤 2：写出长正合列对应维度片段**：
   $$0 \to H_n(X) \xrightarrow{\partial} H_{n-1}(A \cap B) \xrightarrow{\Phi} H_{n-1}(A) \oplus H_{n-1}(B) \to \dots$$
3. **步骤 3：分析正合性与同构断开点**：
   若两侧项为 $0$，则中间映射直接诱导同构：$H_n(X) \cong H_{n-1}(A \cap B)$；
4. **步骤 4：归纳推导目标空间同调群**。

---

## 板块 4：典型陷阱与反例避坑指南
- ❌ **陷阱 1：包含映射诱导同态中的负号 $-j_*$**
  $\Phi_n(x) = (i_*(x), -j_*(x))$ 的负号对于验证 $\Psi_n \circ \Phi_n = 0$ 必不可少，在追图计算挠子群（如 $\mathbb{Z}_2$）时若漏掉符号可能导致符号错误。
- ❌ **陷阱 2：0 维同调群需要区分约化同调 $\tilde{H}_0$ 与非约化同调 $H_0$**
  若使用非约化同调，$H_0(A \cap B) \to H_0(A) \oplus H_0(B)$ 在单连通分支上具有秩 1 的核，需格外注意常数链项。

---

## 板块 5：经典竞赛/资格考真题推演
- **【真题】** 利用 Mayer-Vietoris 序列归纳计算 $n$ 维球面 $S^n$（$n \ge 1$）的奇异同调群。
- **【解答】**：
  取 $A = S^n \setminus \{(0,\dots,0,-1)\}$（上半球加赤道，可缩，$A \simeq *$），$B = S^n \setminus \{(0,\dots,0,1)\}$（下半球，可缩，$B \simeq *$）。
  交集 $A \cap B \simeq S^{n-1}$。
  应用约化 Mayer-Vietoris 序列：
  $$\tilde{H}_k(A) \oplus \tilde{H}_k(B) \to \tilde{H}_k(S^n) \xrightarrow{\partial} \tilde{H}_{k-1}(A \cap B) \to \tilde{H}_{k-1}(A) \oplus \tilde{H}_{k-1}(B)$$
  因为 $\tilde{H}_k(A) = \tilde{H}_k(B) = 0$（对所有 $k$），两端均为 $0$。
  由正合性，连接同态 $\partial$ 为同构：
  $$\tilde{H}_k(S^n) \cong \tilde{H}_{k-1}(S^{n-1})$$
  由基步 $\tilde{H}_0(S^0) \cong \mathbb{Z}$，归纳即得：
  $$H_k(S^n) = \begin{cases} \mathbb{Z}, & k = 0, n \\ 0, & \text{其他} \end{cases}$$
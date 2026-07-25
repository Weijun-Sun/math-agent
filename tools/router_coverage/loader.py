"""数据加载层：读取 Excel 知识库并加载 router 规格�?

负责�?
1. 把仓库根目录加入 ``sys.path``，保�?``import math_agent.knowledge.capabilities.router_taxonomy`` 可用�?
2. 读取 ``题目分类规则`` sheet：解析触发关键词并按 ``小类代码`` 去重合并�?
3. 读取 ``路由增强`` sheet：把 ``英文别名组`` 行的别名并入对应小类关键词池�?
4. 加载 router �?subject / subfield 规格，构建可复用�?``RouterIndex``�?
"""

from __future__ import annotations

import importlib
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Iterable

import openpyxl

# ---------------------------------------------------------------------------
# 路径处理：把仓库根目录（tools/router_coverage 的上两级）加�?sys.path�?
# ---------------------------------------------------------------------------
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# 触发关键词分隔符：全角分号、半角分号、全角逗号、半角逗号�?
_KEYWORD_SEPARATORS = "�?�?"
_SPLIT_RE = re.compile("[" + re.escape(_KEYWORD_SEPARATORS) + "]+")

# 中文（CJK）表意文字判定：范围仅取中日韩统一表意文字 \u4e00-\u9fff�?
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _cjk_count(s: str) -> int:
    """统计字符串中 CJK（\u4e00-\u9fff）字符的个数�?""
    return len(_CJK_RE.findall(s))


def _compile_pattern(pattern: str) -> "re.Pattern[str]":
    """编译 router �?pattern，消�?ASCII 与单�?CJK 子串误命中�?

    �?``|`` 拆分每个备选分支分别处理：
    * �?ASCII 分支：用单词边界包起来，仅当作为独立词出现才命中�?
      �?``complex`` �?``complexity``、``ring`` �?``turing machine``�?
    * 多字 CJK 分支（CJK 字符�?=2）：保持原样（中文复合词子串，如 ``微分`` �?``微分方程``）�?
    * 单字 CJK 分支（CJK 字符�?=1）：直接丢弃（如 ``阶``/``圆``/``域``/``环``），
      避免 ``二阶`` �?``阶``、``椭圆型`` �?``圆``、``定义域`` �?``域`` 这类误命中�?
    机制仍是 ``re.search``；若所有分支都被丢弃则退化成永不命中�?``(?!)`�?
    """
    branches = pattern.split("|")
    out: list[str] = []
    for branch in branches:
        if branch == "":
            continue
        n_cjk = _cjk_count(branch)
        if n_cjk == 0:
            # �?ASCII：单词边�?
            out.append(r"(?<![\w])(" + branch + r")(?![\w])")
        elif n_cjk >= 2:
            # 多字 CJK：保留子�?
            out.append(branch)
        else:
            # 单字 CJK：丢弃，不参与匹�?
            continue
    if not out:
        return re.compile(r"(?!)", re.IGNORECASE)
    return re.compile("|".join(out), re.IGNORECASE)

_RULE_SHEET = "题目分类规则"
_ENHANCE_SHEET = "路由增强"


# ---------------------------------------------------------------------------
# 知识库数据结�?
# ---------------------------------------------------------------------------
@dataclass
class SubcategorySpec:
    """Excel 中的一个数学小类（�?``小类代码`` 唯一）�?

    Attributes:
        code: 小类代码（唯一键，�?``DM-LOGIC``）�?
        major: 数学大类（如 ``离散数学``）�?
        name: 数学小类名称（如 ``命题逻辑与证明方法``）�?
        keywords: 去重后的原始触发关键词（保留原始大小写用于报告展示）�?
        priority: 优先级（原始字符串）�?
        source_files: 该小类出现的来源文件名列表�?
    """

    code: str
    major: str = ""
    name: str = ""
    keywords: list[str] = field(default_factory=list)
    priority: str = ""
    source_files: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Router 规格索引
# ---------------------------------------------------------------------------
@dataclass
class _SubjectEntry:
    """内部使用�?subject 规格（已编译正则）�?""

    subject: str
    labels: tuple[str, ...]
    patterns: tuple[str, ...]
    compiled: tuple[re.Pattern[str], ...]


@dataclass
class _SubfieldEntry:
    """内部使用�?subfield 规格（已编译正则）�?""

    subfield: str
    subject: str
    labels: tuple[str, ...]
    patterns: tuple[str, ...]
    compiled: tuple[re.Pattern[str], ...]


class RouterIndex:
    """�?``math_agent.knowledge.capabilities.router_taxonomy`` 的轻量封装，提供关键词匹配能力�?

    匹配规则（与任务一致）�?
    * 关键词与�?subject 的任一 label **精确相等**（忽略大小写）；�?
    * 关键词命中某 subject 的任一 **patterns** （``re.search``，忽略大小写）；�?
    * subfield 同理，但其命中映射到它所属的 subject�?

    label 的匹配策略分三种（避�?ASCII 子串误命中与单字 CJK 贪婪子串，同时保留中文复合词合法性）�?
    * **多字中文（CJK 字符�?=2�?*：按**双向子串**匹配（如 ``微分`` �?``微分方程``�?
      ``级数`` �?``幂级数`` 合法）；
    * **单字中文（CJK 字符�?=1�?*�?*不做**子串匹配，直接跳�?
      （如 ``阶`` �?``二阶PDE``、``圆`` �?``椭圆型``、``域`` �?``定义域``�?
      ``环`` �?``环`` 这类贪婪误命中被消除）；
    * **�?ASCII**：label 必须作为**独立整词**出现在关键词中（单词边界），
      �?``graph`` 命中 ``graph theory``，但 ``complex`` **�?*命中 ``complexity``�?
      ``ring`` **�?*命中 ``turing machine``、``set`` **�?*命中 ``cosets``�?

    **patterns** 同样处理：多�?CJK 备选分支保持子串；�?ASCII 备选分支加单词边界�?
    单字 CJK 备选分支直接丢弃（�?``_compile_pattern``），
    �?``complex`` �?``complexity``、``ring`` �?``turing machine``�?
    """

    def __init__(
        self,
        subjects: list[_SubjectEntry],
        subfields: list[_SubfieldEntry],
    ) -> None:
        self.subjects = subjects
        self.subfields = subfields
        self._subject_ids = [s.subject for s in subjects]

    # -- 构�?----------------------------------------------------------------
    @classmethod
    def load(cls, module_name: str = "math_agent.knowledge.capabilities.router_taxonomy") -> "RouterIndex":
        """从指定模块加�?router 规格（默�?``math_agent.knowledge.capabilities.router_taxonomy``）�?""
        rt = importlib.import_module(module_name)
        subjects = [
            _SubjectEntry(
                subject=s.subject,
                labels=tuple(s.labels),
                patterns=tuple(s.patterns),
                compiled=tuple(_compile_pattern(p) for p in s.patterns),
            )
            for s in rt.SUBJECT_SPECS
        ]
        subfields = [
            _SubfieldEntry(
                subfield=s.subfield,
                subject=s.subject,
                labels=tuple(s.labels),
                patterns=tuple(s.patterns),
                compiled=tuple(_compile_pattern(p) for p in s.patterns),
            )
            for s in rt.SUBFIELD_SPECS
        ]
        return cls(subjects, subfields)

    @classmethod
    def from_specs(
        cls,
        subjects: Iterable[dict],
        subfields: Iterable[dict] | None = None,
    ) -> "RouterIndex":
        """�?dict 规格构造（主要用于单元测试�?mock 数据）�?

        dict 形如 ``{"subject": ..., "labels": (...), "patterns": (...)}``�?
        """

        def _compile(specs: Iterable[dict]) -> list[_SubjectEntry]:
            out: list[_SubjectEntry] = []
            for d in specs:
                patterns = tuple(d.get("patterns", ()))
                out.append(
                    _SubjectEntry(
                        subject=d["subject"],
                        labels=tuple(d.get("labels", ())),
                        patterns=patterns,
                        compiled=tuple(_compile_pattern(p) for p in patterns),
                    )
                )
            return out

        subj = _compile(subjects)
        sf: list[_SubfieldEntry] = []
        if subfields is not None:
            for d in subfields:
                patterns = tuple(d.get("patterns", ()))
                sf.append(
                    _SubfieldEntry(
                        subfield=d["subfield"],
                        subject=d["subject"],
                        labels=tuple(d.get("labels", ())),
                        patterns=patterns,
                        compiled=tuple(_compile_pattern(p) for p in patterns),
                    )
                )
        return cls(subj, sf)

    # -- 查询 ----------------------------------------------------------------
    def subject_ids(self) -> list[str]:
        """返回全部 subject id 列表�?""
        return list(self._subject_ids)

    def match_keyword(self, keyword: str) -> set[str]:
        """返回命中该关键词的全�?subject 集合（可能为空）�?""
        kw = (keyword or "").strip().lower()
        if not kw:
            return set()
        hit: set[str] = set()
        for s in self.subjects:
            if self._hit(s.labels, s.compiled, kw):
                hit.add(s.subject)
        for sf in self.subfields:
            if self._hit(sf.labels, sf.compiled, kw):
                hit.add(sf.subject)
        return hit

    @staticmethod
    def _hit(labels: tuple[str, ...], compiled: tuple[re.Pattern[str], ...], kw: str) -> bool:
        """判断关键�?``kw`` 是否命中任一 label�?

        策略见类 docstring�?
        精确相等 / 多字 CJK 双向子串（单�?CJK 跳过�? ASCII 整词边界 / patterns 正则�?

        单字 CJK label（``_cjk_count(lab_l) == 1``）不做子串匹配，避免
        ``阶`` �?``二阶PDE``、``圆`` �?``椭圆型``、``域`` �?``定义域`` 这类贪婪误命中�?
        """
        for lab in labels:
            lab_l = lab.lower()
            if lab_l == kw:
                return True
            if _cjk_count(lab_l) > 0 or _cjk_count(kw) > 0:
                # 中文（含 CJK）：多字（CJK字符�?=2）保留双向子串；单字 CJK 标签跳过
                if _cjk_count(lab_l) >= 2 and (lab_l in kw or kw in lab_l):
                    return True
            else:
                # �?ASCII：label 必须作为独立词出现在关键词中（单词边界）
                if re.search(r"(?<![\w])" + re.escape(lab_l) + r"(?![\w])", kw):
                    return True
        for pat in compiled:
            if pat.search(kw):
                return True
        return False


# ---------------------------------------------------------------------------
# 关键词解�?
# ---------------------------------------------------------------------------
def parse_keywords(raw: str | None) -> list[str]:
    """把原始触发关键词字符串切分为去重后的关键词列表�?

    �?``�?�?`` 分割，去除首尾空白与空串，按小写形式去重并保留首个原始形态�?

    Args:
        raw: Excel 单元格中的原始触发关键词文本�?

    Returns:
        去重后的原始关键词列表（可能为空）�?
    """
    if not raw:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for part in _SPLIT_RE.split(str(raw)):
        token = part.strip()
        if not token:
            continue
        key = token.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(token)
    return out


def _merge_keywords(a: list[str], b: list[str]) -> list[str]:
    """合并两个关键词列表，按小写去重并保留首个原始形态与原有顺序�?""
    seen = {k.lower() for k in a}
    out = list(a)
    for kw in b:
        if kw.lower() not in seen:
            seen.add(kw.lower())
            out.append(kw)
    return out


# ---------------------------------------------------------------------------
# Excel 读取辅助
# ---------------------------------------------------------------------------
def _find_header_row(ws, anchor: str, default_row: int = 4) -> int:
    """找到包含 ``anchor`` 文本的首个数据行号（1-indexed）�?""
    for ri, row in enumerate(ws.iter_rows(min_row=1, values_only=True), start=1):
        if row and any(c is not None and anchor in str(c) for c in row):
            return ri
    return default_row


def _header_map(ws, header_row: int) -> dict[str, int]:
    """把表头行�?``列名 -> 列索引`` 映射出来�?""
    mapping: dict[str, int] = {}
    row = next(ws.iter_rows(min_row=header_row, max_row=header_row, values_only=True))
    for i, c in enumerate(row):
        if c is not None:
            name = str(c).strip()
            if name and name not in mapping:
                mapping[name] = i
    return mapping


def load_rules_from_xlsx(path: str) -> list[SubcategorySpec]:
    """读取单个 xlsx �?``题目分类规则`` sheet，返回小类规格列表�?

    表头在第 4 行（1-indexed），数据从第 5 行开始；``规则ID`` 为空的行跳过�?
    """
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    specs: list[SubcategorySpec] = []
    if _RULE_SHEET not in wb.sheetnames:
        wb.close()
        return specs

    ws = wb[_RULE_SHEET]
    header_row = _find_header_row(ws, "规则ID")
    col = _header_map(ws, header_row)
    id_idx = col.get("规则ID", 0)
    major_idx = col.get("数学大类", 2)
    name_idx = col.get("数学小类", 3)
    code_idx = col.get("小类代码", 4)
    kw_idx = col.get("触发关键�?, 5)
    prio_idx = col.get("优先�?, 1)

    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        if id_idx >= len(row) or row[id_idx] is None or str(row[id_idx]).strip() == "":
            continue
        code = "" if code_idx >= len(row) or row[code_idx] is None else str(row[code_idx]).strip()
        if not code:
            continue
        major = "" if major_idx >= len(row) or row[major_idx] is None else str(row[major_idx]).strip()
        name = "" if name_idx >= len(row) or row[name_idx] is None else str(row[name_idx]).strip()
        prio = "" if prio_idx >= len(row) or row[prio_idx] is None else str(row[prio_idx]).strip()
        raw_kw = "" if kw_idx >= len(row) or row[kw_idx] is None else str(row[kw_idx])
        specs.append(
            SubcategorySpec(
                code=code,
                major=major,
                name=name,
                keywords=parse_keywords(raw_kw),
                priority=prio,
                source_files=[os.path.basename(path)],
            )
        )
    wb.close()
    return specs


def load_aliases_from_xlsx(path: str) -> dict[str, list[str]]:
    """读取 ``路由增强`` sheet �?``英文别名组`` 行，返回 ``小类代码 -> 别名列表``�?""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out: dict[str, list[str]] = {}
    if _ENHANCE_SHEET not in wb.sheetnames:
        wb.close()
        return out

    ws = wb[_ENHANCE_SHEET]
    header_row = _find_header_row(ws, "小类代码")
    col = _header_map(ws, header_row)
    type_idx = col.get("类型", 1)
    code_idx = col.get("小类代码", 4)
    alias_idx = col.get("别名或结构特�?, 5)

    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        if type_idx >= len(row) or row[type_idx] is None:
            continue
        if "英文别名�? not in str(row[type_idx]).strip():
            continue
        if code_idx >= len(row) or row[code_idx] is None:
            continue
        code = str(row[code_idx]).strip()
        alias_raw = "" if alias_idx >= len(row) or row[alias_idx] is None else str(row[alias_idx])
        aliases = parse_keywords(alias_raw)
        if aliases:
            out.setdefault(code, []).extend(aliases)
    wb.close()
    return out


def load_knowledge_base(paths: list[str]) -> dict[str, SubcategorySpec]:
    """读取并合并多�?xlsx，返�?``小类代码 -> SubcategorySpec`` 的字典�?

    合并规则：相�?``小类代码`` 的关键词取并集（按小写去重），``数学大类`` /
    ``数学小类`` 取首个非空值，来源文件名累加�?
    """
    merged: dict[str, SubcategorySpec] = {}
    for p in paths:
        if not os.path.exists(p):
            raise FileNotFoundError(f"找不�?Excel 文件：{p}")
        rules = load_rules_from_xlsx(p)
        aliases = load_aliases_from_xlsx(p)
        for spec in rules:
            existing = merged.get(spec.code)
            if existing is None:
                merged[spec.code] = spec
            else:
                existing.keywords = _merge_keywords(existing.keywords, spec.keywords)
                if spec.major and not existing.major:
                    existing.major = spec.major
                if spec.name and not existing.name:
                    existing.name = spec.name
                existing.source_files = sorted(set(existing.source_files + spec.source_files))
        for code, als in aliases.items():
            if code in merged:
                merged[code].keywords = _merge_keywords(merged[code].keywords, als)
    return merged


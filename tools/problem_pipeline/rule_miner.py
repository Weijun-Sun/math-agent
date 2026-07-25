"""鍊欓€夎鍒欐寲鎺樻ā鍧楋細鑱氱被 鈫?缁熻楂橀鐗瑰緛 鈫?鐢熸垚 trigger/action 鈫?鎵惧弽渚?鈫?绠楃疆淇″害銆?

鍊欓€夎鍒欏彧鐢熸垚寤鸿锛坰tatus=needs_review锛夛紝缁濅笉鑷姩淇敼鐢熶骇浠ｇ爜銆?
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from tools.problem_pipeline.error_cluster import cluster_errors, compute_common_features
from tools.problem_pipeline.schemas import (
    Cluster,
    CorrectCase,
    ErrorCase,
    RouteMismatch,
    RuleCandidate,
)


# proposed_action 鏄犲皠琛細failure_type 鈫?(target_file, target_component)
_PROPOSED_ACTION_MAP: dict[str, dict[str, str]] = {
    "route_error": {
        "target_file": "math_agent/router_taxonomy.py",
        "target_component": "SubjectSpec.patterns",
    },
    "subfield_error": {
        "target_file": "math_agent/router_taxonomy.py",
        "target_component": "SubfieldSpec.patterns",
    },
    "rule_missing": {
        "target_file": "math_agent/rule_solvers.py",
        "target_component": "RULE_CATALOG",
    },
    "rule_not_triggered": {
        "target_file": "math_agent/router_taxonomy.py",
        "target_component": "SubfieldSpec.patterns",
    },
    "rule_error": {
        "target_file": "math_agent/rule_solvers.py",
        "target_component": "solver_function",
    },
    "parse_error": {
        "target_file": "math_agent/router_taxonomy.py",
        "target_component": "SubjectSpec.patterns",
    },
    "model_reasoning_error": {
        "target_file": "user_agent.py",
        "target_component": "policy_call",
    },
    "verify_error": {
        "target_file": "user_agent.py",
        "target_component": "verifier_call",
    },
    "extract_error": {
        "target_file": "math_agent/answer_check.py",
        "target_component": "extract_answer",
    },
    "format_error": {
        "target_file": "math_agent/answer_check.py",
        "target_component": "normalize_text",
    },
    "data_error": {
        "target_file": "data/",
        "target_component": "pipeline",
    },
    "runtime_error": {
        "target_file": "math_agent/",
        "target_component": "error_handling",
    },
}

# 杩涘叆闂ㄦ
_MIN_SUPPORT: int = 3
_MIN_CONFIDENCE: float = 0.5
_MAX_CONFIDENCE: float = 0.95
# 璺敱淇″彿绋€鐤忥紙绛旀姝ｇ‘棰樻湰灏卞皯锛夛紝鏀寔搴﹂槇鍊间綆浜庢櫘閫氶敊璇殑 3
_MIN_ROUTE_SUPPORT: int = 2


def generate_trigger(cluster_subfield: str, failure_type: str,
                     common_features: dict[str, Any]) -> str:
    """鏍规嵁鑱氱被鐗瑰緛鐢熸垚鍙▼搴忓寲鍒ゅ畾鐨勮Е鍙戞潯浠舵弿杩般€?

    鍙傛暟:
        cluster_subfield: 鑱氱被鐨勫瓙棰嗗煙
        failure_type: 閿欒绫诲瀷
        common_features: 鍏卞悓鐗瑰緛 dict

    杩斿洖:
        瑙﹀彂鏉′欢鎻忚堪瀛楃涓?
    """
    common_route = common_features.get("common_route_subfield", "")
    common_rule = common_features.get("common_rule_name", "")
    keyword_freq = common_features.get("keyword_frequency", {})

    # 鍙栭鐜囨渶楂樼殑鍏抽敭璇?
    top_keywords: list[str] = []
    if keyword_freq:
        sorted_keywords = sorted(keyword_freq.items(), key=lambda x: x[1], reverse=True)
        top_keywords = [k for k, v in sorted_keywords if v >= 2][:5]

    parts: list[str] = []
    if failure_type == "subfield_error" and common_route:
        parts.append(f"棰樼洰璺敱鍒?{common_route} 浣嗗簲灞炰簬 {cluster_subfield}")
    elif failure_type == "route_error" and common_route:
        parts.append(f"鍦?{cluster_subfield} 棰嗗煙棰樼洰澶х被璺敱閿欒锛堣矾鐢卞埌 {common_route}锛?)
    elif failure_type == "rule_missing":
        parts.append(f"瀛愰鍩?{cluster_subfield} 缂哄皯瑙勫垯瀹氫箟")
    elif failure_type == "rule_not_triggered" and common_rule:
        parts.append(f"瑙勫垯 {common_rule} 鍥?pattern 涓嶅尮閰嶆湭琚Е鍙?)
    elif failure_type == "rule_error" and common_rule:
        parts.append(f"瑙勫垯 {common_rule} 璁＄畻缁撴灉閿欒")
    elif failure_type == "parse_error":
        parts.append(f"棰樼洰瑙ｆ瀽澶辫触锛宲roblem_type 鍚?unknown")
    elif failure_type == "extract_error":
        parts.append("绛旀鎶藉彇澶辫触锛屾纭瓟妗堝湪鏂囨湰涓絾鏈鎶藉彇")
    elif failure_type == "format_error":
        parts.append("绛旀鏍煎紡涓嶅尮閰嶏紙浠呮牸寮忓樊寮傦級")
    elif failure_type == "verify_error":
        parts.append("楠岃瘉鍣ㄥ垽鏂笌瀹為檯绛旀姝ｇ‘鎬х煕鐩?)
    elif failure_type == "model_reasoning_error":
        parts.append(f"LLM 鍦?{cluster_subfield} 鎺ㄧ悊閿欒")
    else:
        parts.append(f"鍦?{cluster_subfield} 棰嗗煙鍑虹幇 {failure_type}")

    if top_keywords:
        parts.append(f"锛堝叧閿瘝: {', '.join(top_keywords)}锛?)

    return " ".join(parts)


def generate_proposed_action(failure_type: str, scope: str) -> dict[str, str]:
    """鏍规嵁 failure_type 浠庢槧灏勮〃鐢熸垚 proposed_action銆?

    鍙傛暟:
        failure_type: 閿欒绫诲瀷
        scope: 瑙勫垯浣滅敤鑼冨洿锛堥€氬父鏄?subfield锛?

    杩斿洖:
        鍖呭惈 target_file 鍜?target_component 鐨?dict
    """
    action = _PROPOSED_ACTION_MAP.get(failure_type, {
        "target_file": "math_agent/",
        "target_component": "general",
    })
    # 娣辨嫹璐濋伩鍏嶄慨鏀规槧灏勮〃
    return {
        "target_file": action["target_file"],
        "target_component": action["target_component"],
        "scope": scope,
    }


def find_counterexamples(
    trigger_keywords: list[str],
    failure_type: str,
    scope: str,
    correct_cases: list[CorrectCase],
) -> list[str]:
    """鍦ㄥ巻鍙叉纭涓壘鍙嶄緥銆?

    濡傛灉姝ｇ‘妗堜緥涓瓨鍦ㄦ弧瓒宠Е鍙戞潯浠朵絾绛旀姝ｇ‘鐨勯锛屽嵆涓哄弽渚嬨€?

    鍙傛暟:
        trigger_keywords: 瑙﹀彂鏉′欢鍏抽敭璇?
        failure_type: 閿欒绫诲瀷
        scope: 瑙勫垯浣滅敤鑼冨洿
        correct_cases: 鍘嗗彶姝ｇ‘妗堜緥

    杩斿洖:
        鍙嶄緥鐨?problem_id 鍒楄〃
    """
    counterexamples: list[str] = []
    for cc in correct_cases:
        # 妫€鏌ユ槸鍚﹀湪鍚屼竴 scope锛坰ubfield锛変腑
        if cc.subfield != scope:
            continue

        # 妫€鏌ユ槸鍚︽弧瓒宠Е鍙戞潯浠讹紙鍏抽敭璇嶅尮閰嶏級
        # 濡傛灉姝ｇ‘妗堜緥鍦ㄥ悓涓€瀛愰鍩熶笖鍖呭惈瑙﹀彂鍏抽敭璇嶏紝璇存槑瑙﹀彂鏉′欢涓嶅绮剧‘
        problem_lower = cc.problem.lower()
        matched_any = any(kw.lower() in problem_lower for kw in trigger_keywords)
        if matched_any:
            counterexamples.append(cc.problem_id)
            if len(counterexamples) >= 5:
                break  # 鏈€澶氭壘 5 涓弽渚?

    return counterexamples


def compute_rule_confidence(
    support: int,
    counterexample_count: int,
    avg_case_confidence: float,
) -> float:
    """璁＄畻鍊欓€夎鍒欑殑缃俊搴︺€?

    鍏紡: confidence = (support / (support + counterexample_count)) * avg_case_confidence
    鎴柇鍒?[0, _MAX_CONFIDENCE]銆?

    鍙傛暟:
        support: 鏀寔妗堜緥鏁?
        counterexample_count: 鍙嶄緥鏁?
        avg_case_confidence: 妗堜緥骞冲潎缃俊搴?

    杩斿洖:
        瑙勫垯缃俊搴?[0, 0.95]
    """
    if support == 0:
        return 0.0
    precision = support / (support + counterexample_count)
    confidence = precision * avg_case_confidence
    return min(confidence, _MAX_CONFIDENCE)


def mine_rules(
    error_cases: list[ErrorCase],
    correct_cases: list[CorrectCase],
    route_mismatches: list[RouteMismatch] | None = None,
) -> list[RuleCandidate]:
    """涓诲叆鍙ｏ細浠庨敊璇渚嬫寲鎺樺€欓€夎鍒欍€?

    娴佺▼:
    1. 瀵?error_cases 鑱氱被
    2. 瀵规瘡涓仛绫荤粺璁￠珮棰戠壒寰?
    3. 鐢熸垚 trigger 鍜?proposed_action
    4. 鍦?correct_cases 涓壘鍙嶄緥
    5. 璁＄畻缃俊搴?
    6. 闂ㄦ妫€鏌ワ紙support >= 3, confidence >= 0.5锛?
    7. 杈撳嚭 status=needs_review 鐨?RuleCandidate

    姝ゅ锛岃嫢瀛樺湪 route_mismatches锛堢瓟妗堟纭絾 router 璇矾鐢辩殑淇″彿锛夛紝鍒欑嫭绔?
    鑱氬悎涓?router 鏀硅繘鍊欓€夎鍒欙紙failure_type="route_mismatch"锛夛紝涓庢敮鎸佸害闃堝€?
    _MIN_ROUTE_SUPPORT 鍒ゅ畾锛屽嵆浣?error_cases 涓虹┖涔熻兘浜у嚭鍊欓€夈€?

    鍙傛暟:
        error_cases: 閿欒妗堜緥鍒楄〃
        correct_cases: 姝ｇ‘妗堜緥鍒楄〃锛堢敤浜庢壘鍙嶄緥锛?
        route_mismatches: 銆岀瓟妗堟纭絾璺敱閿欍€嶄俊鍙峰垪琛紙鍙€夛級

    杩斿洖:
        RuleCandidate 鍒楄〃
    """
    candidates: list[RuleCandidate] = []
    # rule_seq 鍦ㄨ矾鐢卞垎鏀笌閿欒鍒嗘敮闂村叡鐢紝閬垮厤 rule_id 鍐茬獊
    rule_seq = 0

    # ============================================================
    # 璺敱鍒嗘敮锛氳仛鍚?route_mismatch 淇″彿锛堢嫭绔嬩簬 error-case 鑱氱被璺緞锛?
    # ============================================================
    if route_mismatches:
        # 鎸?(expected_subject, route_subject) 鍒嗙粍
        groups: dict[tuple[str, str], list[RouteMismatch]] = defaultdict(list)
        for m in route_mismatches:
            groups[(m.expected_subject, m.route_subject)].append(m)

        for (expected_subject, route_subject), members in groups.items():
            if len(members) < _MIN_ROUTE_SUPPORT:
                continue

            member_count = len(members)
            scope = expected_subject or "general"

            trigger = (
                f"{member_count} 涓?{expected_subject or '鏈煡澶х被'} 绫婚琚敊璇矾鐢卞埌 "
                f"{route_subject}锛堢瓟妗堟纭絾璺敱閿欙級"
            )
            if expected_subject == "general":
                trigger += "锛屽缓璁‘璁ゆ槸鍚﹂渶鍦?router_taxonomy.py 鏂板 subject 瑕嗙洊璇ヤ腑鏂囧ぇ绫?
            else:
                trigger += f"锛屽缓璁负 {expected_subject} 鍦?SubjectSpec.patterns 涓柊澧?鎵╁厖鍏抽敭璇?

            proposed_action = {
                "target_file": "math_agent/router_taxonomy.py",
                "target_component": "SubjectSpec.patterns",
                "scope": scope,
            }
            confidence = round(min(0.9, 0.4 + 0.1 * member_count), 4)

            rule_seq += 1
            rule_id = f"route_{expected_subject or 'general'}_{route_subject}_{rule_seq:03d}"

            candidates.append(RuleCandidate(
                rule_id=rule_id,
                scope=scope,
                failure_type="route_mismatch",
                trigger=trigger,
                proposed_action=proposed_action,
                supporting_cases=[m.problem_id for m in members],
                counterexamples=[],
                support=member_count,
                confidence=confidence,
                status="needs_review",
            ))

    # 鏃犻敊璇渚嬫椂锛屼粎浜у嚭璺敱鍊欓€夎鍒欙紙鑻ユ湁锛?
    if not error_cases:
        candidates.sort(key=lambda r: r.confidence, reverse=True)
        return candidates

    # 1. 鑱氱被
    clusters = cluster_errors(error_cases)

    # 濡傛灉鑱氱被鍚庝粛鏈変笉瓒?2 浜虹殑鍗曢锛岄檷绾т负鎸?(subfield, failure_type) 鍒嗙粍
    if not clusters:
        # 闄嶇骇澶勭悊锛氫笉鎸夋寚绾?hash锛岀洿鎺ユ寜 subfield + failure_type 鑱?
        groups: dict[tuple[str, str], list[ErrorCase]] = defaultdict(list)
        for ec in error_cases:
            groups[(ec.subfield, ec.failure_type)].append(ec)

        for (subfield, failure_type), members in groups.items():
            if len(members) < 1:
                continue
            common_features = compute_common_features(members)
            fp_hash = f"fallback_{subfield}_{failure_type}"
            clusters.append(Cluster(
                cluster_id=f"{subfield}_{failure_type}_{fp_hash[:8]}",
                subfield=subfield,
                failure_type=failure_type,
                members=[m.problem_id for m in members],
                member_count=len(members),
                common_features=common_features,
                fingerprint_hash=fp_hash,
            ))

    for cluster in clusters:
        # 2. 闂ㄦ妫€鏌ワ細support >= 3
        support = cluster.member_count
        if support < _MIN_SUPPORT:
            continue

        scope = cluster.subfield
        failure_type = cluster.failure_type
        common_features = cluster.common_features

        # 3. 鐢熸垚 trigger
        trigger = generate_trigger(scope, failure_type, common_features)

        # 4. 鐢熸垚 proposed_action
        proposed_action = generate_proposed_action(failure_type, scope)

        # 5. 鎵惧弽渚?
        keyword_freq = common_features.get("keyword_frequency", {})
        trigger_keywords = list(keyword_freq.keys()) if keyword_freq else [scope]
        counterexamples = find_counterexamples(
            trigger_keywords, failure_type, scope, correct_cases,
        )

        # 6. 璁＄畻缃俊搴?
        avg_confidence = common_features.get("avg_confidence", 0.5)
        confidence = compute_rule_confidence(
            support, len(counterexamples), avg_confidence,
        )

        # 7. 闂ㄦ妫€鏌ワ細confidence >= 0.5
        if confidence < _MIN_CONFIDENCE:
            continue

        # 鐢熸垚 rule_id
        rule_seq += 1
        rule_id = f"{scope}_{failure_type}_{rule_seq:03d}"

        candidates.append(RuleCandidate(
            rule_id=rule_id,
            scope=scope,
            failure_type=failure_type,
            trigger=trigger,
            proposed_action=proposed_action,
            supporting_cases=cluster.members,
            counterexamples=counterexamples,
            support=support,
            confidence=round(confidence, 4),
            status="needs_review",
        ))

    # 鎸?confidence 闄嶅簭鎺掑垪
    candidates.sort(key=lambda r: r.confidence, reverse=True)
    return candidates


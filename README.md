# Challenge Cup 2026 鏁板鎺ㄧ悊鏅鸿兘浣?

鏈」鐩槸闈㈠悜鏁板绔炶禌棰樼殑宸ュ叿澧炲己鎺ㄧ悊鏅鸿兘浣撱€傚綋鍓嶅湪绾跨畻娉曚负
`Intern`锛屼富閾剧敱纭畾鎬?Harness 绠＄悊锛孡LM 璐熻矗鎻愬嚭璁″垝銆佸眬閮ㄦ帹鐞嗗拰
鍊欓€夌粨鏋滐紝宸ュ叿璐熻矗鍙墽琛岃绠楋紝鏈€缁堢瓟妗堢敱缁熶竴绛旀鏁寸悊妯″潡杈撳嚭銆?

## 鍙傝禌鎺ュ彛

姣旇禌骞冲彴鍥哄畾浠庢牴鐩綍瀵煎叆 `ReasoningAgent`锛?

```python
from user_agent import ReasoningAgent

agent = ReasoningAgent(client=official_client)
result = agent.solve(problem, metadata)
```

鍏ュ彛蹇呴』淇濇寔浠ヤ笅濂戠害锛?

```python
def __init__(self, client, *args, **kwargs): ...
def solve(self, problem: str, metadata: dict) -> dict: ...
```

杩斿洖鍊艰嚦灏戝寘鍚潪绌哄瓧绗︿覆 `final_response`锛?

```python
{
    "final_response": "鏈€缁堢瓟妗?,
    "trace": [],
}
```

骞冲彴娉ㄥ叆 `client`锛屼唬鐮佷笉纭紪鐮?API Key锛屼篃涓嶈鍙栨爣鍑嗙瓟妗堟垨 Judger 鏁版嵁銆?
`metadata` 鍙綔涓洪鐩厓淇℃伅浣跨敤锛屼笉鑳戒緷璧栭鐩墽琛岄『搴忋€傛墍鏈夎繑鍥炲唴瀹瑰繀椤昏兘琚?
JSON 搴忓垪鍖栵紝`trace` 涓笉寰楀啓鍏ュ瘑閽ャ€佷护鐗屾垨闅愮淇℃伅銆?

## 瀹夎

寤鸿浣跨敤 Python 3.10 鎴栨洿楂樼増鏈細

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

鏈湴杩愯闇€瑕佸湪椤圭洰鏍圭洰褰曞垱寤?`.env`锛屾垨鐩存帴璁剧疆鐜鍙橀噺锛?

```text
INTERN_API_KEY=your_api_key
INTERN_BASE_URL=https://chat.intern-ai.org.cn/api/v1/
INTERN_MODEL=Intern-S2-Preview-397B
```

`.env` 宸茶 Git 蹇界暐銆傛瘮璧涘钩鍙颁細娉ㄥ叆瀹樻柟 Client 鏃讹紝涓嶉渶瑕佸湪浠ｇ爜涓厤缃瘑閽ャ€?

## 姹傝В鏋舵瀯

褰撳墠涓绘祦绋嬫槸锛?

```text
Problem
  -> Extract 鏉′欢銆佸彉閲忋€佺‖绾︽潫鍜岀洰鏍?
  -> Route 鑳藉姏璺敱
  -> Planner 鎸変節瀛楁 subproblems JSON 鐢熸垚鍊欓€夊瓙闂
  -> Solve Graph 绠＄悊褰撳墠 Step銆丄rtifact銆丗act 鍜屽け璐ヨ褰?
  -> Controller 閫夋嫨鍔ㄤ綔
  -> Tool Dispatcher 鏍￠獙骞舵墽琛屽伐鍏?
  -> Step Artifact
  -> 纭畾鎬ч潪绌哄拰鍗忚妫€鏌?
  -> Fact/Working Result
  -> 鎵€鏈夎鍒掓楠ゅ畬鏁存€ф鏌?
  -> Final Candidate
  -> Answer Formatter
  -> final_response
```

Planner 鍙礋璐ｆ妸棰樼洰鎷嗘垚鑷寘鍚€佸彲楠岃瘉鐨勫瓙闂锛屼笉鐩存帴鍐冲畾鏁板浜嬪疄銆傚叏閮ㄦ楠よ鍒?
瀹炵幇闆嗕腑鍦?`agents/planner_agent.py`锛屾ā鍨嬪彧鍏佽杈撳嚭 `id`銆乣task`銆乣depends_on`銆?
`objective`銆乣deliverable`銆乣forbidden_scope`銆乣success_criteria`銆?
`allow_final_answer`銆乣output_format` 涔濅釜瀛楁銆傝鍒掔粡杩囩‘瀹氭€?JSON銆佸瓧娈点€佺紪鍙枫€佷緷璧栧拰
瓒婃潈鑼冨洿妫€鏌ワ紱涓棿瀛愰棶棰樼粨鏋滀繚鐣欏師鏂囷紝鍙湁鏈€缁堟暣浣撶瓟妗堢粡杩囩瓟妗堟暣鐞?LLM銆?

褰撳墠鎵€鏈夐鍨嬬粺涓€璧伴€氱敤宸ヤ綔娴侊紱璇佹槑涓撶敤宸ヤ綔娴佹殏鏈帴鍏ャ€傝鍒掑瓙闂涓嶅啀淇濆瓨
`task_type`銆佹牴鐩爣鎴栦箟鍔＄瓑鏃у瓧娈碉紝涔熶笉澶嶅埗 `conditions` 鍜?`hard_constraints`銆?
灞€閮ㄦ眰瑙ｅ櫒鐩存帴璇诲彇褰撳墠瀛愰棶棰樼殑涔濆瓧娈靛绾︺€侀鎰忔娊鍙栫粨鏋滐紝浠ュ強 `depends_on` 鎸囧悜鐨?
宸查獙璇佸墠缃簨瀹炪€?

## Solve Graph

姹傝В鍥剧敱 Harness 缁存姢锛屾槸杩愯鏃剁殑鍞竴鐘舵€佹潵婧愶細

- 宸插畬鎴愮殑 Step 鍜屽彲闈?Fact 鍦ㄥ眬閮ㄥ洖婊氭椂淇濈暀銆?
- 宸ュ叿杩斿洖棣栧厛褰㈡垚 Artifact锛屼笉鑳藉洜涓哄伐鍏疯皟鐢ㄦ垚鍔熷氨鐩存帴鎴愪负 Fact銆?
- 鍙湁褰撳墠鏈夋晥 Artifact 鍙備笌褰撳墠 Step 鐨勫悗缁鐞嗭紝鏃ц妭鐐逛細褰掓。鎴栨爣璁版浛浠ｃ€?
- 杩愯閿欒涓嶄細淇敼鏁板浜嬪疄锛屼篃涓嶄細鐩存帴瑙﹀彂鏁板閲嶈鍒掋€?
- 澶辫触鏂规硶銆佸弽渚嬪拰澶辫触鍘熷洜鍐欏叆澶辫触璁板綍锛屽悗缁噸瑙勫垝浠庢渶杩戝彲闈犲墠缂€缁х画銆?
- 杩炵画娌℃湁鐘舵€佽繘灞曟椂鍋滄閲嶅璋冪敤锛岄伩鍏嶆寰幆銆?

璇︾粏璁捐瑙侊細

- `math_agent/agent_algorithms/openai_math/SOLVE_GRAPH_V1.md`
- `math_agent/agent_algorithms/openai_math/reasoning/TOOL_TRANSACTION_V1.md`

## 宸ュ叿涓庝唬鐮佸姪鎵?

`solve_code_agent` 灏嗕竴涓眬閮ㄦ暟瀛︿换鍔′氦缁?Reasoning Controller锛涘綋浠诲姟闇€瑕佹湁闄愯绠楁椂锛?
Helper 鍦ㄧ鏈変笂涓嬫枃涓皟鐢?`solve_code_agent`銆備富閾惧彧娉ㄥ唽杩欎袱涓ā鍨嬭緟鍔╁伐鍏枫€?

浠ｇ爜鍔╂墜閾捐矾涓猴細

```text
Main Controller Tool Call
  -> Code Intent v1
  -> Code LLM 鐢熸垚 Python
  -> Harness 涓存椂鐩綍鎵ц
  -> stdout 缁勮 Code Result v1
  -> Helper 娑堣垂缁撴灉
  -> Candidate Artifact
```

浠ｇ爜鍔╂墜閫傚悎鏈夐檺鏋氫妇銆佺粍鍚堣鏁般€佸瓙闆嗗拰鐘舵€?DP銆佸浘鎼滅储銆佸尮閰嶃€佺綉缁滄祦銆佽矾寰勩€?
杩為€氭€с€佹鎷?鍝堝瘑椤挎悳绱€佸浘鐫€鑹层€佺敓鎴愭爲銆侀€掓帹銆佹鐜囪绠椼€佺煩闃佃绠椼€佸弽渚嬫悳绱€?
灏忚妯￠獙璇佷互鍙婂ぇ鏁存暟鍜岀鍙锋暟鍊艰绠楃瓑銆備笂杩扮被鍒槸甯歌绀轰緥锛屼笉鏄兘鍔涚櫧鍚嶅崟銆?
浠ｇ爜鍔╂墜鍙互閫夋嫨鍚堥€傜畻娉曪紝浣嗕笉鑳借ˉ閫犻鐩潯浠躲€佹暟瀛︽ā鍨嬫垨缂哄け鏁版嵁锛屼篃涓嶈兘鏇夸唬
涓€鑸瘉鏄庛€?

浠ｇ爜鍦ㄤ复鏃剁洰褰曚腑浠?`python -I` 鎵ц锛屽苟缁忚繃 AST 鍩虹瀹夊叏妫€鏌ュ拰瓒呮椂闄愬埗銆傝鏈哄埗
閫傚悎姣旇禌鍐呯殑鍙楁帶鏁板璁＄畻锛屼笉绛夊悓浜庡鍣ㄦ垨鎿嶄綔绯荤粺绾у己闅旂銆?

## 鏈湴娴嬭瘯

杩愯鍏ㄩ儴绂荤嚎娴嬭瘯锛?

```powershell
pytest -q
python -m compileall -q math_agent
git diff --check
```

浣跨敤鏈湴鎵归噺杩愯鍣ㄦ祴璇曟暟鎹泦锛?

```powershell
python main.py `
  --input_file "data\test\math_kb_8.4.jsonl" `
  --output_dir "outputs\math_kb_test"
```

鍙祴璇曞墠浜旈锛?

```powershell
python main.py --input_file "data\test\math_kb_8.4.jsonl" `
  --output_dir "outputs\front5" `
  --only_idx 0 --only_idx 1 --only_idx 2 --only_idx 3 --only_idx 4
```

姣忛亾棰樼殑缁撴灉鍜屼簨浠舵棩蹇椾繚瀛樺湪杈撳嚭鐩綍涓€傞噸鐐规煡鐪嬶細

- `final_response` 鏄惁闈炵┖涓斾笉鏄?`UNKNOWN`锛?
- `action_proposed` 鍚庢槸鍚︽湁鍚堟硶鎵ц鎴栨槑纭殑 `action_rejected`锛?
- `tools_executed` 鏄惁鍖呭惈瀹屾暣鍙傛暟銆佷簨鍔?ID 鍜?Artifact ID锛?
- 宸ュ叿鎴愬姛鍚庢槸鍚︿骇鐢?Artifact 骞惰繘鍏ヤ笅涓€杞笂涓嬫枃锛?
- 鎵€鏈夎鍒掓楠ゆ槸鍚﹀畬鎴愪笖閮芥湁鍙敤 Artifact锛岄殢鍚庢槸鍚﹁繘鍏?`finalized`銆?

## 鐩綍璇存槑

```text
user_agent.py                         姣旇禌鍥哄畾鍏ュ彛
main.py                               鏈湴鎵归噺杩愯鍣?
llm_client.py                         鏈湴 Intern 璋冭瘯 Client
math_agent/agent_algorithms/openai_math/ 褰撳墠鍦ㄧ嚎绠楁硶
math_agent/agent_algorithms/openai_math/reasoning/                   宸ュ叿鍔ㄤ綔鍗忚涓庣姸鎬佷簨鍔?
math_agent/agent_algorithms/openai_math/agents/                 Helper銆丆ode Agent 涓庢ā鍨嬪伐鍏疯皟搴?
math_agent/agent_algorithms/state.py      主链状态与轻量数据结构
math_agent/agent_algorithms/agents/model_response.py  官方模型响应适配
math_agent/math-agent-capabilities/   褰撳墠鏁板鑳藉姏鍗′笌鏂规硶鍗″簱
tests/                                绂荤嚎娴嬭瘯
scripts/                              鐪熷疄 API 鍜屼笓椤瑰疄楠岃剼鏈?
data/                                 娴嬭瘯鏁版嵁
outputs/                              鏈湴杩愯浜х墿锛屼笉鎻愪氦鍒颁粨搴?
```

姝ｅ紡骞冲彴鍙姹傛牴鐩綍鐨?`user_agent.py` 鍜屽浐瀹?`ReasoningAgent`/`solve` 鎺ュ彛锛涘叾浣?
宸ョ▼妯″潡鍙互鑷敱璋冩暣锛屼絾蹇呴』浣跨敤鐩稿璺緞锛屼笉寰椾緷璧栨湰鏈虹粷瀵硅矾寰勩€?


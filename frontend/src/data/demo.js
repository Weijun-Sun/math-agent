export const demoResult = {
  status: 'success',
  rounds: 3,
  final_response: `设 n^2 + 3n + 2 = m^2，其中 n 为正整数。因式分解得\n\n(n + 1)(n + 2) = m^2。\n\n相邻的两个正整数互质。若它们的乘积是完全平方数，则两个因子都必须是完全平方数。因此 n + 1 与 n + 2 应当同时为完全平方数。但两个相邻的正整数不可能同时为完全平方数，矛盾。\n\n所以不存在满足题设条件的正整数 n。`,
  proof_state: {
    ready_for_final_answer: true,
    current_obligation: 'DONE',
    confirmed: [
      { claim: '(n + 1)(n + 2) = m^2。' },
      { claim: '不存在满足题设条件的正整数 n。' },
    ],
  },
  proof_state_ready: true,
  latest_coverage_check: { status: 'sufficient', reason: '当前材料覆盖因式分解、互质性、矛盾和结论闭合。' },
};

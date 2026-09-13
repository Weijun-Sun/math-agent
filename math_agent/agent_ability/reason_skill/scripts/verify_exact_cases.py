#!/usr/bin/env python3
"""Deterministic checks for the finite/numerical corrections in the audit."""
import math


def q18_digit_dp():
    total = 0
    for length in range(1, 17):
        dp = [0, 0, 0]
        for digit in (1, 2, 8):
            dp[digit % 3] += 1
        for _ in range(1, length):
            nxt = [0, 0, 0]
            for residue, count in enumerate(dp):
                for digit in (0, 1, 2, 8):
                    nxt[(residue + digit) % 3] += count
            dp = nxt
        total += dp[0]
    assert total == 1_431_655_764


def q49_cyclic_latin_rows():
    rows = [[(c + shift) % 16 + 1 for c in range(16)] for shift in range(16)]
    assert all(len({rows[r][c] for r in range(16)}) == 16 for c in range(16))
    for r in range(16):
        for s in range(r + 1, 16):
            assert any(abs(rows[r][c] - rows[s][c]) >= 2 for c in range(16))


def q54_zero_good_starts():
    board = [[78 * r + c + 1 for c in range(78)] for r in range(78)]
    starts = 0
    for r in range(1, 78, 2):  # one-based even rows
        for c in range(1, 78, 2):  # one-based even columns
            v = board[r][c]
            nbrs = [board[nr][nc] for nr, nc in ((r-1,c),(r+1,c),(r,c-1),(r,c+1))
                     if 0 <= nr < 78 and 0 <= nc < 78]
            starts += all(v < x for x in nbrs)
    assert starts == 0


def q60_independence_polynomial():
    coeff = [math.comb(16-k, k) for k in range(9)]
    assert coeff == [1, 15, 91, 286, 495, 462, 210, 36, 1]


def q62_coordinate_check():
    rad = math.pi / 180
    c50 = math.cos(50 * rad)
    y = (c50*c50, c50*math.sin(50*rad))
    z = (1.0, 0.0)

    def intersect(theta):
        u = (math.cos(theta*rad), math.sin(theta*rad))
        vx, vy = z[0]-y[0], z[1]-y[1]
        det = -u[0]*vy + u[1]*vx
        t = (-y[0]*vy + y[1]*vx) / det
        return (t*u[0], t*u[1])

    p, q = intersect(10), intersect(40)
    dist = lambda a,b: math.hypot(a[0]-b[0], a[1]-b[1])
    assert abs(2*dist(y,q)/dist(z,p) - 1) < 1e-12


def q70_perpendicular_diagonals():
    # One diagonal is split at 1/2; vary the split t of the other diagonal.
    def perimeter(t):
        return 2*math.hypot(0.5, t) + 2*math.hypot(0.5, 1-t)
    lo, hi = 0.0, 0.5
    assert perimeter(lo) > 3 > perimeter(hi)
    for _ in range(100):
        mid = (lo + hi) / 2
        if perimeter(mid) > 3:
            lo = mid
        else:
            hi = mid
    assert abs(perimeter((lo+hi)/2) - 3) < 1e-12
    assert abs(0.5 * 1 * 1 * math.sin(math.pi/2) - 0.5) < 1e-12


def odd_part(n):
    while n % 2 == 0:
        n //= 2
    return n


def q76_residue_classification_search():
    def claimed(u):
        if u % 2 == 0:
            return u % 16 in {0, 4, 6, 10, 14} or u % 32 == 8
        return (u % 8 == 1 or u % 32 == 19 or
                (u % 4 == 3 and odd_part(u+1) % 4 == 3))
    for u in range(1, 257):
        found = any(all((odd_part(u+v+i)-odd_part(u+i)) % 4 == 0 for i in range(v))
                    for v in range(1, 513))
        assert found == claimed(u), u


def q80_good_number_search():
    levels = {1: set(range(1, 10))}
    all_good = set(levels[1])
    for length in range(2, 11):
        current = set()
        for child_len in (length-1, length-2):
            if child_len < 1 or child_len not in levels:
                continue
            for child in levels[child_len]:
                base = str(child)
                if child_len == length-2:
                    if "0" in base:
                        continue
                    base = "0" + base
                for digit in "0123456789":
                    if digit in base:
                        continue
                    for pos in range(length):
                        candidate = base[:pos] + digit + base[pos:]
                        if candidate[0] != "0" and int(candidate) % child == 0:
                            current.add(int(candidate))
        levels[length] = current
        all_good |= current
    assert max(all_good) == 903_125


def q95_lz78():
    text = "aabababcabcde"
    codes = {"a":"000", "b":"001", "c":"010", "d":"011", "e":"100"}
    dictionary, phrases, encoded = {}, [], []
    pos = 0
    while pos < len(text):
        best, best_idx = "", 0
        for phrase, idx in dictionary.items():
            if text.startswith(phrase, pos) and len(phrase) > len(best):
                best, best_idx = phrase, idx
        new_char = text[pos + len(best)]
        phrase = best + new_char
        phrases.append(phrase)
        width = math.ceil(math.log2(len(dictionary)+1)) if dictionary else 0
        encoded.append((format(best_idx, f"0{width}b") if width else "") + codes[new_char])
        dictionary[phrase] = len(dictionary) + 1
        pos += len(phrase)
    assert phrases == ["a", "ab", "aba", "b", "c", "abc", "d", "e"]
    assert "".join(encoded) == "00010011000000001000010010010000011000100"


def q100_central_difference():
    value = (math.sin(math.pi/4+0.1)-math.sin(math.pi/4-0.1))/0.2
    assert round(value, 4) == 0.7059


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("q") and callable(v)]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"PASS total={len(tests)}")

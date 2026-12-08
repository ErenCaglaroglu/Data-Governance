"""Testler ve örnek veri için sentetik PII üreticileri."""


def make_tckn(rng) -> str:
    d = [rng.randint(1, 9)] + [rng.randint(0, 9) for _ in range(8)]
    d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    d.append(d10)
    d.append(sum(d) % 10)
    return "".join(map(str, d))


def make_iban(rng) -> str:
    bban = "".join(str(rng.randint(0, 9)) for _ in range(22))
    rearranged = bban + "TR00"
    numeric = "".join(str(int(ch, 36)) for ch in rearranged)
    check = 98 - int(numeric) % 97
    return f"TR{check:02d}{bban}"


def make_phone(rng) -> str:
    fmt = rng.choice(["0{a} {b} {c} {d}", "+90{a}{b}{c}{d}", "{a}{b}{c}{d}", "0{a}-{b}-{c}{d}"])
    a = "5" + "".join(str(rng.randint(0, 9)) for _ in range(2))
    b = "".join(str(rng.randint(0, 9)) for _ in range(3))
    c = "".join(str(rng.randint(0, 9)) for _ in range(2))
    d = "".join(str(rng.randint(0, 9)) for _ in range(2))
    return fmt.format(a=a, b=b, c=c, d=d)

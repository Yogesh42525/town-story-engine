"""Tidy a narration track and line the captions up with it.

    from narrate import SR, tidy, aligner, fill

Used by bounce/tools/vo_prep.py and bounce/tools/dub.py: trim the silence, cap the pauses inside a
sentence, force-align the known script against the audio, then give any skipped word a sensible time.

Word timing = forced alignment with pocketsphinx (pip install pocketsphinx; the model is bundled, so it
works offline). SR is the native rate of the voice engine (Chatterbox).
"""
import re

import numpy as np
from scipy.signal import resample_poly

SR = 24000                     # chatterbox's native rate
MAX_INNER_PAUSE = 0.24         # longest pause allowed inside a sentence (commas)

norm = lambda w: re.sub(r"[^a-z0-9'\-$%]", "", w.lower().replace("’", "'"))
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()


def num(n):
    if n < 20: return [ONES[n]]
    if n < 100: return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000: return [ONES[n // 100], "hundred"] + (num(n % 100) if n % 100 else [])
    if n < 10 ** 6: return num(n // 1000) + ["thousand"] + (num(n % 1000) if n % 1000 else [])
    return num(n // 10 ** 6) + ["million"] + (num(n % 10 ** 6) if n % 10 ** 6 else [])


def spoken(tok):
    out = []
    for part in re.split(r"-", tok):
        m = re.fullmatch(r"(\$?)(\d+)(%?)(st|nd|rd|th|s)?", part)
        if m:
            out += num(int(m.group(2))) + (["dollars"] if m.group(1) else []) + (["percent"] if m.group(3) else [])
        elif part:
            out.append(part)
    return [re.sub(r"[^a-z']", "", p) for p in out if re.sub(r"[^a-z']", "", p)]


def syl(w):
    return max(1, len(re.findall(r"[aeiouy]+", re.sub(r"e$", "", w) if len(w) > 3 else w)))


def weight(tok):
    return sum(syl(p) + 0.12 * len(p) for p in spoken(norm(tok))) + 0.3


def envelope_db(a, sr):
    hop = int(sr * 0.01)
    e = np.sqrt(np.convolve(a * a, np.ones(hop * 2) / (hop * 2), "same"))[::hop]
    return 20 * np.log10(e + 1e-7)


def tidy(a, sr, max_pause=None):
    max_pause = MAX_INNER_PAUSE if max_pause is None else max_pause
    """Trim silence at both ends and cap pauses inside the sentence."""
    db = envelope_db(a, sr)
    loud = db > np.percentile(db, 95) - 38
    idx = np.nonzero(loud)[0]
    if len(idx) == 0:
        return a
    hop = int(sr * 0.01)
    a = a[max(0, idx[0] * hop - int(0.01 * sr)):min(len(a), (idx[-1] + 1) * hop + int(0.03 * sr))]
    db = envelope_db(a, sr)
    quiet = np.append(db < np.percentile(db, 95) - 38, False)
    parts, pos, s0, fade = [], 0, None, int(sr * 0.004)
    for i, v in enumerate(quiet):
        if v and s0 is None:
            s0 = i
        if not v and s0 is not None:
            qs, qe = s0 * hop, i * hop
            s0 = None
            if (qe - qs) / sr > max_pause + 0.03:
                keep = int(max_pause * sr / 2)
                seg = a[pos:qs + keep].copy()
                seg[-fade:] *= np.linspace(1, 0, fade)
                parts.append(seg)
                pos = qe - keep
    tail = a[pos:].copy()
    parts.append(tail)
    return np.concatenate(parts)


def aligner():
    from pocketsphinx import Decoder
    d = Decoder(samprate=16000, loglevel="FATAL", beam=1e-300, wbeam=1e-200, pbeam=1e-300, maxhmmpf=-1, maxwpf=-1)
    L = dict(a="AE", b="B", c="K", d="D", e="EH", f="F", g="G", h="HH", i="IH", j="JH", k="K", l="L", m="M", n="N", o="OW",
             p="P", q="K", r="R", s="S", t="T", u="AH", v="V", w="W", x="K S", y="Y", z="Z")
    DG = dict(sh="SH", ch="CH", th="TH", ph="F", ck="K", ng="NG", ee="IY", oo="UW", ou="AW", ow="OW", ai="EY", ay="EY",
              ea="IY", oa="OW", oi="OY", oy="OY", qu="K W")

    def g2p(w):
        w = re.sub(r"[^a-z]", "", w); o = []; i = 0
        while i < len(w):
            if w[i:i + 2] in DG:
                o.append(DG[w[i:i + 2]]); i += 2
            else:
                if not (w[i] == "e" and i == len(w) - 1 and len(w) > 3):
                    o.append(L[w[i]])
                i += 1
        return " ".join(o) or "AH"

    def align(a, toks):
        """a: float mono at SR. Returns [[start, end] or None per token]."""
        import difflib
        pcm = (np.clip(resample_poly(a, 2, 3), -1, 1) * 32767).astype(np.int16).tobytes()      # 24k -> 16k
        seq = []
        for i, t in enumerate(toks):
            for p in spoken(norm(t)):
                if d.lookup_word(p) is None:
                    q = re.sub(r"[^a-z]", "", p)
                    if q and d.lookup_word(q) is None:
                        d.add_word(q, g2p(q), True)
                    p = q
                if p:
                    seq.append((i, p))
        d.set_align_text(" ".join(p for _, p in seq))
        d.start_utt(); d.process_raw(pcm, full_utt=True); d.end_utt()
        segs = [(re.sub(r"\(\d+\)$", "", s.word), s.start_frame / 100, s.end_frame / 100) for s in (d.seg() or [])
                if not s.word.startswith("<") and s.word != "(NULL)"]
        T = [None] * len(toks)
        sm = difflib.SequenceMatcher(None, [p for _, p in seq], [s[0] for s in segs], autojunk=False)
        for i, j, n in sm.get_matching_blocks():
            for k in range(n):
                ti = seq[i + k][0]; s, e = segs[j + k][1], segs[j + k][2]
                T[ti] = [s, e] if T[ti] is None else [T[ti][0], e]
        return T
    return align


def fill(T, toks, dur):
    """Give sensible times to words the aligner skipped or squashed."""
    n = len(T)
    for i in range(n):
        if T[i] and T[i][1] - T[i][0] < 0.04:
            T[i] = None
    for i in range(1, n):          # a word swallowed by its neighbour: split the pair by weight
        if T[i] is None and T[i - 1] and (i + 1 == n or T[i + 1]):
            a, b = T[i - 1][0], (T[i + 1][0] if i + 1 < n else dur)
            if b - a > 0.12:
                wa, wb = weight(toks[i - 1]), weight(toks[i])
                mid = a + (b - a) * wa / (wa + wb)
                T[i - 1], T[i] = [a, mid], [mid, b]
    i = 0
    while i < n:
        if T[i]:
            i += 1; continue
        j = i
        while j < n and not T[j]:
            j += 1
        s = T[i - 1][1] if i else 0.0
        e = T[j][0] if j < n else dur
        ws = [weight(t) for t in toks[i:j]]
        t = s
        for k in range(i, j):
            dd = (e - s) * ws[k - i] / sum(ws)
            T[k] = [t, t + dd]; t += dd
        i = j
    return T

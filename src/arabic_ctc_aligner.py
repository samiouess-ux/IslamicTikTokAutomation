"""Arabic CTC forced aligner for Yasser Quran ayah word timing.

This is deliberately separate from the production Quran-specific aligner. It
uses a pinned ONNX model and returns word spans only when the transcript is
fully representable and a monotonic CTC path exists. Callers must still apply
their own strict timing/confidence validation.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import urllib.request
from pathlib import Path
import unicodedata

MODEL_REVISION = "088bb8afed49b11e2a29a7a9b947b479e9ef3eaa"
MODEL_SHA256 = "b9829586625dca46c28eaf6654c7e4d6956738eb3b128c77fcb3ef9df31e5b75"
MODEL_URL = (
    "https://huggingface.co/parseh/aligner-ar/resolve/"
    + MODEL_REVISION + "/model.int8.onnx"
)
VOCAB_URL = (
    "https://huggingface.co/parseh/aligner-ar/resolve/"
    + MODEL_REVISION + "/vocab.json"
)
FRAME_SECONDS = 0.020
BLANK_ID = 0


def _download(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "QuranAyahAlignmentDiagnostics/1.0"})
    with urllib.request.urlopen(request, timeout=180) as response, destination.open("wb") as target:
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            target.write(block)


def load_assets(cache_dir: Path | None = None) -> tuple[Path, dict[str, int]]:
    """Download pinned model assets once and verify the large ONNX file."""
    root = cache_dir or Path(os.environ.get("QURAN_CTC_CACHE", "/tmp/quran-arabic-ctc"))
    root.mkdir(parents=True, exist_ok=True)
    model_path = root / "model.int8.onnx"
    vocab_path = root / "vocab.json"
    if not model_path.is_file():
        temporary = root / "model.int8.onnx.partial"
        _download(MODEL_URL, temporary)
        digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
        if digest != MODEL_SHA256:
            temporary.unlink(missing_ok=True)
            raise RuntimeError(f"Arabic CTC model SHA-256 mismatch: {digest}")
        temporary.replace(model_path)
    digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
    if digest != MODEL_SHA256:
        raise RuntimeError(f"Cached Arabic CTC model SHA-256 mismatch: {digest}")
    if not vocab_path.is_file():
        _download(VOCAB_URL, vocab_path)
    vocab = json.loads(vocab_path.read_text(encoding="utf-8"))
    if not isinstance(vocab, dict) or vocab.get("|") is None or vocab.get("<pad>") is None:
        raise RuntimeError("Arabic CTC vocabulary is missing required CTC tokens.")
    normalized = {str(token): int(index) for token, index in vocab.items()}
    if normalized.get("<blank>", BLANK_ID) != BLANK_ID:
        raise RuntimeError("Arabic CTC blank token is not id zero.")
    return model_path, normalized


def _clean_words(text: str, vocab: dict[str, int]) -> list[str]:
    """Normalize only model-incompatible orthography; preserve canonical display text."""
    cleaned_words = []
    for raw_word in text.split():
        chars = []
        normalized_chars = list(unicodedata.normalize("NFC", raw_word))
        # Drop the written alif al-fariqa before vocabulary validation. Quranic
        # tashkeel may follow it (for example واْ), so compare the final
        # non-mark letters rather than adjacent raw code points.
        spoken_letter_indices = [
            index for index, char in enumerate(normalized_chars)
            if not unicodedata.category(char).startswith("M")
        ]
        if len(spoken_letter_indices) >= 2:
            waw_index, alif_index = spoken_letter_indices[-2:]
            if normalized_chars[waw_index] == "و" and normalized_chars[alif_index] == "ا":
                normalized_chars.pop(alif_index)
        for char in normalized_chars:
            name = unicodedata.name(char, "")
            # U+06DE (ARABIC START OF RUB EL HIZB) is a printed Quranic
            # section marker, not a spoken letter. Ignore it for acoustic
            # alignment only; canonical Quran display text remains unchanged.
            # Other unknown non-mark characters continue to fail closed.
            if char in {"ـ", "\u06DE"} or ("ARABIC" in name and "SIGN" in name and char not in vocab):
                continue
            # Quranic small waw (ۥ) and small yeh (ۦ) mark long vowels in
            # Uthmani orthography. Map them to ordinary waw/yeh for acoustic
            # alignment only. Alif wasla (ٱ) is likewise normalized to alif.
            # Canonical Uthmani display text remains untouched in rendering.
            model_char = {"ٱ": "ا", "ۥ": "و", "ۦ": "ي"}.get(char, char)
            # Short-vowel/tashkeel marks are orthographic guidance, not
            # acoustic letters. Strip them even when the model vocabulary
            # happens to contain them, so they cannot consume CTC frames.
            if 0x064B <= ord(model_char) <= 0x0652 or model_char == "ٰ":
                continue
            if model_char in vocab:
                chars.append(model_char)
            elif unicodedata.category(char).startswith("M"):
                continue
            else:
                raise ValueError(f"Transcript character is not in Arabic CTC vocabulary: U+{ord(char):04X}")
        # The final alif in Arabic plural-verb spelling (وا) is alif al-fariqa:
        # it is orthographic and not pronounced. Omit it only from acoustic
        # model input; retain the canonical Uthmani source text for display.
        if len(chars) >= 2 and chars[-2:] == ["و", "ا"]:
            chars.pop()
        if not chars:
            normalized_word = unicodedata.normalize("NFC", raw_word)
            # Standalone Quranic waqf/annotation marks (for example ۚ) are
            # not spoken words and have no CTC token. Omit them from model
            # input only; canonical Uthmani display text is never modified.
            if all(unicodedata.category(char).startswith(("M", "P")) for char in normalized_word):
                continue
            codepoints = " ".join(f"U+{ord(char):04X}" for char in normalized_word)
            raise ValueError(
                "A Quran transcript token became empty after vocabulary normalization: "
                f"token_index={len(cleaned_words) + 1} raw={raw_word!r} codepoints={codepoints}"
            )
        cleaned_words.append("".join(chars))
    if not cleaned_words:
        raise ValueError("Arabic CTC transcript is empty.")
    return cleaned_words


def ctc_viterbi_word_spans(log_probs, words: list[str], vocab: dict[str, int]) -> list[list[float]]:
    """Return [word_index, start_ms, end_ms, confidence] using CTC Viterbi.

    The confidence is mean posterior probability over frames assigned to the
    word's character states. It is diagnostic, not calibrated to Quran speech.
    """
    import numpy as np

    token_ids: list[int] = []
    token_word: list[int | None] = []
    for word_index, word in enumerate(words):
        if word_index:
            token_ids.append(int(vocab["|"]))
            token_word.append(None)
        for char in word:
            token_ids.append(int(vocab[char]))
            token_word.append(word_index)
    if not token_ids:
        raise ValueError("No CTC transcript tokens.")
    frames, vocab_size = log_probs.shape
    if frames < len(token_ids) or vocab_size <= max(token_ids):
        raise ValueError("CTC output is too short or vocabulary dimension is inconsistent.")

    states = [BLANK_ID]
    for token in token_ids:
        states.extend((token, BLANK_ID))
    state_count = len(states)
    negative = -1.0e30
    previous = np.full(state_count, negative, dtype=np.float64)
    previous[0] = float(log_probs[0, BLANK_ID])
    previous[1] = float(log_probs[0, states[1]])
    back = np.full((frames, state_count), -1, dtype=np.int32)

    for frame in range(1, frames):
        current = np.full(state_count, negative, dtype=np.float64)
        for state, token in enumerate(states):
            best_score = previous[state]
            best_state = state
            if state > 0 and previous[state - 1] > best_score:
                best_score = previous[state - 1]
                best_state = state - 1
            if (state > 1 and token != BLANK_ID
                    and token != states[state - 2]
                    and previous[state - 2] > best_score):
                best_score = previous[state - 2]
                best_state = state - 2
            current[state] = best_score + float(log_probs[frame, token])
            back[frame, state] = best_state
        previous = current

    final_state = state_count - 1
    if previous[state_count - 2] > previous[final_state]:
        final_state = state_count - 2
    if previous[final_state] <= negative / 2:
        raise ValueError("No valid monotonic CTC path for the Quran transcript.")

    path = [final_state]
    for frame in range(frames - 1, 0, -1):
        prior = int(back[frame, path[-1]])
        if prior < 0:
            raise ValueError("CTC Viterbi backtrace is incomplete.")
        path.append(prior)
    path.reverse()

    assigned: dict[int, list[tuple[int, float]]] = {i: [] for i in range(len(words))}
    for frame, state in enumerate(path):
        token_position = (state - 1) // 2
        if state % 2 == 1 and 0 <= token_position < len(token_word):
            word_index = token_word[token_position]
            if word_index is not None:
                token_id = states[state]
                posterior = float(np.exp(log_probs[frame, token_id]))
                assigned[word_index].append((frame, posterior))

    events = []
    for word_index in range(len(words)):
        samples = assigned[word_index]
        if not samples:
            raise ValueError(f"CTC path did not align Quran word {word_index + 1}.")
        first = min(frame for frame, _ in samples)
        last = max(frame for frame, _ in samples)
        confidence = sum(prob for _, prob in samples) / len(samples)
        events.append([
            word_index + 1,
            first * FRAME_SECONDS * 1000.0,
            (last + 1) * FRAME_SECONDS * 1000.0,
            confidence,
        ])
    return events


def align_audio(audio_path: Path, arabic_text: str, cache_dir: Path | None = None) -> list[list[float]]:
    """Run pinned ONNX CTC inference on one ayah and return strict word events."""
    import numpy as np
    import onnxruntime as ort

    model_path, vocab = load_assets(cache_dir)
    words = _clean_words(arabic_text, vocab)
    with tempfile.TemporaryDirectory(prefix="quran-ctc-audio-") as temporary:
        wav_path = Path(temporary) / "ayah.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(audio_path),
             "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_path)],
            check=True, capture_output=True,
        )
        import wave
        with wave.open(str(wav_path), "rb") as source:
            if source.getnchannels() != 1 or source.getframerate() != 16000 or source.getsampwidth() != 2:
                raise ValueError("Audio conversion did not produce mono 16 kHz PCM16.")
            audio = np.frombuffer(source.readframes(source.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if audio.size < 400:
        raise ValueError("Ayah audio is too short for Arabic CTC alignment.")
    standard_deviation = float(audio.std())
    if standard_deviation < 1e-7:
        raise ValueError("Ayah audio has no measurable signal.")
    audio = (audio - float(audio.mean())) / standard_deviation
    session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name
    output_name = session.get_outputs()[0].name
    logits = session.run([output_name], {input_name: audio.reshape(1, -1)})[0][0]
    logits = logits.astype(np.float64)
    logits -= logits.max(axis=-1, keepdims=True)
    log_probs = logits - np.log(np.exp(logits).sum(axis=-1, keepdims=True))
    events = ctc_viterbi_word_spans(log_probs, words, vocab)
    print(
        f"[ARABIC_CTC_ALIGNMENT] result=completed frames={len(log_probs)} "
        f"words={len(words)} duration={len(audio) / 16000:.3f}s "
        f"mean_word_confidence={sum(e[3] for e in events) / len(events):.4f}"
    )
    for word, event in zip(words, events):
        print(
            f"[ARABIC_CTC_WORD] index={int(event[0])} token={word!r} "
            f"start_ms={event[1]:.1f} end_ms={event[2]:.1f} "
            f"confidence={event[3]:.4f}"
        )
    return events

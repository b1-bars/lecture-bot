"""Сжатие лекции без ИИ, алгоритм SumBasic.

Идея:
1. Режем текст на предложения, слова приводим к основе (память/памяти -> памят).
2. Вероятность слова = как часто оно встречается в лекции.
3. Берём предложение с самым частым словом и самым «весомым» составом.
4. Уже раскрытым словам снижаем вес (p = p²), чтобы следующие предложения
   были про другое. Так выжимка покрывает разные темы лекции, а не одну.
5. Выбранные предложения возвращаем в исходном порядке.
"""

import re
from collections import Counter
from dataclasses import dataclass, field

# Служебные слова: они встречаются везде и ничего не говорят о теме.
STOPWORDS = set("""
и в во не что он на я с со как а то все всё она так его но да ты к у же вы за бы по
только ее её мне было вот от меня еще ещё нет о об из ему теперь когда даже ну вдруг ли
если уже или ни быть был была были него до вас нибудь опять уж вам ведь там потом себя
ничего ей может они тут где есть надо ней для мы тебя их чем сам чтоб без будто чего
раз тоже себе под будет ж тогда кто этот того потому этого какой совсем ним здесь этом
один почти мой тем чтобы нее неё сейчас куда зачем всех никогда можно при наконец два
другой хоть после над больше тот через эти нас про всего них какая много разве три эту
моя впрочем хорошо свою этой перед иногда лучше чуть том нельзя такой им более всегда
конечно всю между это также который которые которая которых которого которой является
являются очень просто именно каждый каждая каждое свой своих своей весь вся
первый первая первое второй вторая третий третья работает работают нужно помощью
таким образом например однако поэтому которую своими самой самый самая несколько
the a an and or of to in is are was were be been it this that for on with as by at from
""".split())

# Окончания для простого стемминга, от длинных к коротким.
ENDINGS = sorted("""
иями ями ами ием ием ией ого его ому ему ыми ими ией ая яя ое ее ые ие ой ей ий ый ую юю
ом ем ам ям ах ях ов ев ию ья ье ью ия ии ей ой ью ться тся ешь ет ют ут ит ят ишь
ет ем им а я о е ы и у ю ь й s es ing ed ly
""".split(), key=len, reverse=True)
MIN_STEM = 4


@dataclass
class Summary:
    key_sentences: list[str]
    keywords: list[str]
    flashcards: list[tuple[str, str]] = field(default_factory=list)  # (вопрос, ответ)
    total_sentences: int = 0


def split_sentences(text: str) -> list[str]:
    """Режет текст на предложения по . ! ? … и по переносам строк."""
    text = re.sub(r"[ \t]+", " ", text)
    parts = re.split(r"(?<=[.!?…])\s+|\n+", text)
    return [p.strip(" -•–—\t") for p in parts if len(p.strip()) > 0]


def words(sentence: str) -> list[str]:
    """Слова в нижнем регистре, без цифр-одиночек и служебных слов."""
    tokens = re.findall(r"[a-zа-яё]+", sentence.lower())
    return [t for t in tokens if t not in STOPWORDS and len(t) > 2]


def stem(word: str) -> str:
    """Отрезает окончание: памяти -> памят, повторения -> повторени."""
    for end in ENDINGS:
        if word.endswith(end) and len(word) - len(end) >= MIN_STEM:
            return word[: -len(end)]
    return word


def summarize(text: str, ratio: float = 0.25, min_sentences: int = 3,
              max_sentences: int = 15, n_keywords: int = 8) -> Summary:
    sentences = split_sentences(text)
    if not sentences:
        return Summary([], [], [], 0)

    # 1. Основы слов каждого предложения и их частоты по всей лекции
    sent_stems = [[stem(w) for w in words(s)] for s in sentences]
    stem_freq = Counter(st for ss in sent_stems for st in ss)
    stem_forms: dict[str, Counter] = {}
    for s in sentences:
        for w in words(s):
            stem_forms.setdefault(stem(w), Counter())[w] += 1

    if not stem_freq:
        return Summary(sentences[:min_sentences], [], [], len(sentences))

    # 2. Сколько предложений оставить
    k = round(len(sentences) * ratio)
    k = max(min_sentences, min(max_sentences, k, len(sentences)))

    # 3. SumBasic: вероятность слова = его доля среди всех слов лекции
    total = sum(stem_freq.values())
    prob = {st: n / total for st, n in stem_freq.items()}
    candidates = {i for i, ss in enumerate(sent_stems) if len(ss) >= 4}  # без обрывков
    chosen_idx: list[int] = []

    while len(chosen_idx) < k and candidates:
        # самое «весомое» ещё не раскрытое слово
        best_word = max((st for i in candidates for st in sent_stems[i]), key=prob.get)
        with_word = [i for i in candidates if best_word in sent_stems[i]]
        best = max(with_word, key=lambda i: sum(prob[st] for st in sent_stems[i])
                   / len(sent_stems[i]))
        chosen_idx.append(best)
        candidates.discard(best)
        for st in set(sent_stems[best]):  # раскрытые слова теряют вес
            prob[st] = prob[st] ** 2

    chosen = [sentences[i] for i in sorted(chosen_idx)]

    # 4. Ключевые слова: самая частая форма для каждой частой основы
    keywords = [stem_forms[st].most_common(1)[0][0]
                for st, _ in stem_freq.most_common(n_keywords)]

    return Summary(chosen, keywords, make_flashcards(chosen, stem_freq), len(sentences))


def make_flashcards(sentences, stem_freq, limit: int = 10):
    """Карточка = предложение с пропущенным важным словом.

    Главную тему лекции (самое частое слово) не спрашиваем: иначе все карточки
    были бы про одно и то же. Берём самое частое слово из остальных.
    """
    main_topic = stem_freq.most_common(1)[0][0]
    cards, used = [], set()
    for s in sentences[:limit]:
        ws = [w for w in words(s) if stem(w) != main_topic and stem(w) not in used]
        if not ws:
            continue
        # длинные слова чаще термины («консолидация»), короткие чаще связки
        target = max(ws, key=lambda w: stem_freq[stem(w)] * min(len(w), 10))
        used.add(stem(target))
        pattern = re.compile(rf"\b{re.escape(target)}\b", re.IGNORECASE)
        question, n = pattern.subn("_____", s, count=1)
        if n:
            cards.append((question, target))
    return cards


def format_text(summary: Summary) -> str:
    """Короткий ответ для сообщения в Telegram."""
    lines = [f"📌 Главное ({len(summary.key_sentences)} из {summary.total_sentences} предложений):", ""]
    lines += [f"• {s}" for s in summary.key_sentences]
    if summary.keywords:
        lines += ["", "🔑 Ключевые слова: " + ", ".join(summary.keywords)]
    return "\n".join(lines)

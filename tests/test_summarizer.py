import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from summarizer import split_sentences, summarize  # noqa: E402

LECTURE = (pathlib.Path(__file__).resolve().parents[1] / "examples" / "lecture.txt").read_text("utf-8")


def test_split_sentences():
    assert split_sentences("Первое. Второе! Третье?") == ["Первое.", "Второе!", "Третье?"]


def test_summary_is_shorter_than_text():
    s = summarize(LECTURE)
    assert 3 <= len(s.key_sentences) < s.total_sentences


def test_sentences_keep_original_order():
    s = summarize(LECTURE)
    positions = [LECTURE.index(x) for x in s.key_sentences]
    assert positions == sorted(positions)


def test_main_topic_in_keywords():
    s = summarize(LECTURE)
    assert "память" in " ".join(s.keywords)


def test_flashcards_have_gap_and_answer():
    s = summarize(LECTURE)
    assert s.flashcards
    for question, answer in s.flashcards:
        assert "_____" in question
        assert answer


def test_empty_text():
    s = summarize("")
    assert s.key_sentences == []

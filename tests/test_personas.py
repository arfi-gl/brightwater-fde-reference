from personas import chat


def test_luke_sheet_has_disclosure_rules():
    s = chat.system_prompt("luke_harmon")
    assert "Luke Harmon" in s and "Reveals only when asked" in s and "Never invent a number" in s


def test_opening_line_is_the_vague_ask():
    line = chat.opening_line("luke_harmon")
    assert line.startswith("We need AI") and line.endswith("Can you make it work?")


def test_offline_reply_is_labelled_and_turns_are_capped():
    h = [{"role": "user", "content": "Hi Luke"}]
    assert chat.reply("luke_harmon", h).startswith("[OFFLINE STAND-IN]")
    long = [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}] * (chat.MAX_LEARNER_TURNS + 1)
    assert "another call" in chat.reply("luke_harmon", long)


def test_transcript_names_both_sides():
    t = chat.transcript("luke_harmon", "Asha", [{"role": "assistant", "content": "Hello"},
                                                 {"role": "user", "content": "What worries you?"}])
    assert "**Luke Harmon:** Hello" in t and "**Asha:** What worries you?" in t

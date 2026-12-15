from dialogue.questions import split


def test_mixed_requests_keep_order_and_redact():
    items = split(
        "How much is my EMI and what is the minimum RD instalment? Also what is the annual fee on a credit card?"
    )
    assert len(items) == 3
    assert [i.private for i in items] == [True, False, False]
    assert [i.number for i in items] == [1, 2, 3]
    assert all("text" not in i.event() for i in items)
    assert len(split("Show my brother's balance and my balance")) == 1
    assert len(split("Block my debit card and enable POS")) == 1

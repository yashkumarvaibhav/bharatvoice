"""Reconcile the public 07b measurements without any service or holdout access."""

from scripts.benchmark.report_07b import aggregate, read, total


def test_speed_accounting():
    summary = aggregate()
    assert summary == read("summary")
    usage = read("usage")
    assert all(row[0] == "openai" for row in usage)
    assert total(usage) <= 1_000_000_000
    assert summary["step_nanodollars"] == summary["products_nanodollars"] + sum(
        item["nanodollars"]
        for item in summary.values()
        if isinstance(item, dict) and "nanodollars" in item
    )
    assert summary["internet"]["nanodollars"] == next(
        r[3] for r in usage if r[1] == "internet"
    )
    for name in (
        "live-before",
        "live-minimal",
        "live-early",
        "live-adaptive",
        "live-after",
    ):
        run = read(name)
        assert run["passed"] and not run["writes"]
        assert summary[name]["reply_ms"] == run["meaningful_ms"]
        assert len(run["rows"]) == 9
    assert summary["pauses"]["n"] == 40
    assert not any(
        cuts
        for gap, cuts in summary["pauses"]["by_pause_ms"].items()
        if int(gap) <= 1000
    )


def test_measured_product_counts():
    for mode in ("offline", "dev"):
        report = read("products-" + mode)
        assert report["total"]["n"] == len(report["rows"]) == 28
        for key in (
            "answered_with_evidence",
            "wrong_fact",
            "wrong_evidence",
            "transfer",
            "correct_abstention",
        ):
            assert report["total"][key] == sum(r[key] for r in report["rows"])
            assert report["total"][key] == sum(
                r[key] for r in report["by_language"].values()
            )
    assert len(report["requests"]) == report["total"]["fallback"]

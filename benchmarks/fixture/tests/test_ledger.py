from benchmark_fixture import Transaction, export_transactions_csv, round_currency


def test_round_currency_uses_half_up_for_positive_tie():
    assert round_currency(2.675) == "2.68"


def test_round_currency_uses_half_up_for_negative_tie():
    assert round_currency(-2.675) == "-2.68"


def test_round_currency_formats_whole_and_small_values():
    assert round_currency(4) == "4.00"
    assert round_currency(0.004) == "0.00"


def test_csv_header_order_precision_and_trailing_newline():
    rows = [
        Transaction("A-1", "Consulting", 125.5),
        Transaction("A-2", "Transport", 2.675),
    ]
    assert export_transactions_csv(rows) == (
        "reference,description,amount\n"
        "A-1,Consulting,125.50\n"
        "A-2,Transport,2.68\n"
    )


def test_csv_escapes_quotes_commas_and_newlines():
    rows = [Transaction("A,3", 'A "quoted" note\ncontinued', 1.2)]
    assert export_transactions_csv(rows) == (
        'reference,description,amount\n'
        '"A,3","A ""quoted"" note\ncontinued",1.20\n'
    )


def test_csv_empty_input_returns_header_only():
    assert export_transactions_csv([]) == "reference,description,amount\n"

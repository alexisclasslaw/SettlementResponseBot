from app.email.csv_loader import load_clients_csv


def test_valid_csv(tmp_path):

    csv_file = tmp_path / "clients.csv"

    csv_file.write_text(
        "name,email\n"
        "John Smith,john@example.com\n"
        "Jane Doe,jane@example.com\n",
        encoding="utf-8",
    )

    result = load_clients_csv(csv_file)

    assert len(result.clients) == 2
    assert result.duplicates == 0
    assert result.errors == []


def test_duplicate_emails(tmp_path):

    csv_file = tmp_path / "clients.csv"

    csv_file.write_text(
        "name,email\n"
        "John Smith,john@example.com\n"
        "John Smith,JOHN@example.com\n",
        encoding="utf-8",
    )

    result = load_clients_csv(csv_file)

    assert len(result.clients) == 1
    assert result.duplicates == 1


def test_invalid_email(tmp_path):

    csv_file = tmp_path / "clients.csv"

    csv_file.write_text(
        "name,email\n"
        "John Smith,not-an-email\n",
        encoding="utf-8",
    )

    result = load_clients_csv(csv_file)

    assert len(result.clients) == 0
    assert len(result.errors) == 1


def test_missing_name(tmp_path):

    csv_file = tmp_path / "clients.csv"

    csv_file.write_text(
        "name,email\n"
        ",john@example.com\n",
        encoding="utf-8",
    )

    result = load_clients_csv(csv_file)

    assert len(result.clients) == 0
    assert len(result.errors) == 1
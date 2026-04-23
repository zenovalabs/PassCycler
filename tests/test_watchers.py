from passcycler.watchers import FileTailReader


def test_file_tail_reader_reads_only_new_lines(tmp_path):
    log_file = tmp_path / "events.log"
    log_file.write_text("line1\nline2\n", encoding="utf-8")
    reader = FileTailReader(str(log_file))

    first = reader.read_new_lines()
    second = reader.read_new_lines()

    log_file.write_text("line1\nline2\nline3\n", encoding="utf-8")
    third = reader.read_new_lines()

    assert first == ["line1", "line2"]
    assert second == []
    assert third == ["line3"]


def test_file_tail_reader_resets_offset_when_file_rotates(tmp_path):
    log_file = tmp_path / "events.log"
    log_file.write_text("line1\nline2\n", encoding="utf-8")
    reader = FileTailReader(str(log_file))
    assert reader.read_new_lines() == ["line1", "line2"]

    log_file.write_text("line-new\n", encoding="utf-8")

    assert reader.read_new_lines() == ["line-new"]
